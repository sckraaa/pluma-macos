import AppAnalytics
import AudioPlayerCore
import ChatModeTypes
import ChatUI
import Foundation
import InputView
import LoomCore
import LoomTelegram
import LoomUI
import MessageUtils
import Postbox
import Strings
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore
import TelegramUtils

// pluma: the app's window "Share" for the music of the section (ADR 0077 of the server repository, section 11): a track,
// an album or a playlist, or a message with a track. A track may go with a moment (PlumaMusicMoment).
public final class PlumaMusicShareObject: ShareObject, ShareDeliveryProviding {
    private let media: PlumaMusicMedia
    /// The message that is forwarded; nil for music sent from the section.
    private let message: Message?
    /// What the app would have shared: its link and what it does to the chat stay.
    private let original: ShareObject?
    let moment: PlumaMusicMoment?

    public init(_ context: any AccountContextProtocol, media: PlumaMusicMedia, message: Message? = nil, original: ShareObject? = nil) {
        self.media = media
        self.message = message
        self.original = original
        self.moment = (media as? TelegramMediaPlumaTrack).map { PlumaMusicMoment(context: context, track: $0.track, initial: $0.startTimestamp) }
        super.init(context)
    }

    /// One message with a track is sent from this window, with its line, also where the app would forward it.
    static func replacing(_ share: ShareObject) -> ShareObject {
        let messages: [Message]
        if let forward = share as? ForwardMessagesObject, !share.emptyPerformOnClose {
            messages = forward.messages
        } else if let shared = share as? ShareMessageObject {
            messages = shared.messageIds.count == 1 ? [shared.plumaMessage] : []
        } else {
            return share
        }
        guard messages.count == 1, let message = messages.first, message.id.namespace == Namespaces.Message.Cloud, let media = message.plumaTrackMedia else {
            return share
        }
        return PlumaMusicShareObject(share.context, media: media, message: message, original: share)
    }

    public override var hasLink: Bool {
        return original?.hasLink ?? false
    }

    public override func shareLink() {
        original?.shareLink()
    }

    public override var messagesCount: Int {
        return 1
    }

    /// Several chats are chosen here, and the chat with oneself still says what it is, as in the app's window of one chat.
    public override func statusString(_ peer: Peer, presence: PeerStatusStringResult?, autoDeletion: Int32?) -> String? {
        if peer.id == context.peerId {
            return localizedString("Forward.ToSavedMessages")
        }
        return super.statusString(peer, presence: presence, autoDeletion: autoDeletion)
    }

    /// Secret chats have no music of the section.
    public override func possibilityPerformTo(_ peer: Peer) -> Bool {
        return !peer.isSecretChat && !excludePeerIds.contains(peer.id) && !peer.hasBannedRights(.banSendMusic) && peer.canSendMessage()
    }

    func sharingAnalyticsContext(_ inherited: AnalyticsContext?) -> AnalyticsContext {
        let origin = Analytics.shared.captureContext(engine: context.engine, peerId: context.peerId, inherited: inherited ?? Analytics.shared.unresolvedContext())
        return message.map { origin.restricting(peerId: $0.id.peerId) } ?? origin
    }

    public override func perform(to peerIds: [PeerId], threadId: Int64?, comment: ChatTextInputState? = nil, sendPaidMessageStars: [PeerId: StarsAmount] = [:]) -> Signal<Never, String> {
        return performWithResults(to: peerIds, threadId: threadId, comment: comment, sendPaidMessageStars: sendPaidMessageStars, analyticsContext: nil) |> ignoreValues
    }

    /// A message whose moment is another one now is forwarded with it, and with zero when it goes without any: a forward
    /// that names none keeps the one it has.
    private func content(attributes: [MessageAttribute], threadId: Int64?, replyTo: EngineMessageReplySubject?) -> EnqueueMessage {
        if let message {
            if moment?.isChanged != true {
                return .forward(source: message.id, threadId: threadId, grouping: .none, attributes: attributes, correlationId: nil)
            }
            return .forward(source: message.id, threadId: threadId, grouping: .none, attributes: attributes + [ForwardVideoTimestampAttribute(timestamp: moment?.state.seconds ?? 0)], correlationId: nil)
        }
        return .message(text: "", attributes: attributes, inlineStickers: [:], mediaReference: .standalone(media: moment?.media ?? media), threadId: threadId, replyToMessageId: replyTo, replyToStoryId: nil, localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: [])
    }

    func performWithResults(to peerIds: [PeerId], threadId: Int64?, comment: ChatTextInputState?, sendPaidMessageStars: [PeerId: StarsAmount], analyticsContext: AnalyticsContext?) -> Signal<[ShareRecipientDelivery], String> {
        var origin = sharingAnalyticsContext(analyticsContext)
        var seen = Set<PeerId>()
        let peerIds = peerIds.filter { seen.insert($0).inserted }
        for id in peerIds { origin = origin.restricting(peerId: id) }
        let presentation = origin.beginPresentation()
        defer { presentation.end() }
        guard !peerIds.isEmpty else { return .single([]) }
        let context = self.context
        if original is ForwardMessagesObject, let controller = context.bindings.rootNavigation().controller as? ChatInterfaceController {
            controller.chatInteraction.update({ $0.withoutSelectionState() })
        }
        let threadIds = self.threadIds
        let signals = peerIds.map { peerId -> Signal<ShareRecipientDelivery, NoError> in
            let threadId = threadIds[peerId] ?? threadId
            let ownAttributes = self.attributes(peerId, sendPaidMessageStars: sendPaidMessageStars[peerId])
            // In a group the person may write as a channel of theirs.
            let sendAs = getCachedDataView(peerId: peerId, postbox: context.account.postbox) |> take(1) |> map { ($0 as? CachedChannelData)?.sendAsPeerId }
            return combineLatest(context.account.postbox.transaction { $0.getPeer(peerId) }, sendAs) |> deliverOnMainQueue |> mapToSignal { peer, sendAs -> Signal<ShareRecipientDelivery, NoError> in
                let attributes = ownAttributes + (sendAs.map { [SendAsMessageAttribute(peerId: $0)] } ?? [])
                let replyTo = makeThreadReplySubject(peerId: peerId, threadId: threadId, isMonoforum: peer?.isMonoForum ?? false)
                let commentResult: Signal<ShareDeliveryPart?, NoError>
                if let comment, !comment.inputText.isEmpty {
                    let text = EnqueueMessage.message(text: comment.inputText, attributes: attributes + [TextEntitiesMessageAttribute(entities: comment.messageTextEntities([.Hashtags]))], inlineStickers: [:], mediaReference: nil, threadId: threadId, replyToMessageId: replyTo, replyToStoryId: nil, localGroupingKey: nil, correlationId: nil, bubbleUpEmojiOrStickersets: [])
                    commentResult = shareFirstResult(enqueueMessages(account: context.account, peerId: peerId, messages: [text]) |> map { Optional($0) }, or: nil)
                    |> map { ShareDeliveryPart(expectedCount: 1, result: $0) }
                } else {
                    commentResult = .single(nil)
                }
                let content = self.content(attributes: attributes, threadId: threadId, replyTo: replyTo)
                return commentResult |> mapToSignal { commentResult in
                    shareFirstResult(enqueueMessages(account: context.account, peerId: peerId, messages: [content]) |> map { Optional($0) }, or: nil)
                    |> map { ShareRecipientDelivery(peerId: peerId, comment: commentResult, content: ShareDeliveryPart(expectedCount: 1, result: $0)) }
                }
            }
        }
        return origin.preservingPresentation(combineLatest(signals) |> take(1) |> afterNext { [context] results in shareObserveDelivery(results, context: context) } |> castError(String.self))
    }
}

/// The line of a moment for the documents that show it (LoomTelegramLibraries.plumaMoment).
enum PlumaMusicMomentLibrary {
    static func implement(_ libraries: LoomLibraries, moment: PlumaMusicMoment?) {
        libraries.implementSource("plumaMoment.state") { _, _, update in
            guard let moment else {
                update(.record(["shown": .bool(false), "on": .bool(false), "value": .double(0), "time": .string(""), "length": .string("")]))
                return {}
            }
            let disposable = (moment.value |> deliverOnMainQueue).start(next: { state in
                update(.record([
                    "shown": .bool(true),
                    "on": .bool(state.seconds != nil),
                    "value": .double(moment.share),
                    "time": .string(plumaMusicDurationText(Int32(state.shown))),
                    "length": .string(moment.track.duration > 0 ? plumaMusicDurationText(Int32(moment.track.duration)) : "")
                ]))
            })
            return { disposable.dispose() }
        }
        libraries.implementAction("plumaMoment.toggle") { _, _ in moment?.toggle() }
        libraries.implementAction("plumaMoment.move") { args, _ in
            if let value = args.first?.asDouble {
                moment?.move(to: value)
            }
        }
    }
}

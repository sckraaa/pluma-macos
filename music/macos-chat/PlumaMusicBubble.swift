import Cocoa
import AudioPlayerCore
import Localization
import LoomUI
import MessageUtils
import Postbox
import TGUIKit
import TelegramContext
import TelegramCore
import TelegramMediaUtils
import TelegramTheme

// pluma: the messages of the Music section in a chat (ADR 0077 of the server repository, sections 7 and 10). A track is
// the app's bubble of a music file (ChatCompactMediaAudioItem) with its cover as the button and a line of progress; an
// album or a playlist is the app's card of a link with the button that opens it in the section.

/// What the chat asks the section for.
public extension AppAction where Input == Message, Output == Void {
    /// Opens the album or the playlist of a message.
    static var plumaMusicOpenMessage: Self { .init("plumaMusic.openMessage") }
}

public extension AppAction where Input == ChatInteraction, Output == Void {
    /// Shows the music picker of the paperclip.
    static var plumaMusicAttach: Self { .init("plumaMusic.attach") }
}

public extension AppAction where Input == Void, Output == Bool {
    /// Whether this account has the section now.
    static var plumaMusicIsAvailable: Self { .init("plumaMusic.isAvailable") }
}

enum PlumaMusicBubble {
    static let cardType = "pluma_music"
    static let lineHeight: CGFloat = 3
    /// Under the cover: the line, and the time under it.
    static let lineTop: CGFloat = 48
    static let captionTop: CGFloat = 55
    static let heightWithLine: CGFloat = 70
    /// The bubble keeps its width when the line comes and goes.
    static let minWidth: CGFloat = 230

    /// The title and the performer of a track, in the places of a music file's name and length.
    static func parameters(_ source: ChatMediaLayoutParameters, track: PlumaMusicTrack) -> ChatMediaLayoutParameters {
        guard let music = source as? ChatMediaMusicLayoutParameters else {
            return source
        }
        func layout(_ text: String, _ color: NSColor, _ font: NSFont) -> TextViewLayout {
            return TextViewLayout(.initialize(string: text, color: color, font: font), maximumNumberOfLines: 1, truncationType: .end)
        }
        let presentation = music.presentation
        return ChatMediaMusicLayoutParameters(nameLayout: layout(track.title, presentation.text, .medium(.title)), durationLayout: layout(track.performer, presentation.grayText, .normal(.text)), sizeLayout: layout("", presentation.grayText, .normal(.text)), resource: music.resource, isWebpage: false, title: track.title, performer: track.performer, showPlayer: music.showPlayer, presentation: presentation, media: music.media, automaticDownload: false)
    }

    /// How far a track is, 0 to 1.
    static func share(_ seconds: Double, duration: Double) -> Double {
        return duration > 0 ? min(1, max(0, seconds / duration)) : 0
    }

    static func time(_ seconds: Double) -> String {
        return plumaMusicDurationText(Int32(max(0, seconds)))
    }

    // MARK: The card

    /// The link the card of an album or a playlist is drawn as; nil for any other message.
    static func card(_ message: Message) -> TelegramMediaWebpageLoadedContent? {
        guard message.media.count == 1 else {
            return nil
        }
        let kind: String
        let title: String
        let text: String
        let cover: TelegramMediaImage?
        switch message.media.first {
        case let media as TelegramMediaPlumaAlbum:
            kind = localizedString("Pluma.Music.Album")
            title = media.album.title
            text = [media.album.performer, media.album.year.flatMap { $0 > 0 ? String($0) : nil } ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
            cover = media.cover
        case let media as TelegramMediaPlumaPlaylist:
            kind = localizedString("Pluma.Music.Playlist")
            title = media.playlist.title
            text = localizedString("Pluma.Music.Tracks") + ": " + String(media.playlist.tracksCount)
            cover = media.cover
        default:
            return nil
        }
        return TelegramMediaWebpageLoadedContent(url: "", displayUrl: "", hash: 0, type: cardType, websiteName: kind, title: title, text: text, embedUrl: nil, embedType: nil, embedSize: nil, duration: nil, author: nil, isMediaLargeByDefault: false, imageIsVideoCover: false, image: cover, file: nil, story: nil, attributes: [], instantPage: nil)
    }

    static var openText: String {
        return localizedString("Pluma.Music.Open").uppercased()
    }

    static func open(_ message: Message, context: any AccountContextProtocol) {
        AppActions.perform(.plumaMusicOpenMessage, context, message)
    }
}

extension WPLayout {
    var isPlumaMusic: Bool {
        return content.type == PlumaMusicBubble.cardType
    }
}

extension ChatLoomDrawnAudio {
    /// The line of a track's bubble, and where its time stands.
    mutating func addPlumaLine(_ presentation: ChatMediaPresentation, size: NSSize, isShown: Bool) {
        body["tk"] = .bool(true)
        body["ln"] = .bool(isShown)
        body["lx"] = .number(Self.leftInset)
        body["ly"] = .number(PlumaMusicBubble.lineTop)
        body["lw"] = .number(max(1, size.width - Self.leftInset))
        body["lh"] = .number(PlumaMusicBubble.lineHeight)
        body["ty"] = .number(PlumaMusicBubble.captionTop)
        body["lb"] = .string(ChatLoomTextBubble.color(presentation.grayText.withAlphaComponent(0.35)))
        body["lf"] = .string(ChatLoomTextBubble.color(presentation.activityBackground))
        body["tc2"] = .string(ChatLoomTextBubble.color(presentation.grayText))
    }

    /// What of a track's bubble changes while it plays. Without the player the line stands at the moment that was sent.
    static func plumaPlayback(_ media: TelegramMediaPlumaTrack, song: APState?, isPaused: Bool) -> [String: Field] {
        let duration = Double(media.track.duration)
        var position = Double(media.startTimestamp ?? 0)
        var length = duration
        var glyph = "play"
        switch song {
        case let .playing(current, total, _)?:
            position = current
            length = total > 0 ? total : duration
            glyph = "pause"
        case let .paused(current, total, _)?:
            if total > 0 {
                position = current
                length = total
            }
        case .fetching?, .waiting?:
            glyph = isPaused ? "play" : "wait"
        case .stoped?, nil:
            break
        }
        return ["pg": .string(glyph), "pr": .number(CGFloat(PlumaMusicBubble.share(position, duration: length))), "tx": .string(PlumaMusicBubble.time(position))]
    }
}

extension ChatLoomDrawnAudioImages {
    /// The catalog's photo of a track.
    func plumaCover(_ media: TelegramMediaPlumaTrack, message: Message, context: any AccountContextProtocol) -> String {
        guard let cover = media.cover.flatMap({ plumaMusicCover($0, pixels: 80) }) else {
            return ""
        }
        let postbox = context.account.postbox
        return plumaStore("track:\(message.stableId):\(cover.imageId.id)", { scale in
            LoomMessageImages.photo(postbox: postbox, reference: .message(message: MessageReference(message), media: cover), scale: scale)
        })
    }
}

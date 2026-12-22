import AudioPlayerCore
import Cocoa
import InputDataUI
import LoomCore
import LoomNative
import LoomUI
import Postbox
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore

/// The Music section (ADR 0077 of the server repository, sections 10 and 11).
public enum PlumaMusic {
    /// Whether this account has the section: the server's app config says so and this build declares that it reads the
    /// section's constructors.
    public static func isEnabled(context: any AccountContextProtocol) -> Signal<Bool, NoError> {
        return combineLatest(context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.App()), context.engine.plumaMusic.isDeclared)
        |> map { appConfiguration, isDeclared -> Bool in
            return isDeclared && plumaMusicIsOn(appConfiguration: appConfiguration)
        }
        |> distinctUntilChanged
    }

    /// The same as it is known at the start, for the tabs the app opens with. The capability is not known yet then; a
    /// build that does not declare it loses the tab in a moment (`isEnabled`).
    public static func isEnabledAtStart(context: any AccountContextProtocol) -> Bool {
        return plumaMusicIsOn(appConfiguration: context.appConfiguration)
    }

    public static var title: String {
        return localizedString("Pluma.Music.Title")
    }
}

/// What the section asks the app for.
public extension AppAction where Input == APController, Output == Void {
    /// Shows a player in the bar over the chats, in place of what played before.
    static var plumaMusicShowPlayer: Self { .init("plumaMusic.showPlayer") }
}

public extension AppAction where Input == Void, Output == Signal<APController?, NoError> {
    /// The app's player, as it changes.
    static var plumaMusicPlayer: Self { .init("plumaMusic.player") }
}

public extension AppAction where Input == Void, Output == Void {
    static var plumaMusicOpenProfile: Self { .init("plumaMusic.openProfile") }
}

public extension AppAction where Input == PlumaMusicMedia, Output == Void {
    /// The app's window "Share" with a track, an album or a playlist.
    static var plumaMusicShare: Self { .init("plumaMusic.share") }
}

public extension AppAction where Input == (TelegramMediaFile, PlumaMusicTrack), Output == Void {
    /// The video of a track's clip in the app's own viewer.
    static var plumaMusicShowClip: Self { .init("plumaMusic.showClip") }
}

/// What the app asks the section for.
public extension PlumaMusic {
    /// As it is known at this moment: the paperclip asks when its menu opens.
    static func isAvailable(context: any AccountContextProtocol) -> Bool {
        return PlumaMusicContext.get(context).isEnabled
    }

    /// Opens the album or the playlist of a message.
    static func openMessage(_ message: Message, context: any AccountContextProtocol) {
        for media in message.media {
            if let media = media as? TelegramMediaPlumaAlbum {
                PlumaMusicScreens.open(.album(media.album), context: context)
            } else if let media = media as? TelegramMediaPlumaPlaylist {
                PlumaMusicScreens.open(.playlist(media.playlist), context: context)
            }
        }
    }

    static func openDownloads(context: any AccountContextProtocol) {
        PlumaMusicScreens.open(.downloads, context: context)
    }

    static func openPlayer(context: any AccountContextProtocol) {
        PlumaMusicPlayerWindow.open(context: context)
    }

    /// The music picker of the paperclip. `send` gets the items in the order they were chosen, and a comment.
    static func attach(context: any AccountContextProtocol, isSingle: Bool, send: @escaping (_ media: [PlumaMusicMedia], _ comment: String) -> Void) {
        PlumaMusicAttach.show(context: context, isSingle: isSingle, send: send)
    }

    static func tryMoment(context: any AccountContextProtocol, track: PlumaMusicTrack, position: Double) {
        PlumaMusicContext.get(context).player.tryMoment(of: track, at: position)
    }

    static func endTrying(context: any AccountContextProtocol) {
        PlumaMusicContext.get(context).player.endTrying()
    }

    static func listened(context: any AccountContextProtocol) -> PlumaMusicListened? {
        return PlumaMusicContext.get(context).player.listened
    }

    /// What a person listens to now. Of the account itself it is what plays on this Mac: the server tells others of it.
    static func listening(context: any AccountContextProtocol, peerId: PeerId) -> Signal<PlumaMusicTrack?, NoError> {
        if peerId == context.peerId {
            let player = PlumaMusicContext.get(context).player
            return player.playback
            |> map { [weak player] playback -> PlumaMusicTrack? in
                return playback?.phase == .playing ? player?.listened?.track : nil
            }
            |> distinctUntilChanged
        }
        guard let stateManager = context.account.stateManager else {
            return .single(nil)
        }
        return stateManager.plumaListening(peerId: peerId)
        |> map { $0?.track }
        |> distinctUntilChanged
        |> deliverOnMainQueue
    }

    /// Plays one track; the one that plays already is paused or goes on.
    static func play(context: any AccountContextProtocol, track: PlumaMusicTrack) {
        PlumaMusicContext.get(context).player.tap(track, in: [track])
    }

    /// The functions of the app's own documents (LoomTelegramLibraries.plumaMusicApp): the marks of who listens in the list
    /// of chats, and the music on this Mac in Data and Storage.
    static func implement(_ libraries: LoomLibraries, account: @escaping (LoomCall) -> (any AccountContextProtocol)?) {
        libraries.implementSource("plumaMusicApp.listening") { args, call, update in
            guard let context = account(call), let stateManager = context.account.stateManager else {
                return {}
            }
            let peerIds = Set((args.first?.asList ?? []).compactMap { Int64($0.text) }.map { PeerId($0) }).filter { $0.namespace == Namespaces.Peer.CloudUser && $0 != context.peerId }
            guard !peerIds.isEmpty else {
                update(.record([:]))
                return {}
            }
            let disposable = (combineLatest(peerIds.map { peerId in
                stateManager.plumaListening(peerId: peerId) |> map { ($0 != nil, peerId) } |> distinctUntilChanged(isEqual: { $0.0 == $1.0 })
            }) |> deliverOnMainQueue).start(next: { states in
                var value: [String: Value] = [:]
                for (isListening, peerId) in states where isListening {
                    value[String(peerId.toInt64())] = .bool(true)
                }
                update(.record(LoomRecord(value)))
            })
            return { disposable.dispose() }
        }
        libraries.implementSource("plumaMusicApp.kept") { _, call, update in
            guard let context = account(call) else {
                return {}
            }
            let disposable = (combineLatest(queue: .mainQueue(), context.engine.plumaMusicOffline.state, isEnabled(context: context) |> then(.never())) |> map { offline, isEnabled -> Value in
                return .record(["shown": .bool(isEnabled || !offline.tracks.isEmpty), "size": .string(offline.size > 0 ? String.prettySized(with: offline.size, round: true) : "")])
            } |> distinctUntilChanged).start(next: update)
            return { disposable.dispose() }
        }
        libraries.implementAction("plumaMusicApp.openKept") { _, call in
            if let context = account(call) {
                openDownloads(context: context)
            }
        }
    }
}

/// The icon of the section's tab: a note, drawn as upstream draws the icon of News.
public func plumaMusicTabIcon(_ color: NSColor) -> CGImage {
    return generateImage(NSMakeSize(48, 32), rotatedContext: { size, ctx in
        ctx.clear(CGRect(origin: CGPoint(), size: size))
        ctx.setFillColor(color.cgColor)

        let note = CGMutablePath()
        // The beam with the two stems.
        note.move(to: CGPoint(x: 19.0, y: 23.0))
        note.addLine(to: CGPoint(x: 19.0, y: 9.4))
        note.addQuadCurve(to: CGPoint(x: 21.0, y: 7.0), control: CGPoint(x: 19.0, y: 7.4))
        note.addLine(to: CGPoint(x: 32.6, y: 4.6))
        note.addQuadCurve(to: CGPoint(x: 34.5, y: 6.2), control: CGPoint(x: 34.5, y: 4.2))
        note.addLine(to: CGPoint(x: 34.5, y: 21.0))
        note.addLine(to: CGPoint(x: 31.9, y: 21.0))
        note.addLine(to: CGPoint(x: 31.9, y: 11.4))
        note.addLine(to: CGPoint(x: 21.6, y: 13.5))
        note.addLine(to: CGPoint(x: 21.6, y: 23.0))
        note.closeSubpath()
        // The heads.
        note.addEllipse(in: NSMakeRect(13.4, 20.2, 8.2, 6.8))
        note.addEllipse(in: NSMakeRect(26.3, 18.0, 8.2, 6.8))
        ctx.addPath(note)
        ctx.fillPath(using: .winding)
    })!
}

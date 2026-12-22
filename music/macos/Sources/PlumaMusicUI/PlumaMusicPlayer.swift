import AudioPlayerCore
import Foundation
import InAppSettings
import Postbox
import SwiftSignalKit
import TelegramContext
import TelegramCore

/// The section's side of the app's own player: it starts queues and knows what of them plays. The sound, the background,
/// the media keys, the bar over the chats and its list are the app's.
final class PlumaMusicPlayer: NSObject, APDelegate {
    private weak var context: (any AccountContextProtocol)?
    private let engine: TelegramEngine
    private let requests: PlumaMusicRequests

    /// What the app's player goes through, of whatever kind; another account's too.
    private weak var current: APController?
    /// The same, when it has tracks of the section and is this account's: a queue of the section or the music of a chat.
    private(set) weak var controller: PlumaMusicTrackPlayer?
    private let playbackPromise = ValuePromise<PlumaMusicPlayback?>(nil, ignoreRepeated: true)
    private let changedPromise = ValuePromise<Int>(0, ignoreRepeated: false)
    private var changeCount = 0
    private var playerDisposable: Disposable?
    private let startDisposable = MetaDisposable()
    private let startingPromise = ValuePromise<PlumaMusicRadioSeed?>(nil, ignoreRepeated: true)

    /// A track that cannot be played: the section says so.
    var trackFailed: ((PlumaMusicTrack, PlumaMusicError) -> Void)?

    init(context: any AccountContextProtocol, requests: PlumaMusicRequests) {
        self.context = context
        self.engine = context.engine
        self.requests = requests
        super.init()
        if let player = AppActions.perform(.plumaMusicPlayer, context) {
            playerDisposable = (player |> deliverOnMainQueue).start(next: { [weak self] controller in
                self?.attach(controller)
            })
        }
    }

    deinit {
        playerDisposable?.dispose()
        startDisposable.dispose()
        previewTimer?.invalidate()
    }

    /// The section's track that plays; nil while it is only tried from a moment.
    var playback: Signal<PlumaMusicPlayback?, NoError> {
        return playbackPromise.get()
    }

    /// Comes with every change of the player, its ticks included.
    var changes: Signal<Void, NoError> {
        return changedPromise.get() |> map { _ in }
    }

    /// The radio that is being made: the server takes a second or two.
    var starting: Signal<PlumaMusicRadioSeed?, NoError> {
        return startingPromise.get()
    }

    private func attach(_ next: APController?) {
        current = next
        var controller = next as? PlumaMusicTrackPlayer
        if controller?.context.peerId != context?.peerId {
            controller = nil
        }
        if self.controller !== controller {
            self.controller?.remove(listener: self)
            self.controller = controller
            controller?.add(listener: self)
            if let chat = controller as? APChatMusicController {
                chat.plumaTrackFailed = { [weak self] track, error in
                    self?.trackFailed?(track, error)
                }
            }
        }
        publish()
    }

    private func publish() {
        playbackPromise.set(isTrying ? nil : controller?.playback)
        changeCount &+= 1
        changedPromise.set(changeCount)
    }

    func songDidChanged(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func songDidChangedState(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func songDidStartPlaying(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func songDidStopPlaying(song: APSongItem, for controller: APController, animated: Bool) {}
    func playerDidChangedTimebase(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func audioDidCompleteQueue(for controller: APController, animated: Bool) { publish() }

    // MARK: Commands

    private static func playable(_ tracks: [PlumaMusicTrack]) -> [PlumaMusicTrack] {
        return tracks.filter { !$0.isUnavailable }
    }

    /// A click on a track of a list: the list from it on. The track that plays is paused or goes on.
    func tap(_ track: PlumaMusicTrack, in tracks: [PlumaMusicTrack], more: Signal<[PlumaMusicTrack], NoError>? = nil) {
        if !isTrying, let controller, controller.playback?.trackId == track.id {
            _ = controller.playOrPause()
        } else if track.isUnavailable, engine.plumaMusicOffline.file(trackId: track.id) == nil {
            trackFailed?(track, .trackUnavailable)
        } else {
            play(track, in: tracks, more: more)
        }
    }

    private func makeQueue(_ tracks: [PlumaMusicTrack], startingAt trackId: Int64, position: Double?, shuffled: Bool, isPreview: Bool) -> PlumaMusicPlayerController? {
        guard let context else {
            return nil
        }
        let controller = PlumaMusicPlayerController(context: context, source: PlumaMusicPlayerSource(engine: engine), tracks: tracks, startingAt: trackId, position: position, shuffled: shuffled, isPreview: isPreview, volume: FastSettings.volumeRate)
        controller?.trackFailed = { [weak self] track, error in
            self?.trackFailed?(track, error)
        }
        return controller
    }

    private func show(_ controller: APController) {
        if let context {
            AppActions.perform(.plumaMusicShowPlayer, context, controller)
        }
    }

    /// Plays `tracks` from `track` on, that one from `position` seconds; `more` gives the rest of a list that was read in
    /// part, page by page.
    func play(_ track: PlumaMusicTrack, in tracks: [PlumaMusicTrack], position: Double? = nil, shuffled: Bool = false, more: Signal<[PlumaMusicTrack], NoError>? = nil) {
        cancelStart()
        preview = nil
        let offline = engine.plumaMusicOffline
        let playable = tracks.filter { !$0.isUnavailable || $0.id == track.id || offline.file(trackId: $0.id) != nil }
        guard let controller = makeQueue(playable, startingAt: track.id, position: position, shuffled: shuffled, isPreview: false) else {
            return
        }
        controller.goesOnAlike = goesOnAlike
        if let more {
            controller.extensionDisposable.set((more |> deliverOnMainQueue).start(next: { [weak controller] tracks in
                controller?.extend(with: PlumaMusicPlayer.playable(tracks))
            }))
        }
        show(controller)
        controller.start()
    }

    /// The whole list from its beginning, or shuffled from any of its tracks; false when nothing of it can be played.
    func play(all tracks: [PlumaMusicTrack], shuffled: Bool, more: Signal<[PlumaMusicTrack], NoError>? = nil) -> Bool {
        let tracks = PlumaMusicPlayer.playable(tracks)
        guard let first = shuffled ? tracks.randomElement() : tracks.first else {
            return false
        }
        play(first, in: tracks, shuffled: shuffled, more: more)
        return true
    }

    /// The queue of the section in the player; the music of a chat is the chat's.
    var queue: PlumaMusicPlayerController? {
        return isTrying ? nil : controller as? PlumaMusicPlayerController
    }

    /// Whether there is a queue of the section to add to.
    var hasQueue: Bool {
        return queue?.playback != nil
    }

    /// Puts the tracks after the current one; with nothing of the section playing they begin to play.
    func playNext(_ tracks: [PlumaMusicTrack]) {
        if hasQueue, let queue {
            queue.playNext(PlumaMusicPlayer.playable(tracks))
        } else {
            _ = play(all: tracks, shuffled: false)
        }
    }

    func addToQueue(_ tracks: [PlumaMusicTrack]) {
        if hasQueue, let queue {
            queue.addToEnd(PlumaMusicPlayer.playable(tracks))
        } else {
            _ = play(all: tracks, shuffled: false)
        }
    }

    private static let goesOnAlikeKey = "PlumaMusicGoesOnAlike"

    /// Whether music like a queue goes on after its end: the person's choice, on this Mac.
    var goesOnAlike: Bool {
        get {
            return (UserDefaults.standard.object(forKey: PlumaMusicPlayer.goesOnAlikeKey) as? Bool) ?? true
        }
        set {
            UserDefaults.standard.set(newValue, forKey: PlumaMusicPlayer.goesOnAlikeKey)
            queue?.goesOnAlike = newValue
            publish()
        }
    }

    // MARK: What is not known yet

    private func cancelStart() {
        startDisposable.set(nil)
        startingPromise.set(nil)
    }

    /// Plays what is still to be asked for; the last wish counts.
    func start<E>(_ tracks: Signal<[PlumaMusicTrack], E>, shuffled: Bool, failed: @escaping (E?) -> Void) {
        cancelStart()
        startDisposable.set((tracks |> take(1) |> deliverOnMainQueue).start(next: { [weak self] tracks in
            if self?.play(all: tracks, shuffled: shuffled) == false {
                failed(nil)
            }
        }, error: { error in
            failed(error)
        }))
    }

    /// Starts the radio of a track, an artist or a playlist. A radio of a track begins with it; it goes on from its last
    /// track, as the server's method is made for.
    func playRadio(_ seed: PlumaMusicRadioSeed, first: PlumaMusicTrack? = nil, failed: @escaping (PlumaMusicError?) -> Void) {
        let requests = self.requests
        let limit: Int32 = 30
        func next(after track: PlumaMusicTrack?) -> Signal<[PlumaMusicTrack], NoError> {
            guard let track else {
                return .complete()
            }
            return requests.radio(seed: .track(track.id), limit: limit)
            |> `catch` { _ -> Signal<[PlumaMusicTrack], NoError> in
                return .complete()
            }
        }
        if let first {
            play(first, in: [first], more: next(after: first) |> mapToSignal { tracks in
                return .single(tracks) |> then(next(after: tracks.last))
            })
            return
        }
        cancelStart()
        startingPromise.set(seed)
        startDisposable.set((requests.radio(seed: seed, limit: limit) |> deliverOnMainQueue).start(next: { [weak self] tracks in
            guard let self else {
                return
            }
            self.startingPromise.set(nil)
            let tracks = PlumaMusicPlayer.playable(tracks)
            if let first = tracks.first {
                self.play(first, in: tracks, more: next(after: tracks.last))
            } else {
                failed(nil)
            }
        }, error: { [weak self] error in
            self?.startingPromise.set(nil)
            failed(error)
        }))
    }

    // MARK: Trying a moment

    /// What played before a moment was tried; it is kept whole, whatever queue it is.
    private struct Before {
        let controller: APController
        let position: Double
        let isPlaying: Bool
    }

    private struct Preview {
        let controller: PlumaMusicPlayerController
        let trackId: Int64
        let before: Before?
    }

    private var preview: Preview?
    private var previewPosition: Double?
    private var previewTimer: SwiftSignalKit.Timer?

    private var isTrying: Bool {
        return preview.map { $0.controller === controller } ?? false
    }

    /// The person moves the line of the moment a track is to be sent with: the track is heard from there. The track that
    /// plays is rewound; any other one begins, and what played before it is kept until `endTrying`.
    func tryMoment(of track: PlumaMusicTrack, at position: Double) {
        // Nothing plays: the one that was tried came to its end, and what played before it still waits.
        if let preview, preview.controller === current || current == nil {
            if preview.trackId == track.id, current != nil {
                seek(position)
            } else if let before = preview.before, (before.controller as? PlumaMusicTrackPlayer)?.currentTrack?.id == track.id {
                // Back to the track that played before: it is rewound itself, and there is nothing to put back.
                self.preview = nil
                show(before.controller)
                before.controller.plumaResume(at: position, isPlaying: true)
            } else {
                startPreview(of: track, at: position, before: preview.before)
            }
            return
        }
        preview = nil
        if let controller, controller.state.status != .stopped, controller.currentTrack?.id == track.id {
            seek(position)
            return
        }
        var before: Before?
        if let current, current.state.status != .stopped {
            before = Before(controller: current, position: current.currentTime, isPlaying: current.state.status == .playing)
        }
        startPreview(of: track, at: position, before: before)
    }

    private func startPreview(of track: PlumaMusicTrack, at position: Double, before: Before?) {
        stopSeeking()
        guard let controller = makeQueue([track], startingAt: track.id, position: position, shuffled: false, isPreview: true) else {
            return
        }
        preview = Preview(controller: controller, trackId: track.id, before: before)
        show(controller)
        controller.start()
    }

    /// The line moves with the pointer; the sound follows a few times a second, as every jump may read another part of the
    /// file, and a file that has just come takes a moment before it can be rewound.
    private func seek(_ position: Double) {
        previewPosition = position
        if previewTimer != nil {
            return
        }
        flushSeek()
        let timer = SwiftSignalKit.Timer(timeout: 0.25, repeat: true, completion: { [weak self] in
            guard let self else {
                return
            }
            if self.previewPosition == nil {
                self.stopSeeking()
            } else {
                self.flushSeek()
            }
        }, queue: .mainQueue())
        previewTimer = timer
        timer.start()
    }

    private func flushSeek() {
        guard let position = previewPosition, let controller, controller.state.status != .stopped else {
            previewPosition = nil
            return
        }
        if controller.plumaSeek(to: position) {
            previewPosition = nil
            _ = controller.play()
        }
    }

    private func stopSeeking() {
        previewTimer?.invalidate()
        previewTimer = nil
        previewPosition = nil
    }

    /// The track was sent, or the window closed: what played before is back at its place, paused if it was.
    func endTrying() {
        if preview == nil {
            flushSeek()
        }
        stopSeeking()
        guard let preview else {
            return
        }
        self.preview = nil
        if let current, current !== preview.controller {
            // The person has turned something else on meanwhile.
            return
        }
        if let before = preview.before {
            show(before.controller)
            before.controller.plumaResume(at: before.position, isPlaying: before.isPlaying)
        } else {
            preview.controller.complete()
        }
    }

    /// The section's track the person listens to and its place: not one that is being tried.
    var listened: PlumaMusicListened? {
        if let preview, preview.controller === current {
            guard let before = preview.before, let track = (before.controller as? PlumaMusicTrackPlayer)?.currentTrack else {
                return nil
            }
            return PlumaMusicListened(track: track, position: before.position)
        }
        guard let controller, controller.state.status != .stopped, let track = controller.currentTrack else {
            return nil
        }
        return PlumaMusicListened(track: track, position: controller.currentTime)
    }
}

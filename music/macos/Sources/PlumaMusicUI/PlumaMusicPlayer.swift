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
    private let requests: PlumaMusicRequests

    private weak var controller: PlumaMusicPlayerController?
    private let playbackPromise = ValuePromise<PlumaMusicPlayerController.Playback?>(nil, ignoreRepeated: true)
    private var playerDisposable: Disposable?
    private let startDisposable = MetaDisposable()
    private let startingPromise = ValuePromise<PlumaMusicRadioSeed?>(nil, ignoreRepeated: true)

    /// A track that cannot be played: the section says so.
    var trackFailed: ((PlumaMusicTrack, PlumaMusicError) -> Void)?

    init(context: any AccountContextProtocol, requests: PlumaMusicRequests) {
        self.context = context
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
    }

    var playback: Signal<PlumaMusicPlayerController.Playback?, NoError> {
        return playbackPromise.get()
    }

    /// The radio that is being made: the server takes a second or two.
    var starting: Signal<PlumaMusicRadioSeed?, NoError> {
        return startingPromise.get()
    }

    private func attach(_ controller: APController?) {
        // Another account's queue is its own section's.
        var controller = controller as? PlumaMusicPlayerController
        if controller?.context.peerId != context?.peerId {
            controller = nil
        }
        if self.controller !== controller {
            self.controller?.remove(listener: self)
            self.controller = controller
            controller?.add(listener: self)
        }
        publish()
    }

    private func publish() {
        playbackPromise.set(controller?.playback)
    }

    func songDidChanged(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func songDidChangedState(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func songDidStartPlaying(song: APSongItem, for controller: APController, animated: Bool) { publish() }
    func songDidStopPlaying(song: APSongItem, for controller: APController, animated: Bool) {}
    func playerDidChangedTimebase(song: APSongItem, for controller: APController, animated: Bool) {}
    func audioDidCompleteQueue(for controller: APController, animated: Bool) { publish() }

    // MARK: Commands

    private static func playable(_ tracks: [PlumaMusicTrack]) -> [PlumaMusicTrack] {
        return tracks.filter { !$0.isUnavailable }
    }

    /// A click on a track of a list: the list from it on. The track that plays is paused or goes on.
    func tap(_ track: PlumaMusicTrack, in tracks: [PlumaMusicTrack], more: Signal<[PlumaMusicTrack], NoError>? = nil) {
        if track.isUnavailable {
            trackFailed?(track, .trackUnavailable)
        } else if let controller, controller.playback?.trackId == track.id {
            _ = controller.playOrPause()
        } else {
            play(track, in: tracks, more: more)
        }
    }

    /// Plays `tracks` from `track` on, that one from `position` seconds; `more` gives the rest of a list that was read in
    /// part, page by page.
    func play(_ track: PlumaMusicTrack, in tracks: [PlumaMusicTrack], position: Double? = nil, shuffled: Bool = false, more: Signal<[PlumaMusicTrack], NoError>? = nil) {
        cancelStart()
        guard let context, let controller = PlumaMusicPlayerController(context: context, source: PlumaMusicPlayerSource(requests: requests), tracks: PlumaMusicPlayer.playable(tracks), startingAt: track.id, position: position, shuffled: shuffled, baseRate: FastSettings.playingMusicRate, volume: FastSettings.volumeRate) else {
            return
        }
        controller.trackFailed = { [weak self] track, error in
            self?.trackFailed?(track, error)
        }
        if let more {
            controller.extensionDisposable.set((more |> deliverOnMainQueue).start(next: { [weak controller] tracks in
                controller?.extend(with: PlumaMusicPlayer.playable(tracks))
            }))
        }
        AppActions.perform(.plumaMusicShowPlayer, context, controller)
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

    /// Whether there is a queue of the section to add to.
    var hasQueue: Bool {
        return controller?.playback != nil
    }

    /// Puts the tracks after the current one; with nothing of the section playing they begin to play.
    func playNext(_ tracks: [PlumaMusicTrack]) {
        if hasQueue, let controller {
            controller.playNext(PlumaMusicPlayer.playable(tracks))
        } else {
            _ = play(all: tracks, shuffled: false)
        }
    }

    func addToQueue(_ tracks: [PlumaMusicTrack]) {
        if hasQueue, let controller {
            controller.addToEnd(PlumaMusicPlayer.playable(tracks))
        } else {
            _ = play(all: tracks, shuffled: false)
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
}

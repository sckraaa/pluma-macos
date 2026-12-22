import Foundation
import Postbox
import SwiftSignalKit
import TelegramCore
import TelegramMedia

// pluma: the section's tracks among the messages of a chat the app's player goes through (ADR 0077 of the server
// repository, section 11). A message with a track has no document: to the player it is a music file with the catalog's
// names, and the document is asked for when the player comes to the message, that of the next one while this one plays.
// APChatMusicController asks this object before it plays an item itself (ci/area_music_edits.py).
final class PlumaMusicChatTracks {
    private struct Known {
        let track: PlumaMusicTrack
        /// The moment its sender chose, in seconds.
        let start: Int32?
    }

    /// Tracks in a row that cannot be played: after so many the player stops instead of running through the chat.
    private static let maxFailures = 5
    private static let maxReloads = 3

    private weak var controller: APChatMusicController?
    private let source: PlumaMusicPlayerSource
    private let reporter: PlumaMusicPlaybackReporter
    /// Of the messages the player has gone through; they are read on another queue.
    private let known = Atomic<[MessageId: Known]>(value: [:])

    private var files: [Int64: TelegramMediaFile] = [:]
    private(set) var isWaiting = false
    /// The document came while the person had it paused.
    private var isHeld = false
    /// The player came to the item by itself: when it cannot be played, the next one is.
    private var comesByItself = false
    private var failureCount = 0
    private var reloads: (trackId: Int64, count: Int) = (0, 0)

    private let loadDisposable = MetaDisposable()
    private let fetchDisposable = MetaDisposable()
    private let nextDisposable = MetaDisposable()
    private var replacedDisposable: Disposable?

    var trackFailed: ((PlumaMusicTrack, PlumaMusicError) -> Void)?

    init(controller: APChatMusicController, source: PlumaMusicPlayerSource) {
        self.controller = controller
        self.source = source
        self.reporter = PlumaMusicPlaybackReporter(send: source.report)
        self.replacedDisposable = (source.replacedTrackFiles() |> deliverOnMainQueue).start(next: { [weak self] trackId in
            self?.fileReplaced(trackId: trackId)
        })
    }

    deinit {
        loadDisposable.dispose()
        fetchDisposable.dispose()
        nextDisposable.dispose()
        replacedDisposable?.dispose()
        let reporter = self.reporter
        Queue.mainQueue().async {
            reporter.end()
        }
    }

    // MARK: The messages

    /// A message of the chat as the player's lists take it.
    func message(_ message: Message) -> Message {
        guard let media = message.plumaTrackMedia else {
            return message
        }
        _ = known.modify { current in
            var current = current
            current[message.id] = Known(track: media.track, start: media.startTimestamp)
            return current
        }
        return message.withUpdatedMedia([plumaMusicPlaceholderFile(media.track)])
    }

    func track(_ messageId: MessageId) -> PlumaMusicTrack? {
        return known.with { $0[messageId]?.track }
    }

    private func track(_ item: APSongItem?) -> PlumaMusicTrack? {
        return item.flatMap { track($0.entry.index.id) }
    }

    /// New items of the list get the documents that have come already.
    func prepare(_ transition: APTransition) {
        for case let item as APSongItem in transition.inserted.map(\.1) + transition.updated.map(\.1) {
            if let track = track(item), let file = files[track.id] {
                setFile(file, track: track, item: item)
            }
        }
    }

    private func setFile(_ file: TelegramMediaFile?, track: PlumaMusicTrack, item: APSongItem) {
        guard case let .song(message) = item.entry, let controller else {
            return
        }
        item.updateMetadata(from: APSongItem(.song(message.withUpdatedMedia([file ?? plumaMusicPlaceholderFile(track)])), controller.account))
    }

    private func setFile(_ file: TelegramMediaFile?, track: PlumaMusicTrack) {
        files[track.id] = file
        for case let item as APSongItem in controller?.pullItems ?? [] where self.track(item)?.id == track.id {
            setFile(file, track: track, item: item)
        }
    }

    // MARK: Playing

    /// Where a message begins: at its moment.
    func startPosition(_ item: APSongItem) -> Double? {
        return known.with { $0[item.entry.index.id]?.start }.map(Double.init)
    }

    /// true: the item is a track without its document, which the player waits for; the player plays any other itself.
    func waits(for item: APSongItem) -> Bool {
        loadDisposable.set(nil)
        fetchDisposable.set(nil)
        isWaiting = false
        isHeld = false
        let comesByItself = self.comesByItself
        self.comesByItself = false
        guard let controller, let track = track(item) else {
            failureCount = 0
            reporter.end()
            return false
        }
        reporter.begin(controller)
        if reloads.trackId != track.id {
            reloads = (track.id, 0)
        }
        if let file = source.localFile(track.id) {
            setFile(file, track: track)
        } else if files[track.id]?.resource is LocalFileReferenceMediaResource {
            setFile(nil, track: track)
        }
        if files[track.id] != nil {
            fetch(item, track: track)
            loadNext()
            return false
        }
        isWaiting = true
        nextDisposable.set(nil)
        controller.playbackGeneration &+= 1
        controller.controlCenter.activate()
        controller.state.status = .playing
        item.state = .fetching(0)
        loadDisposable.set((source.trackFile(track.id) |> deliverOnMainQueue).start(next: { [weak self, weak item] result in
            guard let self, let item, let controller = self.controller, controller.song === item else {
                return
            }
            self.setFile(plumaMusicPlayableFile(result.file, track), track: track)
            if controller.state.status == .paused {
                self.isHeld = true
            } else {
                controller.play(with: item)
            }
        }, error: { [weak self, weak item] error in
            guard let self, let item, self.controller?.song === item else {
                return
            }
            self.failed(track, error: error, goesOn: comesByItself)
        }))
        return true
    }

    /// The player reads what is on this Mac; the click on a music file of a chat fetches it, here the queue does.
    private func fetch(_ item: APSongItem, track: PlumaMusicTrack) {
        guard let controller else {
            return
        }
        fetchDisposable.set((fetchedMediaResource(mediaBox: controller.account.postbox.mediaBox, userLocation: item.userLocation, userContentType: .audio, reference: item.reference, statsCategory: .audio)
        |> deliverOnMainQueue).start(error: { [weak self] _ in
            self?.fileReplaced(trackId: track.id)
        }))
    }

    private func failed(_ track: PlumaMusicTrack, error: PlumaMusicError, goesOn: Bool) {
        guard let controller else {
            return
        }
        trackFailed?(track, error)
        failureCount += 1
        // Only what is wrong with this track alone lets the player go on: when the section is out of reach, so are the rest.
        let isTracksOwn = error == .trackUnavailable || error == .notFound
        if goesOn, isTracksOwn, failureCount < PlumaMusicChatTracks.maxFailures, controller.state.repeatState != .one {
            controller.audioPlayerDidFinishPlaying()
        } else {
            controller.complete()
        }
    }

    func soundStarted() {
        failureCount = 0
    }

    func willGoOn() {
        comesByItself = true
    }

    /// Goes on after a pause while there is no sound yet; false when the player goes on itself.
    func play() -> Bool {
        guard isWaiting, let controller, let song = controller.song, controller.state.status == .paused else {
            return false
        }
        controller.controlCenter.activate()
        if isHeld {
            isHeld = false
            controller.play(with: song)
        } else {
            controller.state.status = .playing
        }
        return true
    }

    func stopped() {
        loadDisposable.set(nil)
        fetchDisposable.set(nil)
        reporter.endSoon()
    }

    func ended() {
        isWaiting = false
        isHeld = false
        loadDisposable.set(nil)
        fetchDisposable.set(nil)
        nextDisposable.set(nil)
        reporter.end()
    }

    // MARK: What is next

    /// "Next" goes to an earlier message, but in the reversed order; nothing is known ahead of a shuffle.
    var upcoming: [PlumaMusicQueueItem] {
        guard let controller, controller.current >= 0 else {
            return []
        }
        let items = controller.pullItems
        let rest: [APItem]
        switch controller.state.orderState {
        case .normal:
            rest = items.prefix(controller.current).reversed()
        case .reversed:
            rest = Array(items.dropFirst(controller.current + 1))
        case .random:
            rest = []
        }
        return rest.compactMap { $0 as? APSongItem }.map { item in
            PlumaMusicQueueItem(messageId: item.entry.index.id, track: track(item), title: item.songName, performer: item.performerName)
        }
    }

    private func loadNext() {
        nextDisposable.set(nil)
        guard let next = upcoming.first?.track, files[next.id] == nil, source.localFile(next.id) == nil else {
            return
        }
        // A failure here is nobody's yet: the document is asked for again when the player comes to the message.
        nextDisposable.set((source.trackFile(next.id) |> deliverOnMainQueue).start(next: { [weak self] result in
            self?.setFile(plumaMusicPlayableFile(result.file, next), track: next)
        }))
    }

    /// The server dropped a track's file, or its reference is no longer good: the current track goes on from where it was
    /// once the new document is there.
    private func fileReplaced(trackId: Int64) {
        guard let controller, files[trackId] != nil, let track = known.with({ $0.values.first(where: { $0.track.id == trackId })?.track }) else {
            return
        }
        let isCurrent = controller.state.status != .stopped && self.track(controller.song)?.id == trackId
        let position = controller.currentTime
        let isPaused = controller.state.status == .paused
        setFile(nil, track: track)
        guard isCurrent else {
            return
        }
        let count = reloads.trackId == trackId ? reloads.count + 1 : 1
        guard count <= PlumaMusicChatTracks.maxReloads else {
            failed(track, error: .unavailable, goesOn: false)
            return
        }
        reloads = (trackId, count)
        controller.plumaResume(at: position, isPlaying: !isPaused)
    }
}

extension APChatMusicController: PlumaMusicTrackPlayer {
    public var currentTrack: PlumaMusicTrack? {
        return currentSong.flatMap { plumaTracks.track($0.entry.index.id) }
    }

    public var isWaiting: Bool {
        return plumaTracks.isWaiting
    }

    public var upcoming: [PlumaMusicQueueItem] {
        return plumaTracks.upcoming
    }

    public func soundStarted() {
        plumaTracks.soundStarted()
    }

    /// A track the player had to give up.
    public var plumaTrackFailed: ((PlumaMusicTrack, PlumaMusicError) -> Void)? {
        get { return plumaTracks.trackFailed }
        set { plumaTracks.trackFailed = newValue }
    }
}

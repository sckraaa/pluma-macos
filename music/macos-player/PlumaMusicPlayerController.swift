import Foundation
import LoomNative
import Postbox
import QuartzCore
import SwiftSignalKit
import TelegramContext
import TelegramCore
import TelegramMedia

// pluma: the queue of the Music section in the app's own player (ADR 0077 of the server repository, section 10), as
// APProfileSavedController is the queue of a profile. The bar over the chats, the list of the queue, the media keys, the
// lock screen and the background are the app's.
//
// A track of the section is no message of a chat: its document comes from `plumaMusic.getTrackFile` when the queue is
// about to need it, for the current track and the next one. Until then the item is a message around an empty document
// with the catalog's names and cover, and the player waits for it (MUSIC_TRACK_PREPARING is usual for a track nobody has
// played lately).

/// What a queue asks the server.
public struct PlumaMusicPlayerSource {
    public let trackFile: (Int64) -> Signal<PlumaMusicTrackFile, PlumaMusicError>
    /// The tracks whose document was replaced while it was being read.
    public let replacedTrackFiles: () -> Signal<Int64, NoError>
    public let report: (PlumaMusicPlaybackReports.Report) -> Signal<Never, PlumaMusicError>

    public init(trackFile: @escaping (Int64) -> Signal<PlumaMusicTrackFile, PlumaMusicError>, replacedTrackFiles: @escaping () -> Signal<Int64, NoError>, report: @escaping (PlumaMusicPlaybackReports.Report) -> Signal<Never, PlumaMusicError>) {
        self.trackFile = trackFile
        self.replacedTrackFiles = replacedTrackFiles
        self.report = report
    }

    public init(requests: PlumaMusicRequests) {
        self.init(trackFile: { plumaMusicTrackFile(requests: requests, trackId: $0) }, replacedTrackFiles: { requests.replacedTrackFiles() }, report: { report in
            requests.reportPlayback(trackId: report.trackId, position: report.position, state: report.state)
        })
    }
}

public final class PlumaMusicPlayerController: APController {
    public enum Phase: Equatable {
        /// The server gets the recording ready, or the sound has not come yet.
        case waiting
        case playing
        case paused
    }

    public struct Playback: Equatable {
        public let trackId: Int64
        public let phase: Phase
    }

    private struct Entry {
        let track: PlumaMusicTrack
        let item: APSongItem
    }

    private enum Failure {
        /// The person asked for this very track: nothing else plays instead of it.
        case stop
        /// The queue came to it by itself: it goes on.
        case skip
    }

    private static let maxReloads = 3

    private let source: PlumaMusicPlayerSource
    private let reporter: PlumaMusicPlaybackReporter
    private let startsShuffled: Bool
    private var startPosition: Double?

    /// In the order of the list. The base class goes from the last of its items to the first, as a chat goes from a message
    /// to an earlier one, so its `items` are these reversed.
    private var queue: [Entry] = []
    private var files: [Int64: TelegramMediaFile] = [:]
    /// The current item has no document yet.
    private var isWaiting = false
    /// Its document came while the person had it paused.
    private var isHeld = false
    private var failure: Failure = .stop
    private var failedCount = 0
    private var reloads: (trackId: Int64, count: Int) = (0, 0)
    /// What the shuffle goes to next, chosen ahead so that its document can be asked for.
    private var shuffledNext: MessageId?

    private let loadDisposable = MetaDisposable()
    private let fetchDisposable = MetaDisposable()
    private let coverDisposable = MetaDisposable()
    private let nextDisposable = MetaDisposable()
    private let nextFetchDisposable = MetaDisposable()
    private var replacedDisposable: Disposable?
    /// The rest of the list the queue was made of, while it is being read.
    public let extensionDisposable = MetaDisposable()

    /// A track the player had to give up.
    public var trackFailed: ((PlumaMusicTrack, PlumaMusicError) -> Void)?

    private let messagesPromise = ValuePromise<[Message]>([], ignoreRepeated: false)
    /// The queue as messages, for the player's own list; the first plays first.
    public var queueMessages: Signal<[Message], NoError> {
        return messagesPromise.get()
    }

    /// nil without a track to begin with.
    public init?(context: any AccountContextProtocol, source: PlumaMusicPlayerSource, tracks: [PlumaMusicTrack], startingAt trackId: Int64, position: Double? = nil, shuffled: Bool = false, baseRate: Double = 1.0, volume: Float = 1.0) {
        var seen = Set<Int64>()
        let tracks = tracks.filter { seen.insert($0.id).inserted }
        guard let index = tracks.firstIndex(where: { $0.id == trackId }) else {
            return nil
        }
        self.source = source
        self.reporter = PlumaMusicPlaybackReporter(send: source.report)
        self.startsShuffled = shuffled
        self.startPosition = position
        super.init(context: context, streamable: true, baseRate: baseRate, volume: volume)
        self.setQueue(tracks.map(makeEntry), current: nil)
        self.current = tracks.count - 1 - index
        self.replacedDisposable = (source.replacedTrackFiles() |> deliverOnMainQueue).start(next: { [weak self] trackId in
            self?.fileReplaced(trackId: trackId)
        })
    }

    public required convenience init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    deinit {
        extensionDisposable.dispose()
        loadDisposable.dispose()
        fetchDisposable.dispose()
        coverDisposable.dispose()
        nextDisposable.dispose()
        nextFetchDisposable.dispose()
        replacedDisposable?.dispose()
        let reporter = self.reporter
        Queue.mainQueue().async {
            reporter.end()
        }
    }

    public override func start() {
        super.start()
        if startsShuffled {
            toggleShuffle()
        }
        ready.set(.single(true))
        dequeueCurrent()
    }

    public override var canMakeRepeat: Bool {
        return true
    }

    // MARK: What plays

    private func entry(of item: APSongItem?) -> Entry? {
        return item.flatMap { item in queue.first(where: { $0.item === item }) }
    }

    public var currentTrack: PlumaMusicTrack? {
        return entry(of: currentSong)?.track
    }

    public func track(messageId: MessageId) -> PlumaMusicTrack? {
        return queue.first(where: { $0.item.entry.index.id == messageId })?.track
    }

    /// The cover of a track of the queue at the size of a row of a list.
    public func cover(messageId: MessageId) -> TelegramMediaImage? {
        return track(messageId: messageId)?.cover.flatMap { plumaMusicCover($0, pixels: 80) }
    }

    public var playback: Playback? {
        guard state.status != .stopped, let song = currentSong, let track = entry(of: song)?.track else {
            return nil
        }
        if state.status == .paused {
            return Playback(trackId: track.id, phase: .paused)
        }
        switch song.status.status {
        case .playing where !isWaiting:
            return Playback(trackId: track.id, phase: .playing)
        default:
            return Playback(trackId: track.id, phase: .waiting)
        }
    }

    /// What the player's bar says under the title while there is no sound yet.
    public var waitingText: String? {
        return isWaiting && state.status != .stopped ? localizedString("Pluma.Music.Preparing") : nil
    }

    // MARK: The queue

    public func playNext(_ tracks: [PlumaMusicTrack]) {
        insert(tracks, atEnd: false)
    }

    public func addToEnd(_ tracks: [PlumaMusicTrack]) {
        insert(tracks, atEnd: true)
    }

    /// More of the list the queue was made of, in its order. Tracks that are in the queue already stay where they are.
    public func extend(with tracks: [PlumaMusicTrack]) {
        var seen = Set(queue.map(\.track.id))
        let added = tracks.filter { seen.insert($0.id).inserted }
        if !added.isEmpty {
            setQueue(queue + added.map(makeEntry), current: currentSong)
            loadNext()
        }
    }

    /// A track is in a queue once: added again, it moves.
    private func insert(_ tracks: [PlumaMusicTrack], atEnd: Bool) {
        guard let song = currentSong, let currentEntry = entry(of: song) else {
            return
        }
        var seen: Set<Int64> = [currentEntry.track.id]
        let tracks = tracks.filter { seen.insert($0.id).inserted }
        guard let first = tracks.first else {
            return
        }
        var known: [Int64: Entry] = [:]
        for entry in queue {
            known[entry.track.id] = entry
        }
        let added = tracks.map { known[$0.id] ?? makeEntry($0) }
        let addedIds = Set(tracks.map(\.id))
        var result = queue.filter { !addedIds.contains($0.track.id) }
        // "Next" is before the current one when the order goes up the list.
        let position = result.firstIndex(where: { $0.item === song }) ?? 0
        if state.orderState == .reversed {
            result.insert(contentsOf: added.reversed(), at: atEnd ? 0 : position)
        } else {
            result.insert(contentsOf: added, at: atEnd ? result.count : position + 1)
        }
        setQueue(result, current: song)
        if state.orderState == .random, !atEnd {
            shuffledNext = messageId(trackId: first.id)
        }
        loadNext()
    }

    private func messageId(trackId: Int64) -> MessageId? {
        return queue.first(where: { $0.track.id == trackId })?.item.entry.index.id
    }

    private func setQueue(_ entries: [Entry], current song: APSongItem?) {
        let playedItems = played.compactMap { index in pullItems.indices.contains(index) ? pullItems[index] : nil }
        queue = entries
        // The place in the list is in the message's time: the player's list is sorted by it.
        for (index, entry) in entries.enumerated() {
            update(entry, place: index)
        }
        let reversed: [APItem] = entries.reversed().map(\.item)
        _ = items.swap(reversed)
        played = playedItems.compactMap { item in reversed.firstIndex(where: { $0 === item }) }
        if let song, let index = reversed.firstIndex(where: { $0 === song }) {
            current = index
        }
        messagesPromise.set(messages)
        // The media keys follow what "next" and "previous" can do.
        notifyGlobalStateChanged(animated: false)
    }

    private var messages: [Message] {
        return queue.compactMap { entry in
            if case let .song(message) = entry.item.entry {
                return message
            }
            return nil
        }
    }

    private func makeEntry(_ track: PlumaMusicTrack) -> Entry {
        var id = PlumaMusicPlayerController.messageId(trackId: track.id)
        // Two tracks of a queue never share a message, whatever their ids fold to.
        while let other = messageOwners[id], other != track.id {
            id = id == Int32.max ? 1 : id + 1
        }
        messageOwners[id] = track.id
        messageIds[track.id] = id
        return Entry(track: track, item: APSongItem(.song(message(track, place: 0)), account))
    }

    private var messageOwners: [Int32: Int64] = [:]
    private var messageIds: [Int64: Int32] = [:]

    /// A positive number of the track's id, the same for the same track.
    static func messageId(trackId: Int64) -> Int32 {
        let bits = UInt64(bitPattern: trackId)
        let folded = UInt32(truncatingIfNeeded: bits) ^ UInt32(truncatingIfNeeded: bits >> 32)
        return max(1, Int32(folded & 0x7fffffff))
    }

    /// The message around a track, as upstream has one for a profile's music (AudioPlayerListLoomLibrary). Without the
    /// document yet it is only to be shown.
    private func message(_ track: PlumaMusicTrack, place: Int) -> Message {
        let id = messageIds[track.id] ?? PlumaMusicPlayerController.messageId(trackId: track.id)
        let file = files[track.id] ?? plumaMusicPlaceholderFile(track: track)
        return Message(file, stableId: UInt32(bitPattern: id), messageId: MessageId(peerId: context.peerId, namespace: Namespaces.Message.Local, id: id), timestamp: Int32.max - Int32(clamping: place))
    }

    private func update(_ entry: Entry, place: Int) {
        entry.item.updateMetadata(from: APSongItem(.song(message(entry.track, place: place)), account))
    }

    private func filesChanged(trackId: Int64) {
        if let place = queue.firstIndex(where: { $0.track.id == trackId }) {
            update(queue[place], place: place)
            messagesPromise.set(messages)
        }
    }

    // MARK: Playing

    override func plumaStartPosition(_ item: APSongItem) -> Double? {
        defer { startPosition = nil }
        return startPosition
    }

    override func play(with item: APSongItem) {
        loadDisposable.set(nil)
        isHeld = false
        reporter.begin(self)
        fetchCover(item)
        let failure = self.failure
        self.failure = .stop
        guard let entry = entry(of: item) else {
            return
        }
        if reloads.trackId != entry.track.id {
            reloads = (entry.track.id, 0)
        }
        if files[entry.track.id] != nil {
            begin(item)
        } else {
            wait(entry, failure: failure)
        }
    }

    private func begin(_ item: APSongItem) {
        isWaiting = false
        fetch(item)
        super.play(with: item)
        loadNext()
    }

    /// The panel of the media keys shows a cover that is on this Mac and does not ask for it.
    private func fetchCover(_ item: APSongItem) {
        guard let resource = item.coverResource, let cover = entry(of: item)?.track.cover else {
            coverDisposable.set(nil)
            return
        }
        coverDisposable.set(fetchedMediaResource(mediaBox: account.postbox.mediaBox, userLocation: .other, userContentType: .image, reference: ImageMediaReference.standalone(media: cover).resourceReference(resource)).start())
    }

    /// The player reads what is on this Mac (its `fetchAutomatically` is off): in a chat the click on the message fetches
    /// the file, here the queue does.
    private func fetch(_ item: APSongItem) {
        let trackId = entry(of: item)?.track.id
        fetchDisposable.set((fetchedMediaResource(mediaBox: account.postbox.mediaBox, userLocation: item.userLocation, userContentType: .audio, reference: item.reference, statsCategory: .audio)
        |> deliverOnMainQueue).start(error: { [weak self] _ in
            // The document cannot be read, and its reference could not be had again: the track is asked for anew.
            if let trackId {
                self?.fileReplaced(trackId: trackId)
            }
        }))
    }

    private func wait(_ entry: Entry, failure: Failure) {
        // As the base class counts a playback: `dequeueCurrent` checks that this one is still the last.
        playbackGeneration &+= 1
        isWaiting = true
        // Nothing is read ahead while the person waits for this one.
        nextDisposable.set(nil)
        nextFetchDisposable.set(nil)
        controlCenter.activate()
        state.status = .playing
        entry.item.state = .fetching(0)
        let trackId = entry.track.id
        loadDisposable.set((source.trackFile(trackId) |> deliverOnMainQueue).start(next: { [weak self] file in
            guard let self, self.song === entry.item else {
                return
            }
            self.received(file, track: entry.track)
            if self.state.status == .paused {
                self.isHeld = true
            } else {
                self.begin(entry.item)
            }
        }, error: { [weak self] error in
            guard let self, self.song === entry.item else {
                return
            }
            self.failed(entry, error: error, failure: failure)
        }))
    }

    private func received(_ file: PlumaMusicTrackFile, track: PlumaMusicTrack) {
        files[track.id] = plumaMusicPlayableFile(file.file, track: track)
        filesChanged(trackId: track.id)
    }

    private func failed(_ entry: Entry, error: PlumaMusicError, failure: Failure) {
        trackFailed?(entry.track, error)
        failedCount += 1
        // Only what is wrong with this track alone lets the queue go on: when the section is out of reach, so are the rest.
        let isTracksOwn = error == .trackUnavailable || error == .notFound
        if case .skip = failure, isTracksOwn, failedCount < queue.count, state.repeatState != .one {
            self.failure = .skip
            audioPlayerDidFinishPlaying()
        } else {
            complete()
        }
    }

    public override func play() -> Bool {
        guard isWaiting, let song, state.status == .paused else {
            return super.play()
        }
        controlCenter.activate()
        if isHeld {
            isHeld = false
            begin(song)
        } else {
            state.status = .playing
        }
        return true
    }

    public override func stop() {
        loadDisposable.set(nil)
        fetchDisposable.set(nil)
        // Between two tracks of a queue the player stops for a moment too; `play(with:)` follows then.
        reporter.endSoon()
        super.stop()
    }

    public override func complete() {
        cancel()
        super.complete()
        reporter.end()
    }

    public override func cleanup() {
        cancel()
        super.cleanup()
        reporter.end()
    }

    private func cancel() {
        isWaiting = false
        isHeld = false
        loadDisposable.set(nil)
        fetchDisposable.set(nil)
        nextDisposable.set(nil)
        nextFetchDisposable.set(nil)
        extensionDisposable.set(nil)
    }

    public override func audioPlayerDidFinishPlaying() {
        failure = .skip
        super.audioPlayerDidFinishPlaying()
    }

    @discardableResult public override func next() -> Bool {
        failure = .skip
        if state.orderState == .random, let index = shuffledNextIndex, nextEnabled {
            if remainingShuffled.isEmpty {
                played.removeAll()
            }
            if current >= 0 {
                played.append(current)
            }
            current = index
            dequeueCurrent()
            return true
        }
        return super.next()
    }

    @discardableResult public override func prev() -> Bool {
        failure = .skip
        return super.prev()
    }

    public override func nextOrderState() {
        super.nextOrderState()
        orderChanged()
    }

    public override func toggleShuffle() {
        super.toggleShuffle()
        orderChanged()
    }

    public override func nextRepeatState() {
        super.nextRepeatState()
        loadNext()
    }

    private func orderChanged() {
        shuffledNext = nil
        loadNext()
    }

    private var remainingShuffled: [Int] {
        return pullItems.indices.filter { $0 != current && !played.contains($0) }
    }

    private var shuffledNextIndex: Int? {
        guard let shuffledNext, let index = pullItems.firstIndex(where: { $0.entry.index.id == shuffledNext }), index != current else {
            return nil
        }
        return index
    }

    /// What plays after the current track by itself; nil when nothing does.
    private var nextIndex: Int? {
        let count = pullItems.count
        guard count > 1, current >= 0 else {
            return nil
        }
        let wraps = state.repeatState == .circle
        switch state.orderState {
        case .normal:
            return current > 0 ? current - 1 : (wraps ? count - 1 : nil)
        case .reversed:
            return current < count - 1 ? current + 1 : (wraps ? 0 : nil)
        case .random:
            let remaining = remainingShuffled
            if remaining.isEmpty, !wraps {
                return nil
            }
            if let index = shuffledNextIndex, remaining.isEmpty || remaining.contains(index) {
                return index
            }
            let index = (remaining.isEmpty ? pullItems.indices.filter { $0 != current } : remaining).randomElement()
            shuffledNext = index.map { pullItems[$0].entry.index.id }
            return index
        }
    }

    /// Asks for the next track's document while the current one plays, and reads it once the current one is whole.
    private func loadNext() {
        guard !isWaiting, song != nil, let index = nextIndex, let next = entry(of: pullItems[index] as? APSongItem) else {
            nextDisposable.set(nil)
            nextFetchDisposable.set(nil)
            return
        }
        if files[next.track.id] != nil {
            nextDisposable.set(nil)
            fetchNext(next)
            return
        }
        nextFetchDisposable.set(nil)
        // A failure here is nobody's yet: the queue asks again when it comes to the track.
        nextDisposable.set((source.trackFile(next.track.id) |> deliverOnMainQueue).start(next: { [weak self] file in
            guard let self else {
                return
            }
            self.received(file, track: next.track)
            self.fetchNext(next)
        }))
    }

    private func fetchNext(_ next: Entry) {
        guard let song else {
            return
        }
        let mediaBox = account.postbox.mediaBox
        let reference = next.item.reference
        let userLocation = next.item.userLocation
        nextFetchDisposable.set((mediaBox.resourceStatus(song.resource)
        |> filter { $0 == .Local }
        |> take(1)
        |> mapToSignal { _ -> Signal<Never, NoError> in
            return fetchedMediaResource(mediaBox: mediaBox, userLocation: userLocation, userContentType: .audio, reference: reference, statsCategory: .audio)
            |> ignoreValues
            |> `catch` { _ -> Signal<Never, NoError> in
                return .complete()
            }
        }).start())
    }

    /// The server dropped a track's file, or its reference is no longer good and another document took its place: the
    /// current track goes on from where it was once the new one is there.
    private func fileReplaced(trackId: Int64) {
        guard files.removeValue(forKey: trackId) != nil else {
            return
        }
        guard let song, let entry = entry(of: song), entry.track.id == trackId, state.status != .stopped else {
            filesChanged(trackId: trackId)
            loadNext()
            return
        }
        let position = currentTime
        let isPaused = state.status == .paused
        let count = reloads.trackId == trackId ? reloads.count + 1 : 1
        filesChanged(trackId: trackId)
        guard count <= PlumaMusicPlayerController.maxReloads else {
            failed(entry, error: .unavailable, failure: .stop)
            return
        }
        reloads = (trackId, count)
        startPosition = position
        dequeueCurrent()
        if isPaused {
            _ = pause()
        }
    }

    /// The sound of the current track came: what failed before it is forgotten.
    fileprivate func soundStarted() {
        failedCount = 0
    }
}

/// Tells the server what plays of one queue (PlumaMusicPlaybackReports): it listens to the player as its bar does, and
/// outlives it for the last word.
private final class PlumaMusicPlaybackReporter: NSObject, APDelegate {
    private let send: (PlumaMusicPlaybackReports.Report) -> Signal<Never, PlumaMusicError>
    private var reports = PlumaMusicPlaybackReports()
    private var last: PlumaMusicPlaybackReports.Playback?
    private var endToken = 0
    private var timer: SwiftSignalKit.Timer?
    private var wakeTime: Double?

    init(send: @escaping (PlumaMusicPlaybackReports.Report) -> Signal<Never, PlumaMusicError>) {
        self.send = send
        super.init()
    }

    /// A track of the queue is about to play.
    func begin(_ controller: PlumaMusicPlayerController) {
        endToken += 1
        controller.add(listener: self)
    }

    func endSoon() {
        endToken += 1
        let token = endToken
        Queue.mainQueue().async {
            if self.endToken == token {
                self.end()
            }
        }
    }

    func end() {
        endToken += 1
        update(nil)
    }

    private func changed(_ song: APSongItem, _ controller: APController) {
        guard let controller = controller as? PlumaMusicPlayerController, controller.currentSong === song, let track = controller.currentTrack, controller.state.status != .stopped else {
            return
        }
        let isPlaying: Bool
        switch song.status.status {
        case .playing:
            isPlaying = true
            controller.soundStarted()
        case .paused:
            isPlaying = false
        case let .buffering(_, whilePlaying):
            // The sound that stops for the network is still being listened to; a track that has not begun is not.
            isPlaying = whilePlaying && last?.trackId == track.id && last?.isPlaying == true
        }
        update(PlumaMusicPlaybackReports.Playback(trackId: track.id, position: controller.currentTime, isPlaying: isPlaying && controller.state.status == .playing))
    }

    private func update(_ playback: PlumaMusicPlaybackReports.Playback?) {
        last = playback
        let now = CACurrentMediaTime()
        for report in reports.update(playback, now: now) {
            _ = (send(report) |> deliverOnMainQueue).start(error: { [weak self] error in
                // Any other failure is made good by the next report, and the server forgets a state that is not renewed.
                guard let self, case let .limitExceeded(seconds) = error, report.state == .playing else {
                    return
                }
                self.reports.refused(retryAfter: Double(seconds), now: CACurrentMediaTime())
                self.schedule()
            })
        }
        schedule()
    }

    private func schedule() {
        let wakeTime = reports.wakeTime
        guard wakeTime != self.wakeTime else {
            return
        }
        self.wakeTime = wakeTime
        timer?.invalidate()
        timer = nil
        guard let wakeTime else {
            return
        }
        let timer = SwiftSignalKit.Timer(timeout: max(0.1, wakeTime - CACurrentMediaTime()), repeat: false, completion: { [weak self] in
            guard let self else {
                return
            }
            self.wakeTime = nil
            self.update(self.last)
        }, queue: Queue.mainQueue())
        self.timer = timer
        timer.start()
    }

    func songDidChanged(song: APSongItem, for controller: APController, animated: Bool) { changed(song, controller) }
    func songDidChangedState(song: APSongItem, for controller: APController, animated: Bool) { changed(song, controller) }
    func songDidStartPlaying(song: APSongItem, for controller: APController, animated: Bool) { changed(song, controller) }
    func songDidStopPlaying(song: APSongItem, for controller: APController, animated: Bool) {}
    func playerDidChangedTimebase(song: APSongItem, for controller: APController, animated: Bool) { changed(song, controller) }
    func audioDidCompleteQueue(for controller: APController, animated: Bool) {}
}

/// The track's document, asked for until the server has the recording (PlumaMusicWaiting).
public func plumaMusicTrackFile(requests: PlumaMusicRequests, trackId: Int64) -> Signal<PlumaMusicTrackFile, PlumaMusicError> {
    func attempt(_ waiting: PlumaMusicWaiting) -> Signal<PlumaMusicTrackFile, PlumaMusicError> {
        return requests.trackFile(id: trackId)
        |> `catch` { error -> Signal<PlumaMusicTrackFile, PlumaMusicError> in
            var waiting = waiting
            switch waiting.decide(error: error, now: CFAbsoluteTimeGetCurrent()) {
            case let .retry(after):
                return .complete()
                |> delay(after, queue: Queue.concurrentDefaultQueue())
                |> then(attempt(waiting))
            case let .fail(error):
                return .fail(error)
            }
        }
    }
    return Signal { subscriber in
        return attempt(PlumaMusicWaiting(startTime: CFAbsoluteTimeGetCurrent())).start(next: subscriber.putNext, error: subscriber.putError, completed: subscriber.putCompletion)
    }
}

private func plumaMusicAttributes(track: PlumaMusicTrack, duration: Int?) -> [TelegramMediaFileAttribute] {
    return [.Audio(isVoice: false, duration: duration ?? Int(track.duration), title: track.title, performer: track.performer, waveform: nil)]
}

/// The document with the catalog's names and cover, whatever is written in the recording itself.
private func plumaMusicPlayableFile(_ file: TelegramMediaFile, track: PlumaMusicTrack) -> TelegramMediaFile {
    let other = file.attributes.filter { attribute in
        if case .Audio = attribute {
            return false
        }
        return true
    }
    return file
    .withUpdatedAttributes(other + plumaMusicAttributes(track: track, duration: file.duration.flatMap { $0 >= 1.0 ? Int($0) : nil }))
    .withUpdatedPreviewRepresentations(plumaMusicPreview(track))
}

/// A cover with its smallest photo that is at least `pixels` wide: a list of a hundred rows needs no photo for a page.
public func plumaMusicCover(_ image: TelegramMediaImage, pixels: Int32) -> TelegramMediaImage? {
    let representations = image.representations.sorted { $0.dimensions.width < $1.dimensions.width }
    guard let representation = representations.first(where: { $0.dimensions.width >= pixels }) ?? representations.last else {
        return nil
    }
    return TelegramMediaImage(imageId: image.imageId, representations: [representation], immediateThumbnailData: image.immediateThumbnailData, reference: image.reference, partialReference: image.partialReference, flags: image.flags)
}

/// The cover the panel of the media keys and the lock screen show.
private func plumaMusicPreview(_ track: PlumaMusicTrack) -> [TelegramMediaImageRepresentation] {
    return track.cover.flatMap { plumaMusicCover($0, pixels: 300) }?.representations ?? []
}

private func plumaMusicPlaceholderFile(track: PlumaMusicTrack) -> TelegramMediaFile {
    return TelegramMediaFile(fileId: MediaId(namespace: Namespaces.Media.LocalFile, id: track.id), partialReference: nil, resource: EmptyMediaResource(), previewRepresentations: plumaMusicPreview(track), videoThumbnails: [], immediateThumbnailData: nil, mimeType: "audio/mp4", size: nil, attributes: plumaMusicAttributes(track: track, duration: nil), alternativeRepresentations: [])
}

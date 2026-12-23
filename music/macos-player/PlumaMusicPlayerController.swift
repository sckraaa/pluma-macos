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
    /// The document of a track that is on this Mac (PlumaMusicOfflineStore); nil for one that is not.
    public let localFile: (Int64) -> TelegramMediaFile?
    /// The tracks whose document was replaced while it was being read.
    public let replacedTrackFiles: () -> Signal<Int64, NoError>
    /// Music like a track, to go on with after the end of a queue.
    public let radio: (Int64) -> Signal<[PlumaMusicTrack], PlumaMusicError>
    public let report: (PlumaMusicPlaybackReports.Report) -> Signal<Never, PlumaMusicError>

    public init(trackFile: @escaping (Int64) -> Signal<PlumaMusicTrackFile, PlumaMusicError>, localFile: @escaping (Int64) -> TelegramMediaFile?, replacedTrackFiles: @escaping () -> Signal<Int64, NoError>, radio: @escaping (Int64) -> Signal<[PlumaMusicTrack], PlumaMusicError>, report: @escaping (PlumaMusicPlaybackReports.Report) -> Signal<Never, PlumaMusicError>) {
        self.trackFile = trackFile
        self.localFile = localFile
        self.replacedTrackFiles = replacedTrackFiles
        self.radio = radio
        self.report = report
    }

    public init(engine: TelegramEngine) {
        let requests = engine.plumaMusic
        let offline = engine.plumaMusicOffline
        self.init(trackFile: { requests.preparedTrackFile(id: $0) }, localFile: { offline.file(trackId: $0) }, replacedTrackFiles: { requests.replacedTrackFiles() }, radio: { requests.radio(seed: .track($0), limit: 30) }, report: { report in
            requests.reportPlayback(trackId: report.trackId, position: report.position, state: report.state)
        })
    }
}

public enum PlumaMusicPhase: Equatable {
    /// The server gets the recording ready, or the sound has not come yet.
    case waiting
    case playing
    case paused
}

public struct PlumaMusicPlayback: Equatable {
    public let trackId: Int64
    public let phase: PlumaMusicPhase
}

/// One line of the list of what plays next: a track of the section, or another music file of a chat.
public struct PlumaMusicQueueItem: Equatable {
    public let messageId: MessageId
    public let track: PlumaMusicTrack?
    public let title: String
    public let performer: String

    public init(messageId: MessageId, track: PlumaMusicTrack?, title: String, performer: String) {
        self.messageId = messageId
        self.track = track
        self.title = title
        self.performer = performer
    }
}

/// A queue of the app's player that has tracks of the section in it: the section's own queue, or the music of a chat.
public protocol PlumaMusicTrackPlayer: APController {
    /// nil while something else of a chat plays.
    var currentTrack: PlumaMusicTrack? { get }
    /// The current track has no document yet.
    var isWaiting: Bool { get }
    var upcoming: [PlumaMusicQueueItem] { get }
    /// The first sound of the current track came.
    func soundStarted()
}

public extension PlumaMusicTrackPlayer {
    var playback: PlumaMusicPlayback? {
        guard state.status != .stopped, let song = currentSong, let track = currentTrack else {
            return nil
        }
        if state.status == .paused {
            return PlumaMusicPlayback(trackId: track.id, phase: .paused)
        }
        if case .playing = song.status.status, !isWaiting {
            return PlumaMusicPlayback(trackId: track.id, phase: .playing)
        }
        return PlumaMusicPlayback(trackId: track.id, phase: .waiting)
    }

    /// What the player's bar says under the title while there is no sound yet.
    var waitingText: String? {
        return isWaiting && state.status != .stopped ? localizedString("Pluma.Music.Preparing") : nil
    }
}

public extension APController {
    /// The section's music always plays as it was recorded: the speed chosen for the files of the chats is not for it.
    var plumaHasOneSpeed: Bool {
        return self is PlumaMusicPlayerController || (self as? PlumaMusicTrackPlayer)?.currentTrack != nil
    }

    /// Rewinds what plays, or says where it begins when there is no sound of it yet; false when it could not be told yet.
    @discardableResult func plumaSeek(to position: Double) -> Bool {
        if (self as? PlumaMusicTrackPlayer)?.isWaiting == true {
            plumaNextPosition = position
            return true
        }
        return set(seek: position)
    }

    /// Goes on with the current item from a place, paused if it was: what played before a moment of another track was tried.
    func plumaResume(at position: Double, isPlaying: Bool) {
        plumaNextPosition = position
        dequeueCurrent()
        if !isPlaying {
            _ = pause()
        }
    }
}

public final class PlumaMusicPlayerController: APController, PlumaMusicTrackPlayer {
    private struct Entry {
        let track: PlumaMusicTrack
        let item: APSongItem

        var messageId: MessageId {
            return item.entry.index.id
        }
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
    /// A track that is only tried from a moment: nobody is told of it, and nothing follows it.
    public let isPreview: Bool

    /// In the order of the list. The base class goes from the last of its items to the first, as a chat goes from a message
    /// to an earlier one, so its `items` are these reversed.
    private var queue: [Entry] = []
    private var files: [Int64: TelegramMediaFile] = [:]
    /// The current item has no document yet.
    public private(set) var isWaiting = false
    /// Its document came while the person had it paused.
    private var isHeld = false
    private var failure: Failure = .stop
    private var failedCount = 0
    private var reloads: (trackId: Int64, count: Int) = (0, 0)
    /// What the shuffle still has to play, in its order: chosen ahead, so that it can be shown and the next document asked for.
    private var shuffled: [MessageId] = []

    private let loadDisposable = MetaDisposable()
    private let fetchDisposable = MetaDisposable()
    private let coverDisposable = MetaDisposable()
    private let nextDisposable = MetaDisposable()
    private let nextFetchDisposable = MetaDisposable()
    private var replacedDisposable: Disposable?
    /// The rest of the list the queue was made of, while it is being read.
    public let extensionDisposable = MetaDisposable()
    private let radioDisposable = MetaDisposable()
    private var radioSeed: Int64?
    /// Music like the queue goes on after its end.
    public var goesOnAlike = false {
        didSet {
            if goesOnAlike != oldValue {
                radioSeed = nil
                radioDisposable.set(nil)
                loadNext()
            }
        }
    }

    /// A track the player had to give up.
    public var trackFailed: ((PlumaMusicTrack, PlumaMusicError) -> Void)?

    private let messagesPromise = ValuePromise<[Message]>([], ignoreRepeated: false)
    /// The queue as messages, for the player's own list; the first plays first.
    public var queueMessages: Signal<[Message], NoError> {
        return messagesPromise.get()
    }

    /// nil without a track to begin with.
    public init?(context: any AccountContextProtocol, source: PlumaMusicPlayerSource, tracks: [PlumaMusicTrack], startingAt trackId: Int64, position: Double? = nil, shuffled: Bool = false, isPreview: Bool = false, baseRate: Double = 1.0, volume: Float = 1.0) {
        var seen = Set<Int64>()
        let tracks = tracks.filter { seen.insert($0.id).inserted }
        guard let index = tracks.firstIndex(where: { $0.id == trackId }) else {
            return nil
        }
        self.source = source
        self.reporter = PlumaMusicPlaybackReporter(send: source.report)
        self.startsShuffled = shuffled
        self.isPreview = isPreview
        super.init(context: context, streamable: true, baseRate: baseRate, volume: volume)
        self.setQueue(tracks.map(makeEntry), current: nil)
        self.current = tracks.count - 1 - index
        self.plumaNextPosition = position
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
        radioDisposable.dispose()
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
            let entries = added.map(makeEntry)
            setQueue(queue + entries, current: currentSong)
            shuffled.append(contentsOf: entries.map(\.messageId).shuffled())
            loadNext()
        }
    }

    /// Takes a track out; the current one stays.
    public func remove(messageId: MessageId) {
        guard let song = currentSong, song.entry.index.id != messageId, queue.contains(where: { $0.messageId == messageId }) else {
            return
        }
        shuffled.removeAll(where: { $0 == messageId })
        setQueue(queue.filter { $0.messageId != messageId }, current: song)
        loadNext()
    }

    /// Moves a track of `upcoming` to another place of it.
    public func moveUpcoming(from: Int, to: Int) {
        var order = upcomingEntries
        guard let song = currentSong, from != to, order.indices.contains(from), order.indices.contains(to) else {
            return
        }
        order.insert(order.remove(at: from), at: to)
        if state.orderState == .random {
            shuffled = order.map(\.messageId)
            notifyGlobalStateChanged(animated: false)
        } else {
            let moved = Set(order.map(\.messageId))
            let rest = queue.filter { !moved.contains($0.messageId) }
            setQueue(state.orderState == .reversed ? order.reversed() + rest : rest + order, current: song)
        }
        loadNext()
    }

    private var upcomingEntries: [Entry] {
        guard let song = currentSong, let index = queue.firstIndex(where: { $0.item === song }) else {
            return []
        }
        switch state.orderState {
        case .normal:
            return Array(queue[(index + 1)...])
        case .reversed:
            return queue[..<index].reversed()
        case .random:
            return shuffled.compactMap { id in queue.first(where: { $0.messageId == id }) }
        }
    }

    /// The tracks in the order they play, and the current one among them. What a shuffle has played already is not there.
    public var playOrder: (tracks: [PlumaMusicTrack], index: Int)? {
        guard let song = currentSong, let index = queue.firstIndex(where: { $0.item === song }) else {
            return nil
        }
        switch state.orderState {
        case .normal:
            return (queue.map(\.track), index)
        case .reversed:
            return (queue.reversed().map(\.track), queue.count - 1 - index)
        case .random:
            return ([queue[index].track] + upcomingEntries.map(\.track), 0)
        }
    }

    public var upcoming: [PlumaMusicQueueItem] {
        return upcomingEntries.map { PlumaMusicQueueItem(messageId: $0.messageId, track: $0.track, title: $0.track.title, performer: $0.track.performer) }
    }

    /// A track is in a queue once: added again, it moves.
    private func insert(_ tracks: [PlumaMusicTrack], atEnd: Bool) {
        guard let song = currentSong, let currentEntry = entry(of: song) else {
            return
        }
        var seen: Set<Int64> = [currentEntry.track.id]
        let tracks = tracks.filter { seen.insert($0.id).inserted }
        guard !tracks.isEmpty else {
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
        let addedMessages = added.map(\.messageId)
        shuffled.removeAll(where: addedMessages.contains)
        shuffled.insert(contentsOf: addedMessages, at: atEnd ? shuffled.count : 0)
        loadNext()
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
        let file = files[track.id] ?? plumaMusicPlaceholderFile(track)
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

    override func play(with item: APSongItem) {
        loadDisposable.set(nil)
        isHeld = false
        if !isPreview {
            reporter.begin(self)
        }
        fetchCover(item)
        let failure = self.failure
        self.failure = .stop
        guard let entry = entry(of: item) else {
            return
        }
        if reloads.trackId != entry.track.id {
            reloads = (entry.track.id, 0)
        }
        // What is on this Mac plays from here, whatever was read of the server before.
        if let file = source.localFile(entry.track.id) {
            files[entry.track.id] = file
            filesChanged(trackId: entry.track.id)
        } else if files[entry.track.id]?.resource is LocalFileReferenceMediaResource {
            files[entry.track.id] = nil
            filesChanged(trackId: entry.track.id)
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
        files[track.id] = plumaMusicPlayableFile(file.file, track)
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
        radioDisposable.set(nil)
    }

    public override func audioPlayerDidFinishPlaying() {
        failure = .skip
        super.audioPlayerDidFinishPlaying()
    }

    /// The shuffled order is this class's own, and what has been played says nothing of its end.
    override var plumaIsQueueOver: Bool? {
        return state.orderState == .random && state.repeatState == .none ? nextIndex == nil : nil
    }

    @discardableResult public override func next() -> Bool {
        failure = .skip
        guard state.orderState == .random, nextEnabled else {
            return super.next()
        }
        if shuffled.isEmpty {
            played.removeAll()
            shuffle()
        }
        guard let index = nextIndex else {
            return false
        }
        if current >= 0 {
            played.append(current)
        }
        shuffled.removeAll(where: { $0 == pullItems[index].entry.index.id })
        current = index
        dequeueCurrent()
        return true
    }

    @discardableResult public override func prev() -> Bool {
        failure = .skip
        let left = currentSong?.entry.index.id
        let result = super.prev()
        if result, state.orderState == .random {
            shuffled.removeAll(where: { $0 == currentSong?.entry.index.id })
            if let left {
                shuffled.insert(left, at: 0)
            }
        }
        return result
    }

    /// A track of the list the person points at.
    public override func playOrPause(_ id: MessageId) -> Bool {
        let result = super.playOrPause(id)
        shuffled.removeAll(where: { $0 == id })
        return result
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
        shuffle()
        loadNext()
        notifyGlobalStateChanged(animated: false)
    }

    private func shuffle() {
        let song = currentSong
        shuffled = state.orderState == .random ? queue.filter { $0.item !== song }.map(\.messageId).shuffled() : []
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
            if shuffled.isEmpty, wraps {
                shuffle()
            }
            return shuffled.first.flatMap { id in pullItems.firstIndex(where: { $0.entry.index.id == id }) }
        }
    }

    /// Asks for the next track's document while the current one plays, and reads it once the current one is whole.
    private func loadNext() {
        if !isWaiting, song != nil, state.repeatState == .none, nextIndex == nil {
            goOnAlike()
        }
        guard !isWaiting, song != nil, let index = nextIndex, let next = entry(of: pullItems[index] as? APSongItem) else {
            nextDisposable.set(nil)
            nextFetchDisposable.set(nil)
            return
        }
        if source.localFile(next.track.id) != nil {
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

    /// The last track of the queue plays: music like it comes after, once for a track.
    private func goOnAlike() {
        guard goesOnAlike, !isPreview, let track = currentTrack, radioSeed != track.id else {
            return
        }
        radioSeed = track.id
        // Without an answer the queue ends, as it does without this.
        radioDisposable.set((source.radio(track.id) |> deliverOnMainQueue).start(next: { [weak self] tracks in
            guard let self else {
                return
            }
            let known = Set(self.queue.map(\.track.id))
            self.insert(tracks.filter { !$0.isUnavailable && !known.contains($0.id) }, atEnd: true)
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
        plumaNextPosition = position
        dequeueCurrent()
        if isPaused {
            _ = pause()
        }
    }

    /// The sound of the current track came: what failed before it is forgotten.
    public func soundStarted() {
        failedCount = 0
    }
}

/// Tells the server what plays of one queue (PlumaMusicPlaybackReports): it listens to the player as its bar does, and
/// outlives it for the last word.
final class PlumaMusicPlaybackReporter: NSObject, APDelegate {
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
    func begin(_ controller: PlumaMusicTrackPlayer) {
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
        guard let controller = controller as? PlumaMusicTrackPlayer, controller.currentSong === song, let track = controller.currentTrack, controller.state.status != .stopped else {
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

/// The document with the cover at the size the panel of the media keys and the lock screen show.
func plumaMusicPlayableFile(_ file: TelegramMediaFile, _ track: PlumaMusicTrack) -> TelegramMediaFile {
    return track.playableFile(file).withUpdatedPreviewRepresentations(plumaMusicPreview(track))
}

func plumaMusicPlaceholderFile(_ track: PlumaMusicTrack) -> TelegramMediaFile {
    return track.placeholderFile.withUpdatedPreviewRepresentations(plumaMusicPreview(track))
}

/// A cover with its smallest photo that is at least `pixels` wide: a list of a hundred rows needs no photo for a page.
public func plumaMusicCover(_ image: TelegramMediaImage, pixels: Int32) -> TelegramMediaImage? {
    let representations = image.representations.sorted { $0.dimensions.width < $1.dimensions.width }
    guard let representation = representations.first(where: { $0.dimensions.width >= pixels }) ?? representations.last else {
        return nil
    }
    return TelegramMediaImage(imageId: image.imageId, representations: [representation], immediateThumbnailData: image.immediateThumbnailData, reference: image.reference, partialReference: image.partialReference, flags: image.flags)
}

private func plumaMusicPreview(_ track: PlumaMusicTrack) -> [TelegramMediaImageRepresentation] {
    return track.cover.flatMap { plumaMusicCover($0, pixels: 300) }?.representations ?? []
}

import AudioPlayerCore
import Cocoa
import InAppSettings
import LoomCore
import LoomNative
import Postbox
import QuartzCore
import Strings
import SwiftSignalKit
import TelegramContext
import TelegramCore

/// What the full player and the section's bar show of the app's player, and what their controls do. A queue of the section
/// and the music of a chat are the same to them; in a chat a track of the section may stand beside a music file of
/// someone's.
final class PlumaMusicPlayerLibrary {
    private let music: PlumaMusicContext
    private let store: PlumaMusicItemStore

    /// What the server says of the current track once somebody has played it: lists may have an older record.
    private var refreshed: PlumaMusicTrack?
    private var refreshedId: Int64?
    private let refreshDisposable = MetaDisposable()
    private let refreshPromise = ValuePromise<Int>(0, ignoreRepeated: false)

    private var lyrics: PlumaMusicLyrics?
    private var lyricsTimer: SwiftSignalKit.Timer?
    private let lyricsLinePromise = ValuePromise<Int>(-1, ignoreRepeated: true)

    private let clipDisposable = MetaDisposable()
    private let preparingClipPromise = ValuePromise<Bool>(false, ignoreRepeated: true)
    /// The clip whose picture is waited for or shown.
    private weak var watchedClip: PlumaMusicClip?
    private var isClipReady = false
    private let pictureDisposable = MetaDisposable()
    private var isPreparingClip = false {
        didSet {
            preparingClipPromise.set(isPreparingClip)
        }
    }

    init(music: PlumaMusicContext, store: PlumaMusicItemStore) {
        self.music = music
        self.store = store
    }

    deinit {
        refreshDisposable.dispose()
        clipDisposable.dispose()
        pictureDisposable.dispose()
        lyricsTimer?.invalidate()
    }

    private var controller: PlumaMusicTrackPlayer? {
        return music.player.controller
    }

    var track: PlumaMusicTrack? {
        guard let track = controller?.currentTrack else {
            return nil
        }
        return refreshed?.id == track.id ? refreshed : track
    }

    // MARK: Sources

    func implement(_ libraries: LoomLibraries) {
        let music = self.music
        func source(_ name: String, _ signal: @escaping ([Value]) -> Signal<Value, NoError>) {
            libraries.implementSource("plumaMusic." + name) { args, _, update in
                let disposable = (signal(args) |> distinctUntilChanged |> deliverOnMainQueue).start(next: update)
                return { disposable.dispose() }
            }
        }
        source("player") { [weak self] _ in
            return combineLatest(queue: .mainQueue(), music.player.changes, music.library.ids, self?.refreshPromise.get() ?? .single(0), self?.preparingClipPromise.get() ?? .single(false))
            |> map { [weak self] _, saved, _, _ in self?.record(saved: saved) ?? .null }
        }
        source("clock") { [weak self] _ in
            return music.player.changes |> deliverOnMainQueue |> map { [weak self] in self?.clock() ?? .null }
        }
        source("queue") { [weak self] _ in
            return music.player.changes |> deliverOnMainQueue |> map { [weak self] in self?.queue() ?? .null }
        }
        source("lyrics") { [weak self] args in
            guard let self, let id = args.first.flatMap({ Int64($0.text) }) else {
                return .single(.record(["state": .string("empty"), "synced": .bool(false), "lines": .list([])]))
            }
            return self.lyrics(trackId: id)
        }
        source("lyricsLine") { [weak self] _ in
            return (self?.lyricsLinePromise.get() ?? .single(-1)) |> map { .int($0) }
        }
        func action(_ name: String, _ perform: @escaping (PlumaMusicPlayerLibrary, [Value]) -> Void) {
            libraries.implementAction("plumaMusic." + name) { [weak self] args, _ in
                if let self {
                    perform(self, args)
                }
            }
        }
        action("control") { $0.control($1.first?.text ?? "") }
        action("seek") { library, args in
            if let value = args.first?.asDouble {
                library.controller?.set(trackProgress: Float(value))
            }
        }
        action("setVolume") { library, args in
            if let value = args.first?.asDouble {
                FastSettings.setVolumeRate(Float(min(1, max(0, value))))
                library.controller?.volume = FastSettings.volumeRate
            }
        }
        action("jump") { library, args in library.jump(by: args.first?.asDouble ?? 0) }
        action("sing") { library, args in library.sing(from: args.first?.asInt ?? -1) }
        action("toggleClip") { library, _ in library.toggleClip() }
        action("openClip") { library, _ in library.openClip() }
        action("queued") { library, args in
            if args.count > 1, let id = library.queued[args[1].text] {
                library.queued(args[0].text, id)
            }
        }
        action("moveQueued") { library, args in
            if let from = args.first?.asInt, args.count > 1, let to = args[1].asInt {
                library.music.player.queue?.moveUpcoming(from: from, to: to)
            }
        }
    }

    private func record(saved: PlumaMusicLibrary.Ids) -> Value {
        guard let controller, controller.state.status != .stopped, let song = controller.currentSong else {
            if let place = music.player.resting, let track = place.track {
                return record(track, place: place, saved: saved)
            }
            return .record([
                "on": .bool(false), "key": .string(""), "id": .string(""), "title": .string(""), "subtitle": .string(""), "cover": .string(""), "small": .string(""),
                "saved": .bool(false), "phase": .string(""), "shuffle": .bool(false), "repeat": .string("none"), "alike": .bool(false), "steps": .bool(false),
                "clip": .bool(false), "preparingClip": .bool(false), "picture": .string(""), "aspect": .double(1), "titleWidth": .double(0), "subtitleWidth": .double(0),
                "volume": .double(0), "editable": .bool(false), "resting": .bool(false)
            ])
        }
        refresh()
        let clip = controller.plumaCurrentClip
        follow(clip)
        let track = self.track
        if let track {
            _ = store.record(track, saved: saved)
        }
        let phase: String
        switch controller.state.status {
        case .paused: phase = "paused"
        default:
            if case .playing = song.status.status, !controller.isWaiting {
                phase = "playing"
            } else {
                phase = "waiting"
            }
        }
        let repeats: String
        switch controller.state.repeatState {
        case .none: repeats = "none"
        case .circle: repeats = "all"
        case .one: repeats = "one"
        }
        let isOwn = music.player.queue != nil
        // A music file without a title of its own shows its performer's name, once.
        let hasTitle = !song.songName.isEmpty
        let title: String = track?.title ?? (hasTitle ? song.songName : song.performerName)
        let subtitle: String = track?.performer ?? (hasTitle ? song.performerName : "")
        let isSaved = track.map { saved.contains(.track($0.id)) } ?? false
        let values: [String: Value] = [
            "on": .bool(true),
            "key": .string(track.map { "track:\($0.id)" } ?? ""),
            "id": .string(track.map { String($0.id) } ?? ""),
            "title": .string(title),
            "subtitle": .string(subtitle),
            "cover": .string(music.coverName(track?.cover, size: .player)),
            "small": .string(music.coverName(track?.cover, size: .row)),
            "saved": .bool(isSaved),
            "phase": .string(phase),
            "shuffle": .bool(controller.state.orderState == .random),
            "repeat": .string(repeats),
            "alike": .bool(music.player.goesOnAlike),
            "steps": .bool(controller.nextEnabled),
            "clip": .bool((track?.hasClip ?? false) || clip != nil),
            "preparingClip": .bool(isPreparingClip || (clip != nil && !isClipReady)),
            "picture": .string(clip.map { "\(PlumaMusicClipView.prefix)\(ObjectIdentifier($0).hashValue)" } ?? ""),
            "aspect": .double(clip?.aspect ?? 1),
            "titleWidth": .double(PlumaMusicPlayerLibrary.width(title, size: 20, weight: .bold)),
            "subtitleWidth": .double(PlumaMusicPlayerLibrary.width(subtitle, size: 16, weight: .regular)),
            "volume": .double(Double(FastSettings.volumeRate)),
            "editable": .bool(isOwn),
            "resting": .bool(false)
        ]
        return .record(LoomRecord(values))
    }

    /// Where the account stopped listening, as a player that is paused.
    private func record(_ track: PlumaMusicTrack, place: PlumaMusicPlace, saved: PlumaMusicLibrary.Ids) -> Value {
        _ = store.record(track, saved: saved)
        let values: [String: Value] = [
            "on": .bool(true),
            "key": .string("track:\(track.id)"),
            "id": .string(String(track.id)),
            "title": .string(track.title),
            "subtitle": .string(track.performer),
            "cover": .string(music.coverName(track.cover, size: .player)),
            "small": .string(music.coverName(track.cover, size: .row)),
            "saved": .bool(saved.contains(.track(track.id))),
            "phase": .string("paused"),
            "shuffle": .bool(false),
            "repeat": .string("none"),
            "alike": .bool(music.player.goesOnAlike),
            "steps": .bool(place.index + 1 < place.queue.count),
            "clip": .bool(false),
            "preparingClip": .bool(false),
            "picture": .string(""),
            "aspect": .double(1),
            "titleWidth": .double(PlumaMusicPlayerLibrary.width(track.title, size: 20, weight: .bold)),
            "subtitleWidth": .double(PlumaMusicPlayerLibrary.width(track.performer, size: 16, weight: .regular)),
            "volume": .double(Double(FastSettings.volumeRate)),
            "editable": .bool(false),
            "resting": .bool(true)
        ]
        return .record(LoomRecord(values))
    }

    /// How wide a line is: one that has no room moves.
    private static func width(_ text: String, size: CGFloat, weight: NSFont.Weight) -> Double {
        return Double(ceil((text as NSString).size(withAttributes: [.font: NSFont.systemFont(ofSize: size, weight: weight)]).width)) + 2
    }

    /// Where the sound is. The bar runs by itself between two of these.
    private func clock() -> Value {
        guard let controller, controller.state.status != .stopped, let song = controller.currentSong else {
            if let place = music.player.resting, let track = place.track, track.duration > 0 {
                let position = min(place.position, track.duration)
                return .record([
                    "value": .double(Double(position) / Double(track.duration)), "run": .null, "time": .string(plumaMusicDurationText(position)),
                    "left": .string("-" + plumaMusicDurationText(track.duration - position))
                ])
            }
            return .record(["value": .double(0), "run": .null, "time": .string("0:00"), "left": .string("")])
        }
        let status = song.status
        let length = status.duration.isFinite && status.duration > 0 ? status.duration : Double(controller.currentTrack?.duration ?? 0)
        let position = min(length > 0 ? length : .greatestFiniteMagnitude, max(0, controller.currentTime))
        var run: Value = .null
        if case .playing = status.status, controller.state.status == .playing, length > 0, status.generationTimestamp > 0 {
            run = .record([
                "duration": .double(length), "begin": .double(status.generationTimestamp), "offset": .double(status.timestamp),
                "speed": .double(status.baseRate), "seek": .int(status.seekId)
            ])
        }
        return .record([
            "value": .double(length > 0 ? position / length : 0),
            "run": run,
            "time": .string(plumaMusicDurationText(Int32(position))),
            "left": .string(length > 0 ? "-" + plumaMusicDurationText(Int32(max(0, length.rounded(.down) - position.rounded(.down)))) : "")
        ])
    }

    /// Whether a track has a clip or words is known once somebody has played it.
    private func refresh() {
        let id = controller?.currentTrack?.id
        guard id != refreshedId else {
            return
        }
        refreshedId = id
        refreshed = nil
        clipDisposable.set(nil)
        isPreparingClip = false
        guard let id else {
            refreshDisposable.set(nil)
            return
        }
        refreshDisposable.set((music.requests.tracks(ids: [id]) |> deliverOnMainQueue).start(next: { [weak self] tracks in
            guard let self, self.refreshedId == id, let track = tracks.first, track.id == id else {
                return
            }
            self.refreshed = track
            self.refreshPromise.set(1)
        }))
    }

    // MARK: The queue

    private var queued: [String: MessageId] = [:]

    private func queue() -> Value {
        guard let controller, !(controller.state.status == .stopped) else {
            queued = [:]
            return .record(["items": .list([]), "random": .bool(false)])
        }
        var ids: [String: MessageId] = [:]
        let items = controller.upcoming.prefix(200).map { item -> Value in
            let key = "\(item.messageId.peerId.toInt64())_\(item.messageId.namespace)_\(item.messageId.id)"
            ids[key] = item.messageId
            return .record(["key": .string(key), "title": .string(item.title), "subtitle": .string(item.performer), "cover": .string(music.coverName(item.track?.cover, size: .row))])
        }
        queued = ids
        // The app picks the next message of a shuffled chat when it comes to it: there is no order to show.
        return .record(["items": .list(Array(items)), "random": .bool(controller is APChatMusicController && controller.state.orderState == .random)])
    }

    private func queued(_ action: String, _ id: MessageId) {
        switch action {
        case "play":
            _ = controller?.playOrPause(id)
        case "remove":
            music.player.queue?.remove(messageId: id)
        default:
            break
        }
    }

    // MARK: The controls

    private func control(_ name: String) {
        if music.player.resting != nil {
            switch name {
            case "play": music.player.resume()
            case "next": music.player.resume(offset: 1)
            case "previous": music.player.resume(offset: -1)
            case "close": music.player.close()
            default: break
            }
            return
        }
        guard let controller else {
            return
        }
        switch name {
        case "play":
            _ = controller.playOrPause()
        case "next":
            if controller.nextEnabled {
                controller.next()
            }
        case "previous":
            // A track that has gone on for a while begins again first, as people expect of a player.
            if controller.currentTime > 3 || !controller.prevEnabled {
                controller.set(seek: 0)
            } else {
                controller.prev()
            }
        case "shuffle":
            controller.toggleShuffle()
        case "repeat":
            controller.nextRepeatState()
        case "alike":
            music.player.goesOnAlike = !music.player.goesOnAlike
        case "mute":
            FastSettings.setVolumeRate(FastSettings.volumeRate > 0 ? 0 : 1)
            controller.volume = FastSettings.volumeRate
        case "close":
            music.player.close()
        default:
            break
        }
    }

    private func jump(by seconds: Double) {
        guard let controller, controller.state.status != .stopped, let song = controller.currentSong else {
            return
        }
        controller.set(seek: PlumaMusicPosition.jump(from: position(controller, song), by: seconds, duration: song.status.duration))
    }

    /// The second the sound is at now; the player tells it a few times a second.
    private func position(_ controller: APController, _ song: APSongItem) -> Double {
        if case .playing = song.status.status, controller.state.status == .playing, song.status.generationTimestamp > 0 {
            return song.status.timestamp + (CACurrentMediaTime() - song.status.generationTimestamp) * song.status.baseRate
        }
        return controller.currentTime
    }

    // MARK: The words

    /// Goes to a line of the words; a clip has times of its own.
    private func sing(from line: Int) {
        guard let lyrics, lyrics.isSynced, lyrics.lines.indices.contains(line), let time = lyrics.lines[line].time, let controller, controller.plumaCurrentClip == nil else {
            return
        }
        lyricsLinePromise.set(line)
        controller.set(seek: time)
    }

    private func lyrics(trackId: Int64) -> Signal<Value, NoError> {
        func record(_ state: String, _ lyrics: PlumaMusicLyrics?) -> Value {
            return .record(["state": .string(state), "synced": .bool(lyrics?.isSynced ?? false), "lines": .list((lyrics?.lines ?? []).map { .string($0.text) })])
        }
        lyrics = nil
        lyricsLinePromise.set(-1)
        // The words that came with a downloaded track are there without the network.
        if let kept = music.offline.lyrics(trackId: trackId) {
            return Signal { [weak self] subscriber in
                self?.lyrics = kept
                self?.updateLyricsLine()
                subscriber.putNext(record(kept.lines.isEmpty ? "empty" : "ready", kept))
                return ActionDisposable { [weak self] in
                    Queue.mainQueue().async {
                        self?.lyricsTimer?.invalidate()
                        self?.lyricsTimer = nil
                    }
                }
            } |> runOn(.mainQueue())
        }
        return .single(record("loading", nil)) |> then(music.requests.lyrics(trackId: trackId)
        |> deliverOnMainQueue
        |> map { [weak self] lyrics -> Value in
            self?.lyrics = lyrics
            self?.updateLyricsLine()
            return record(lyrics.lines.isEmpty ? "empty" : "ready", lyrics)
        }
        |> `catch` { error -> Signal<Value, NoError> in
            return .single(record(error == .notFound ? "empty" : "failed", nil))
        })
        |> afterDisposed { [weak self] in
            Queue.mainQueue().async {
                self?.lyricsTimer?.invalidate()
                self?.lyricsTimer = nil
            }
        }
    }

    /// The line that is sung; it is looked at a few times a second while the words are shown, as the line lasts seconds.
    private func updateLyricsLine() {
        lyricsTimer?.invalidate()
        lyricsTimer = nil
        guard let lyrics, lyrics.isSynced else {
            return
        }
        let update: () -> Void = { [weak self] in
            guard let self, let lyrics = self.lyrics, let controller = self.controller, let song = controller.currentSong else {
                return
            }
            // A clip has times of its own.
            self.lyricsLinePromise.set(controller.plumaCurrentClip != nil ? -1 : lyrics.line(at: self.position(controller, song)) ?? -1)
        }
        update()
        let timer = SwiftSignalKit.Timer(timeout: 0.1, repeat: true, completion: update, queue: .mainQueue())
        lyricsTimer = timer
        timer.start()
    }

    // MARK: The clip

    /// Asks for the clip of the track in the place of its cover, or for the song again. The server needs some ten seconds
    /// for a clip nobody has watched lately: the song goes on meanwhile, and a second click gives it up.
    private func toggleClip() {
        guard let controller, let track else {
            return
        }
        if isPreparingClip || controller.plumaCurrentClip != nil {
            isPreparingClip = false
            clipDisposable.set(nil)
            controller.plumaStopWatching()
            return
        }
        isPreparingClip = true
        clipDisposable.set((music.requests.preparedTrackClip(id: track.id) |> deliverOnMainQueue).start(next: { [weak self] file in
            guard let self, let controller = self.controller, controller.currentTrack?.id == track.id else {
                return
            }
            self.isPreparingClip = false
            controller.plumaWatch(file)
        }, error: { [weak self] error in
            self?.isPreparingClip = false
            self?.music.notice(PlumaMusicTexts.text(error == .notFound ? "NoClip" : "ClipUnavailable"))
        }))
    }

    /// A clip whose picture does not come gives its place back to the song.
    private func follow(_ clip: PlumaMusicClip?) {
        guard watchedClip !== clip else {
            return
        }
        watchedClip = clip
        isClipReady = false
        guard let clip else {
            pictureDisposable.set(nil)
            return
        }
        let ready = clip.isReady |> filter { $0 } |> take(1) |> timeout(20, queue: .mainQueue(), alternate: .single(false))
        pictureDisposable.set((ready |> deliverOnMainQueue).start(next: { [weak self, weak clip] isReady in
            guard let self, let clip, self.controller?.plumaCurrentClip === clip else {
                return
            }
            if isReady {
                self.isClipReady = true
                self.refreshPromise.set(1)
            } else {
                self.controller?.plumaStopWatching()
                self.music.notice(PlumaMusicTexts.text("ClipUnavailable"))
            }
        }))
    }

    /// The clip over the whole screen, in the app's viewer; the player waits meanwhile.
    private func openClip() {
        guard let track, let clip = controller?.plumaCurrentClip, let context = music.account else {
            return
        }
        _ = controller?.pause()
        AppActions.perform(.plumaMusicShowClip, context, (clip.file, track))
    }
}

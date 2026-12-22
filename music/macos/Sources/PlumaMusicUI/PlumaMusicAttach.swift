import AudioPlayerCore
import Cocoa
import InputDataUI
import LoomCore
import LoomTelegram
import LoomUI
import Strings
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore

/// The music picker of the paperclip: a small window of its own, not the section's screens. It has what plays now, what
/// was listened to lately, the library's playlists and albums, and the search. A click sends at once; a click with
/// Command, a hold or the menu chooses several, which go in the order they were chosen.
final class PlumaMusicAttach {
    typealias Send = (_ media: [PlumaMusicMedia], _ comment: String) -> Void

    private let screen: PlumaMusicScreen
    private let music: PlumaMusicContext
    private weak var context: (any AccountContextProtocol)?
    private let send: Send
    /// Chats in slow mode take one message at a time.
    private let isSingle: Bool

    private lazy var history = PlumaMusicList(fetch: { [requests = music.requests] offset in
        requests.history(offset: offset, limit: 50)
    })
    private lazy var savedTracks = library(.tracks)
    private lazy var savedPlaylists = library(.playlists)
    private lazy var savedAlbums = library(.albums)
    private var search: PlumaMusicList?

    /// The moments chosen, by the keys of the tracks; the one whose line is open is heard while it moves.
    private var moments: [String: PlumaMusicMoment] = [:]
    private let momentPromise = ValuePromise<String>("", ignoreRepeated: false)

    static func show(context: any AccountContextProtocol, isSingle: Bool, send: @escaping Send) {
        guard let environment = (context as? LoomUIContextProviding)?.loomUI else {
            return
        }
        let attach = PlumaMusicAttach(context: context, isSingle: isSingle, send: send)
        guard let modal = LoomScreens.make(.bundled(id: "pluma.music.attach", bundle: .module), environment: environment, account: context, title: PlumaMusicTexts.text("Title"), state: ["single": .bool(isSingle)], libraries: attach.libraries(), images: attach.screen.images, onClose: { attach.close() }) as? ModalViewController else {
            return
        }
        showModal(with: modal, for: context.window)
    }

    private init(context: any AccountContextProtocol, isSingle: Bool, send: @escaping Send) {
        self.context = context
        self.isSingle = isSingle
        self.send = send
        screen = PlumaMusicScreen(context: context)
        music = screen.music
    }

    private func library(_ filter: PlumaMusicFilter) -> PlumaMusicList {
        let requests = music.requests
        return PlumaMusicList(fetch: { offset in
            plumaMusicLibrary(requests: requests, filter: filter, offset: offset, limit: 50)
        })
    }

    private func close() {
        moments = [:]
        endTrying()
    }

    private func libraries() -> LoomLibraries {
        let libraries = screen.libraries().merged(with: LoomLibraries([LoomTelegramLibraries.plumaMusicAttach, LoomTelegramLibraries.plumaMoment]))
        libraries.implementSource("plumaMusicAttach.items") { [weak self] args, _, update in
            let disposable = ((self?.items(tab: args.first?.asInt ?? 0, query: args.count > 1 ? args[1].text : "") ?? .complete()) |> deliverOnMainQueue).start(next: update)
            return { disposable.dispose() }
        }
        libraries.implementSource("plumaMusicAttach.playing") { [weak self] _, _, update in
            guard let self else {
                return {}
            }
            // What plays when the window opens stays its first row: trying a moment of another track does not change it.
            if let listened = self.music.player.listened {
                update(self.screen.store.record(listened.track, saved: PlumaMusicLibrary.Ids()))
            } else {
                update(.null)
            }
            return {}
        }
        libraries.implementSource("plumaMoment.state") { [weak self] _, _, update in
            let disposable = ((self?.momentState() ?? .complete()) |> deliverOnMainQueue).start(next: update)
            return { disposable.dispose() }
        }
        libraries.implementAction("plumaMoment.toggle") { [weak self] _, _ in self?.openMoment?.toggle() }
        libraries.implementAction("plumaMoment.move") { [weak self] args, _ in
            if let value = args.first?.asDouble {
                self?.openMoment?.move(to: value)
            }
        }
        libraries.implement("plumaMusicAttach.adds") { _ in
            .bool(NSApp.currentEvent?.modifierFlags.contains(.command) == true)
        }
        libraries.implementAction("plumaMusicAttach.openMoment") { [weak self] args, _ in self?.openMoment(args.first?.text ?? "") }
        libraries.implementAction("plumaMusicAttach.dropMoment") { [weak self] args, _ in self?.dropMoment(args.first?.text ?? "") }
        libraries.implementAction("plumaMusicAttach.loadMore") { [weak self] args, _ in
            self?.list(tab: args.first?.asInt ?? 0, query: args.count > 1 ? args[1].text : "").loadMore()
        }
        libraries.implementAction("plumaMusicAttach.retry") { [weak self] args, _ in
            self?.list(tab: args.first?.asInt ?? 0, query: args.count > 1 ? args[1].text : "").reload()
        }
        libraries.implementAction("plumaMusicAttach.send") { [weak self] args, _ in
            self?.send(keys: (args.first?.asList ?? []).map(\.text), comment: args.count > 1 ? args[1].text : "")
        }
        return libraries
    }

    // MARK: What there is

    private func list(tab: Int, query: String) -> PlumaMusicList {
        if !query.isEmpty, let search {
            return search
        }
        switch tab {
        case 1: return savedPlaylists
        case 2: return savedAlbums
        default: return history
        }
    }

    private func items(tab: Int, query: String) -> Signal<Value, NoError> {
        if !query.isEmpty {
            let requests = music.requests
            let filter: PlumaMusicFilter = tab == 1 ? .playlists : (tab == 2 ? .albums : .tracks)
            let list = PlumaMusicList(fetch: { offset in
                requests.search(query: query, filter: filter, offset: offset, limit: 30)
            })
            search = list
            return list.value |> deliverOnMainQueue |> map { [weak self] in self?.record($0, isSearch: true) ?? .null }
        }
        search = nil
        if tab == 0 {
            // Somebody who has listened to nothing yet is shown the saved tracks.
            return combineLatest(queue: .mainQueue(), history.value, savedTracks.value) |> map { [weak self] history, saved in
                guard let self else {
                    return .null
                }
                if let items = history.value, items.tracks.isEmpty {
                    return self.record(saved, isSearch: false, title: "InLibrary")
                }
                return self.record(history, isSearch: false, title: "Home.Recent")
            }
        }
        return list(tab: tab, query: "").value |> deliverOnMainQueue |> map { [weak self] in self?.record($0, isSearch: false, title: "InLibrary") ?? .null }
    }

    private func record(_ state: PlumaMusicLoad<PlumaMusicList.Items>, isSearch: Bool, title: String = "") -> Value {
        let name: String
        var tracks: Value = .list([])
        var cards: [Value] = []
        var hasMore = false
        switch state {
        case .loading:
            name = "loading"
        case .failed:
            name = "failed"
        case let .ready(items):
            name = "ready"
            tracks = screen.store.records(items.tracks, saved: PlumaMusicLibrary.Ids())
            cards = items.albums.map { screen.store.record($0) } + items.playlists.map { screen.store.record($0) }
            hasMore = items.hasMore
        }
        return .record(["state": .string(name), "title": .string(title.isEmpty ? "" : PlumaMusicTexts.text(title)), "tracks": tracks, "cards": .list(cards), "hasMore": .bool(hasMore)])
    }

    // MARK: The moment

    private var momentKey = ""

    private var openMoment: PlumaMusicMoment? {
        return moments[momentKey]
    }

    private func openMoment(_ key: String) {
        if key != momentKey, let previous = openMoment, previous.state.seconds == nil {
            moments[momentKey] = nil
        }
        momentKey = key
        if let context, !key.isEmpty, moments[key] == nil, let track = screen.store.track(key) {
            moments[key] = PlumaMusicMoment(context: context, track: track)
        }
        momentPromise.set(key)
    }

    /// What played before a moment was tried is back, also after the line it was tried with is gone.
    private func endTrying() {
        if let context {
            PlumaMusic.endTrying(context: context)
        }
    }

    private func dropMoment(_ key: String) {
        moments[key] = nil
        endTrying()
        if momentKey == key {
            momentKey = ""
        }
        momentPromise.set(momentKey)
    }

    /// The open line, and the times chosen so far for the rows whose lines are closed.
    private func momentState() -> Signal<Value, NoError> {
        return momentPromise.get() |> deliverOnMainQueue |> mapToSignal { [weak self] key -> Signal<Value, NoError> in
            guard let self else {
                return .complete()
            }
            let state: Signal<PlumaMusicMoment.State?, NoError> = self.moments[key].map { $0.value |> map(Optional.init) } ?? .single(nil)
            return state |> deliverOnMainQueue |> map { [weak self] state -> Value in
                var times: [String: Value] = [:]
                for (key, moment) in self?.moments ?? [:] {
                    if let seconds = moment.state.seconds {
                        times[key] = .string(plumaMusicDurationText(Int32(seconds)))
                    }
                }
                let moment = self?.moments[key]
                return .record([
                    "key": .string(state == nil ? "" : key),
                    "shown": .bool(state != nil),
                    "on": .bool(state?.seconds != nil),
                    "value": .double(moment?.share ?? 0),
                    "time": .string(state.map { plumaMusicDurationText(Int32($0.shown)) } ?? ""),
                    "length": .string(moment.map { $0.track.duration > 0 ? plumaMusicDurationText(Int32($0.track.duration)) : "" } ?? ""),
                    "times": .record(LoomRecord(times))
                ])
            }
        }
    }

    // MARK: Sending

    private func send(keys: [String], comment: String) {
        var media: [PlumaMusicMedia] = []
        for key in keys {
            if let track = screen.store.track(key) {
                media.append(moments[key]?.media ?? TelegramMediaPlumaTrack(track: track, startTimestamp: nil))
            } else if case let .album(album)? = screen.store.page(key) {
                media.append(TelegramMediaPlumaAlbum(album: album))
            } else if case let .playlist(playlist)? = screen.store.page(key) {
                media.append(TelegramMediaPlumaPlaylist(playlist: playlist))
            }
        }
        if !media.isEmpty {
            send(media, comment.trimmingCharacters(in: .whitespacesAndNewlines))
        }
    }
}

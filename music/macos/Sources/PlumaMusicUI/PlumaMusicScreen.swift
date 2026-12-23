import AudioPlayerCore
import FilePanels
import Foundation
import InputDataUI
import LoomCore
import LoomNative
import LoomTelegram
import LoomUI
import Postbox
import ShortPeerRow
import Strings
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore
import TelegramMediaUtils

enum PlumaMusicImages {
    static let coverPrefix = "plumacover:"

    /// The covers of the lists, and the account's avatar.
    static func source(music: PlumaMusicContext, context: any AccountContextProtocol) -> LoomPeerAvatars {
        let pipeline = LoomImagePipeline()
        let postbox = context.account.postbox
        LoomMessageImages.register(pipeline, prefix: coverPrefix) { [weak music] name, scale in
            guard let image = music?.cover(name: name) else {
                return .single(nil)
            }
            return .single(LoomMessageImages.photo(postbox: postbox, reference: .standalone(media: image), scale: scale))
        }
        return LoomPeerAvatars(account: context.account, fallback: pipeline)
    }
}

/// One screen of the section: what its document asks and does (PlumaMusicLibraries.swift).
final class PlumaMusicScreen {
    let music: PlumaMusicContext
    let images: LoomPeerAvatars
    let store: PlumaMusicItemStore
    private weak var context: (any AccountContextProtocol)?

    /// The page of the screen, when it is one of the column on the right.
    let page: PlumaMusicPage?
    private let content: PlumaMusicPageContent?
    /// The other albums of an album's artist, asked for once the album is there.
    private var related: PlumaMusicValue<PlumaMusicArtistFull>?
    private var relatedDisposable: Disposable?
    private let relatedPromise = ValuePromise<Int>(0, ignoreRepeated: false)
    private lazy var playerLibrary = PlumaMusicPlayerLibrary(music: music, store: store)
    /// Goes back in the section's window; in a window of one column the app's own bar does.
    var back: (() -> Void)?
    /// The column of the sections: what was chosen in it, and what is typed into its field.
    var sectionChosen: ((String, PlumaMusicPage?) -> Void)?
    var queryTyped: ((String, Bool) -> Void)?
    var querySubmitted: ((String) -> Void)?
    /// A query was chosen beside the column that has the field.
    var queryChosen: ((String) -> Void)?
    /// The tracks being added to a playlist.
    private let tracksToAdd: [PlumaMusicTrack]
    /// The playlist whose form this is; nil makes a new one.
    private let editedPlaylist: PlumaMusicPlaylist?
    var playlistSaved: ((PlumaMusicPlaylist) -> Void)?
    var pageTitleChanged: ((String) -> Void)?

    private var search: (query: String, tab: Int, list: PlumaMusicList)?
    private lazy var recentlyAdded = PlumaMusicList(changed: music.library.changed, fetch: { [requests = music.requests] offset in
        plumaMusicLibrary(requests: requests, filter: .all, offset: offset, limit: 20)
    })
    private lazy var ownPlaylists = PlumaMusicList(changed: music.library.changed, fetch: { [requests = music.requests] offset in
        plumaMusicLibrary(requests: requests, filter: .playlists, offset: offset, limit: PlumaMusicList.pageSize)
    })
    private let disposables = DisposableSet()

    init(context: any AccountContextProtocol, page: PlumaMusicPage? = nil, tracksToAdd: [PlumaMusicTrack] = [], editedPlaylist: PlumaMusicPlaylist? = nil) {
        self.context = context
        let music = PlumaMusicContext.get(context)
        self.music = music
        self.page = page
        self.content = page.map { PlumaMusicPageContent($0, music: music) }
        self.tracksToAdd = tracksToAdd
        self.editedPlaylist = editedPlaylist
        images = PlumaMusicImages.source(music: music, context: context)
        store = PlumaMusicItemStore(coverName: { [weak music] in music?.coverName($0, size: $1) ?? "" })
        if let page {
            store.register(page)
        }
        music.library.loadIfNeeded()
    }

    deinit {
        disposables.dispose()
        relatedDisposable?.dispose()
    }

    // MARK: The libraries of the documents

    func libraries() -> LoomLibraries {
        let libraries = LoomLibraries([LoomTelegramLibraries.plumaMusic])
        implementSources(libraries)
        playerLibrary.implement(libraries)
        implementActions(libraries)
        return libraries
    }

    private func source(_ libraries: LoomLibraries, _ name: String, _ signal: @escaping ([Value]) -> Signal<Value, NoError>) {
        libraries.implementSource("plumaMusic." + name) { args, _, update in
            let disposable = (signal(args) |> deliverOnMainQueue).start(next: update)
            return { disposable.dispose() }
        }
    }

    private func implementSources(_ libraries: LoomLibraries) {
        let music = self.music
        source(libraries, "home") { [weak self] _ in
            return combineLatest(music.home.value, music.library.ids) |> deliverOnMainQueue |> map { self?.home($0, saved: $1) ?? .null }
        }
        source(libraries, "library") { [weak self] _ in
            guard let self else {
                return .complete()
            }
            return self.recentlyAdded.value |> deliverOnMainQueue |> map { [weak self] in self?.library($0) ?? .null }
        }
        source(libraries, "search") { [weak self] args in
            guard let self else {
                return .complete()
            }
            return self.searchResults(query: args.first?.text ?? "", tab: args.count > 1 ? args[1].asInt ?? 0 : 0)
        }
        source(libraries, "suggestions") { args in
            let query = (args.first?.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !query.isEmpty else {
                return .single(.list([]))
            }
            // What was suggested for the last letter stays until the next answer.
            return (.complete() |> delay(0.2, queue: Queue.mainQueue())) |> then(music.requests.suggestions(query: query)
            |> map { .list($0.map { .string($0) }) }
            |> `catch` { _ in .single(.list([])) })
        }
        source(libraries, "hints") { [weak self] args in
            let query = (args.first?.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !query.isEmpty else {
                return .single(.record(["cards": .list([]), "tracks": .list([])]))
            }
            let hints = music.requests.hints(query: query)
            |> map(Optional.init)
            |> `catch` { _ -> Signal<PlumaMusicItems?, NoError> in .single(nil) }
            return (.complete() |> delay(0.2, queue: Queue.mainQueue())) |> then(combineLatest(hints, music.library.ids) |> deliverOnMainQueue |> map { items, saved in
                guard let self, let items else {
                    return .record(["cards": .list([]), "tracks": .list([])])
                }
                self.store.setList("hints", items.tracks)
                return .record([
                    "cards": .list(items.artists.map { self.store.record($0) } + items.albums.map { self.store.record($0) }),
                    "tracks": self.store.records(items.tracks, saved: saved)
                ])
            })
        }
        source(libraries, "transfers") { [weak self] _ in
            guard case .transfer? = self?.page else {
                return .complete()
            }
            return music.transfers.value |> deliverOnMainQueue |> map { [weak self] in self?.transfers($0) ?? .null }
        }
        source(libraries, "recentSearches") { _ in
            return music.recentSearches.value |> map { .list($0.map { .string($0) }) }
        }
        source(libraries, "playback") { _ in
            return music.player.playback |> map { playback in
                let phase: String
                switch playback?.phase {
                case .waiting?: phase = "waiting"
                case .playing?: phase = "playing"
                case .paused?: phase = "paused"
                case nil: phase = ""
                }
                return .record(["track": .string(playback.map { String($0.trackId) } ?? ""), "phase": .string(phase)])
            }
        }
        source(libraries, "starting") { _ in
            return music.player.starting |> map { seed in
                if case let .artist(id)? = seed {
                    return .string("station:\(id)")
                }
                return .string("")
            }
        }
        source(libraries, "profile") { [weak self] _ in
            guard let context = self?.context else {
                return .complete()
            }
            return context.account.postbox.loadedPeerWithId(context.peerId) |> deliverOnMainQueue |> map { [weak self] peer in
                self?.images.update([peer])
                return .record(["avatar": .string(LoomPeerAvatars.name(peer.id))])
            }
        }
        source(libraries, "details") { [weak self] _ in
            guard let self, let content = self.content else {
                return .complete()
            }
            return combineLatest(content.changes, music.library.ids, self.relatedPromise.get()) |> deliverOnMainQueue |> map { [weak self] _, saved, _ in self?.pageRecord(saved: saved) ?? .null }
        }
        source(libraries, "downloads") { _ in
            return music.offline.state |> map { offline in
                var values: [String: Value] = [:]
                for track in offline.tracks {
                    values["track:\(track.track.id)"] = PlumaMusicScreen.record(track.status)
                }
                for collection in offline.collections {
                    let key: String
                    switch collection.content.id {
                    case let .album(id): key = "album:\(id)"
                    case let .playlist(id): key = "playlist:\(id)"
                    case .liked: key = PlumaMusicPage.libraryTracks.key
                    }
                    values[key] = offline.status(collection: collection.content.id).map(PlumaMusicScreen.record)
                }
                return .record(LoomRecord(values))
            }
        }
        source(libraries, "pageBar") { [weak self] _ in
            guard let self, let content = self.content else {
                return .complete()
            }
            return content.changes |> deliverOnMainQueue |> map { [weak self] in self?.pageBar() ?? .list([]) }
        }
        source(libraries, "ownPlaylists") { [weak self] _ in
            guard let self else {
                return .complete()
            }
            return self.ownPlaylists.value |> deliverOnMainQueue |> map { [weak self] state in
                guard let self else {
                    return .null
                }
                var items: [Value] = []
                var hasMore = false
                if let value = state.value {
                    items = value.playlists.filter(\.isCreator).map { self.store.record($0) }
                    hasMore = value.hasMore
                }
                return .record(["state": .string(PlumaMusicScreen.name(state)), "items": .list(items), "hasMore": .bool(hasMore)])
            }
        }
        source(libraries, "playlists") { [weak self] _ in
            guard let self else {
                return .complete()
            }
            return self.ownPlaylists.value |> deliverOnMainQueue |> map { [weak self] state in
                guard let self else {
                    return .null
                }
                let value = state.value
                return .record([
                    "state": .string(PlumaMusicScreen.name(state)),
                    "items": .list(value?.playlists.map { self.store.sidebarRecord($0) } ?? []),
                    "hasMore": .bool(value?.hasMore ?? false)
                ])
            }
        }
        libraries.implement("plumaMusic.menu") { [weak self] args in
            return .list(self?.menu(key: args.first?.text ?? "", list: args.count > 1 ? args[1].text : "") ?? [])
        }
    }

    private static func name<T>(_ state: PlumaMusicLoad<T>) -> String {
        switch state {
        case .loading: return "loading"
        case .ready: return "ready"
        case .failed: return "failed"
        }
    }

    private static func record(_ status: PlumaMusicOfflineStatus) -> Value {
        let name: String
        var share: Float = 0
        var text = ""
        switch status {
        case .waiting:
            name = "waiting"
            text = PlumaMusicTexts.text("DownloadWaiting")
        case let .loading(value):
            name = "loading"
            share = value
            text = PlumaMusicTexts.text("Downloading") + (value > 0 ? " · \(Int(value * 100))%" : "")
        case .ready:
            name = "ready"
            text = PlumaMusicTexts.text("Downloaded")
        case let .failed(failure):
            name = "failed"
            switch failure {
            case .generic: text = PlumaMusicTexts.text("DownloadFailed")
            case .unavailable: text = PlumaMusicTexts.text("TrackUnavailable")
            case .noSpace: text = PlumaMusicTexts.text("DownloadNoSpace")
            case .limit: text = PlumaMusicTexts.text("DownloadLimit")
            }
        }
        return .record(["state": .string(name), "share": .double(Double(share)), "text": .string(text)])
    }

    // MARK: Home

    private func home(_ state: PlumaMusicLoad<PlumaMusicHomeLayout>, saved: PlumaMusicLibrary.Ids) -> Value {
        guard let layout = state.value else {
            return .record(["state": .string(PlumaMusicScreen.name(state)), "picks": .list([]), "shelves": .list([]), "credit": .string(""), "kept": .bool(!music.offline.current.tracks.isEmpty)])
        }
        // Pluma's green leads; the row of the mixes under it begins half the palette away, so that no card has a neighbour of
        // its colour above it either.
        let picks = layout.picks.enumerated().map { store.record($1, colors: PlumaMusicPalette.colors(place: $0, start: 1), saved: saved) }
        var shelves: [Value] = []
        func shelf(_ id: String, _ title: String, cards: [Value], height: Int = 180) {
            if !cards.isEmpty {
                shelves.append(.record(["id": .string(id), "kind": .string("cards"), "title": .string(title), "key": .string(""), "cards": .list(cards), "height": .int(height), "tracks": .list([]), "list": .string("")]))
            }
        }
        func tracks(_ id: String, _ title: String, key: String, _ list: [PlumaMusicTrack]) {
            if !list.isEmpty {
                store.setList("home:" + id, list)
                shelves.append(.record(["id": .string(id), "kind": .string("chart"), "title": .string(title), "key": .string(key), "cards": .list([]), "height": .int(0), "tracks": store.records(Array(list.prefix(16)), saved: saved), "list": .string("home:" + id)]))
            }
        }
        func title(_ key: String) -> String {
            return PlumaMusicTexts.text("Home." + key)
        }
        shelf("recent", title("Recent"), cards: layout.recentAlbums.map { store.record($0) })
        tracks("recentTracks", layout.recentAlbums.isEmpty ? title("Recent") : PlumaMusicTexts.text("ListenAgain"), key: "library:history", layout.recentTracks)
        shelf("mixes", title("MadeForYou"), cards: layout.genreMixes.enumerated().map { store.record($1, colors: PlumaMusicPalette.colors(place: $0, start: 4)) }, height: 164)
        shelf("stations", title("Stations"), cards: layout.stations.map { store.record(station: $0) })
        shelf("newAlbums", title("NewAlbums"), cards: layout.newAlbums.map { store.record($0) })
        shelf("artists", title("Artists"), cards: layout.artists.map { store.record($0) }, height: 134)
        for chart in layout.charts {
            let page = PlumaMusicPage.chart(chart.chart, kind: chart.kind)
            store.register(page)
            tracks(chart.kind, page.title, key: page.key, chart.tracks)
        }
        return .record([
            "state": .string(layout.isEmpty ? "empty" : "ready"),
            "picks": .list(picks),
            "shelves": .list(shelves),
            "credit": .string(credit),
            "kept": .bool(false)
        ])
    }

    /// The line the licence of the radio's data asks for; the server has it.
    private var credit: String {
        guard let text = context?.appConfiguration.data?["pluma_music_radio_credit"] as? String, !text.isEmpty else {
            return ""
        }
        return String(format: PlumaMusicTexts.text("RadioSource"), text)
    }

    // MARK: The library

    private func library(_ state: PlumaMusicLoad<PlumaMusicList.Items>) -> Value {
        var items: [Value] = []
        if let value = state.value {
            items = value.albums.map { store.record($0) } + value.playlists.map { store.record($0) } + value.artists.map { store.record($0) }
            if items.isEmpty, !value.tracks.isEmpty {
                store.register(.libraryTracks)
            }
        }
        // The tracks have their own list; the library is not empty with them alone.
        let hasTracks = !(state.value?.tracks.isEmpty ?? true)
        return .record(["state": .string(items.isEmpty && hasTracks ? "tracks" : PlumaMusicScreen.name(state)), "own": .list([PlumaMusicPage.libraryTracks, .history, .downloads].map { store.ownRecord($0) }), "items": .list(items)])
    }

    // MARK: Search

    private static let tabs: [PlumaMusicFilter] = [.all, .tracks, .artists, .albums, .playlists]

    private func searchResults(query: String, tab: Int) -> Signal<Value, NoError> {
        guard !query.isEmpty, PlumaMusicScreen.tabs.indices.contains(tab) else {
            search = nil
            return .single(searchRecord(nil, tab: 0, saved: PlumaMusicLibrary.Ids()))
        }
        let filter = PlumaMusicScreen.tabs[tab]
        let requests = music.requests
        let list = PlumaMusicList(fetch: { offset in
            requests.search(query: query, filter: filter, offset: offset, limit: 50)
        })
        search = (query, tab, list)
        return combineLatest(list.value, music.library.ids) |> deliverOnMainQueue |> map { [weak self] state, saved in
            self?.searchRecord(state, tab: tab, saved: saved) ?? .null
        }
    }

    private func searchRecord(_ state: PlumaMusicLoad<PlumaMusicList.Items>?, tab: Int, saved: PlumaMusicLibrary.Ids) -> Value {
        var top: [Value] = []
        var cards: [Value] = []
        var tracks: Value = .list([])
        var hasMore = false
        if let items = state?.value {
            store.setList("search", items.tracks, more: search?.list.restOfTracks)
            tracks = store.records(items.tracks, saved: saved)
            hasMore = items.hasMore
            if tab == 0 {
                // An artist asked for by name comes before their songs; the rest follows the songs.
                top = items.artists.prefix(1).map { store.record($0) } + items.albums.prefix(2).map { store.record($0) }
                cards = items.artists.dropFirst().map { store.record($0) } + items.albums.dropFirst(2).map { store.record($0) } + items.playlists.map { store.record($0) }
            } else {
                cards = items.artists.map { store.record($0) } + items.albums.map { store.record($0) } + items.playlists.map { store.record($0) }
            }
        }
        return .record([
            "state": .string(state.map(PlumaMusicScreen.name) ?? "idle"),
            "top": .list(top),
            "tracks": tracks,
            "cards": .list(cards),
            "hasMore": .bool(hasMore)
        ])
    }

    // MARK: A page

    private var ownPlaylist: PlumaMusicPlaylist? {
        if case let .playlist(playlist)? = page {
            if case let .playlist(value)? = content, let full = value.state.value {
                return full.playlist.isCreator ? full.playlist : nil
            }
            return playlist.isCreator ? playlist : nil
        }
        return nil
    }

    private func pageBar() -> Value {
        switch page {
        case .libraryPlaylists?:
            return .list([.record(["id": .string("new"), "title": .string("Pluma.Music.NewPlaylist")])])
        case .history?:
            if case let .list(list)? = content, let items = list.state.value, !items.tracks.isEmpty {
                return .list([.record(["id": .string("clear"), "title": .string("Pluma.Music.ClearHistory")])])
            }
            return .list([])
        case .downloads?:
            // One button for both: beside each other they leave no room for the title of a narrow column.
            return .list([.record(["id": .string("downloads"), "title": .string("Pluma.Music.DownloadsLimit")])])
        default:
            return .list([])
        }
    }

    /// "12 tracks, 48 minutes" without a plural in ten languages: the count beside its word, and the length as a clock.
    private static func info(_ tracks: [PlumaMusicTrack], count: Int32) -> String {
        let seconds = tracks.reduce(Int32(0)) { $0 + $1.duration }
        return [PlumaMusicTexts.text("Tracks") + ": " + String(max(count, Int32(tracks.count))), seconds > 0 ? plumaMusicDurationText(seconds) : ""].filter { !$0.isEmpty }.joined(separator: " · ")
    }

    private func loadRelated(artistId: Int64?) {
        guard related == nil, let artistId else {
            return
        }
        let requests = music.requests
        let value = PlumaMusicValue(fetch: { requests.artist(id: artistId) })
        related = value
        relatedDisposable = (value.value |> deliverOnMainQueue).start(next: { [weak self] state in
            if state.value != nil {
                self?.relatedPromise.set(1)
            }
        })
    }

    private func pageRecord(saved: PlumaMusicLibrary.Ids) -> Value {
        guard let page, let content else {
            return .null
        }
        var record: [String: Value] = [
            "state": .string("loading"), "kind": .string(PlumaMusicItemStore.split(page.key).kind), "title": .string(page.title), "subtitle": .string(""),
            "about": .string(""), "cover": .string(""), "icon": .string("note"), "round": .bool(false), "colors": .null, "header": .bool(true),
            "playable": .bool(true), "canSave": .bool(false), "saved": .bool(false), "own": .bool(false), "key": .string(page.key), "tracks": .list([]),
            "cards": .list([]), "cardsTitle": .string(""), "numbered": .bool(false), "hasMore": .bool(false), "empty": .string(""), "error": .string(""),
            "caption": .string(""), "info": .string(""), "glyph": .string(page.paint?.glyph ?? ""), "names": .list([]), "latest": .null, "canDownload": .bool(false), "canShare": .bool(false), "byArtist": .string("")
        ]
        func state<T>(_ state: PlumaMusicLoad<T>) {
            record["state"] = .string(PlumaMusicScreen.name(state))
            if case .failed(.notFound) = state {
                record["error"] = .string("gone")
            }
        }
        func tracks(_ tracks: [PlumaMusicTrack], more: Signal<[PlumaMusicTrack], NoError>? = nil) {
            store.setList("page", tracks, more: more)
            record["tracks"] = store.records(tracks, saved: saved)
        }
        func cover(_ image: TelegramMediaImage?) {
            record["cover"] = .string(music.coverName(image, size: .page))
        }
        func save(_ item: PlumaMusicItem) {
            record["canSave"] = .bool(true)
            record["saved"] = .bool(saved.contains(item))
        }

        switch content {
        case let .album(value):
            state(value.state)
            record["icon"] = .string("album")
            record["numbered"] = .bool(true)
            record["caption"] = .string(PlumaMusicTexts.text("Album"))
            var album: PlumaMusicAlbum?
            if case let .album(known) = page {
                album = known
            }
            if let full = value.state.value {
                album = full.album
                store.register(.album(full.album))
                tracks(full.tracks)
                record["info"] = .string(PlumaMusicScreen.info(full.tracks, count: full.album.tracksCount))
                loadRelated(artistId: full.album.artistId)
                if let artist = related?.state.value {
                    let others = artist.albums.filter { $0.id != full.album.id }
                    record["cards"] = .list(others.map { store.record($0) })
                    record["cardsTitle"] = .string(others.isEmpty ? "" : PlumaMusicTexts.text("MoreByArtist"))
                }
                if let artistId = full.album.artistId {
                    let artist = PlumaMusicPage.artist(id: artistId, name: full.album.performer)
                    store.register(artist)
                    record["byArtist"] = .string(artist.key)
                }
                record["canDownload"] = .bool(!full.tracks.isEmpty)
            }
            if let album {
                record["title"] = .string(album.title)
                record["subtitle"] = .string([album.performer, album.year.map { String($0) } ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
                cover(album.cover)
                save(.album(album.id))
                record["canShare"] = .bool(true)
            }
        case let .artist(value):
            state(value.state)
            record["icon"] = .string("artist")
            record["round"] = .bool(true)
            record["caption"] = .string(PlumaMusicTexts.text("Artist"))
            if let full = value.state.value {
                record["title"] = .string(full.artist.name)
                cover(full.artist.photo)
                tracks(full.topTracks)
                record["cards"] = .list(full.albums.map { store.record($0) })
                record["cardsTitle"] = .string(full.albums.isEmpty ? "" : PlumaMusicTexts.text("Albums"))
                if let latest = full.albums.filter({ $0.year != nil }).max(by: { ($0.year ?? 0) < ($1.year ?? 0) }) {
                    record["latest"] = store.record(latest)
                }
                save(.artist(full.artist.id))
            }
        case let .playlist(value):
            state(value.state)
            record["icon"] = .string("playlist")
            record["caption"] = .string(PlumaMusicTexts.text("Playlist"))
            record["empty"] = .string(PlumaMusicTexts.text("EmptyPlaylistText"))
            var playlist: PlumaMusicPlaylist?
            if case let .playlist(known) = page {
                playlist = known
            }
            if let full = value.state.value {
                playlist = full.playlist
                store.register(.playlist(full.playlist))
                tracks(full.tracks)
                record["info"] = .string(full.tracks.isEmpty ? "" : PlumaMusicScreen.info(full.tracks, count: full.count))
                record["canDownload"] = .bool(!full.tracks.isEmpty)
                if !full.playlist.isCreator, let owner = full.owner {
                    record["subtitle"] = .string(owner._asPeer().compactDisplayTitle)
                }
            }
            if let playlist {
                if playlist.isCreator {
                    record["subtitle"] = .string(PlumaMusicTexts.text("YourPlaylist"))
                }
                record["title"] = .string(playlist.title)
                record["about"] = .string(playlist.about ?? "")
                record["own"] = .bool(playlist.isCreator)
                cover(playlist.cover)
                record["canShare"] = .bool(true)
                pageTitleChanged?(playlist.title)
            }
        case let .list(list):
            state(list.state)
            record["empty"] = .string(emptyText(page))
            if case .chart = page {
                record["numbered"] = .bool(true)
                record["cover"] = .string("")
                record["colors"] = PlumaMusicItemStore.colors(PlumaMusicPalette.colors(place: page.key == "chart:chart_world" ? 7 : (page.key == "chart:chart_pluma" ? 1 : 0)))
            } else if let paint = page.paint {
                record["colors"] = PlumaMusicItemStore.colors(paint.colors)
                record["caption"] = .string(PlumaMusicTexts.text("Playlist"))
                if case .libraryTracks = page, let items = list.state.value, !items.tracks.isEmpty {
                    record["info"] = .string(PlumaMusicTexts.text("Tracks") + ": \(max(items.count, Int32(items.tracks.count)))")
                    record["canDownload"] = .bool(true)
                }
            } else {
                record["header"] = .bool(false)
            }
            if let items = list.state.value {
                tracks(items.tracks, more: list.restOfTracks)
                record["cards"] = .list(items.albums.map { store.record($0) } + items.artists.map { store.record($0) } + items.playlists.map { store.record($0) })
                record["hasMore"] = .bool(items.hasMore)
            }
        case let .tracks(list):
            record["state"] = .string("ready")
            record["subtitle"] = .string(PlumaMusicItemStore.performers(list))
            if case let .mix(_, colors) = page {
                record["colors"] = PlumaMusicItemStore.colors(colors)
            }
            tracks(list)
        case let .downloads(offline):
            let kept = offline.current
            record["state"] = .string("ready")
            record["icon"] = .string("download")
            record["colors"] = page.paint.map { PlumaMusicItemStore.colors($0.colors) } ?? .null
            record["empty"] = .string(PlumaMusicTexts.text("DownloadsEmptyText"))
            record["subtitle"] = .string(kept.tracks.isEmpty ? "" : String.prettySized(with: kept.size, round: true))
            record["info"] = .string(kept.tracks.isEmpty ? "" : PlumaMusicTexts.text("DownloadedMusicText"))
            record["cards"] = .list(kept.collections.map { store.record($0.content) })
            record["cardsTitle"] = .string(kept.collections.isEmpty ? "" : PlumaMusicTexts.text("Albums") + " · " + PlumaMusicTexts.text("Playlists"))
            tracks(kept.tracks.map { offline.track(id: $0.track.id) ?? $0.track })
        case .transfer:
            record["state"] = .string("ready")
            record["header"] = .bool(false)
            record["playable"] = .bool(false)
        case let .names(value):
            state(value.state)
            record["header"] = .bool(false)
            record["playable"] = .bool(false)
            record["names"] = .list((value.state.value ?? []).map { .string($0) })
        }
        return .record(LoomRecord(record))
    }

    private func transfers(_ state: PlumaMusicTransfers.State) -> Value {
        let titles = ["youtube": PlumaMusicTexts.text("TransferYouTubeMusic"), "spotify": PlumaMusicTexts.text("TransferSpotify")]
        let services = ["youtube", "spotify"].filter { state.services.contains($0) }.map { id -> Value in
            .record(["id": .string(id), "title": .string(titles[id] ?? "")])
        }
        return .record([
            "sending": .bool(state.isSending),
            "services": .list(services),
            "reading": .string(state.reading ?? ""),
            "list": .list(state.list.map { store.record($0) }),
            "partial": .bool(state.list.contains(where: { $0.listed > $0.total })),
            "running": .bool(state.list.contains(where: { !$0.isDone }))
        ])
    }

    private func emptyText(_ page: PlumaMusicPage) -> String {
        switch page {
        case .chart, .album, .albumOfTrack, .artist, .playlist, .mix:
            return ""
        case .history:
            return PlumaMusicTexts.text("EmptyHistoryText")
        case .libraryTracks:
            return PlumaMusicTexts.text("LikedText")
        default:
            return PlumaMusicTexts.text("EmptyLibraryText")
        }
    }

    // MARK: The menu of an item

    private func item(_ id: String, _ key: String, _ icon: String, destructive: Bool = false) -> Value {
        return .record(["id": .string(id), "title": .string(PlumaMusicTexts.text(key)), "icon": .string(icon), "destructive": .bool(destructive)])
    }

    private func downloadItem(_ status: PlumaMusicOfflineStatus?, isAvailable: Bool) -> [Value] {
        switch status {
        case nil:
            return isAvailable ? [item("download", "Download", "menu_save_as")] : []
        case .failed?:
            return [item("download", "Download", "menu_save_as"), item("removeDownload", "RemoveDownload", "menu_delete")]
        case .waiting?, .loading?, .ready?:
            return [item("removeDownload", "RemoveDownload", "menu_delete")]
        }
    }

    private func menu(key: String, list: String) -> [Value] {
        let separator: Value = .record(["separator": .bool(true)])
        let closing: Value = .record(["id": .string("close"), "title": .string(localizedString("Navigation.Close")), "icon": .string("menu_close_multiple")])
        var items: [Value] = []
        if key == "downloads" {
            let kept = music.offline.current
            let current = kept.limit
            let removal = kept.tracks.isEmpty ? [] : [separator, item("removeDownloads", "RemoveAllDownloads", "menu_delete", destructive: true)]
            return PlumaMusicOfflineStore.limits.map { limit in
                let title = limit == 0 ? PlumaMusicTexts.text("NoLimit") : String.prettySized(with: limit, round: true)
                return .record(["id": .string(String(limit)), "title": .string(title), "icon": .string(limit == current ? "menu_check_selected" : ""), "destructive": .bool(false)])
            } + removal
        }
        if let track = store.track(key) {
            if !track.isUnavailable {
                items += [item("next", "PlayNext", "menu_send_now"), item("queue", "AddToQueue", "menu_list"), item("radio", "StartRadio", "menu_voice"), separator]
            }
            let isSaved = music.library.isSaved(.track(track.id))
            items.append(isSaved ? item("unsave", "RemoveFromLibrary", "menu_remove_from_favorites") : item("save", "AddToLibrary", "menu_add_to_favorites"))
            items.append(item("add", "AddToPlaylist", "menu_music_add"))
            items.append(contentsOf: downloadItem(music.offline.current.status(trackId: track.id), isAvailable: !track.isUnavailable))
            items.append(item("share", "SendToChat", "menu_forward"))
            if track.albumId != nil || track.artistId != nil {
                items.append(separator)
            }
            if track.albumId != nil {
                items.append(item("album", "OpenAlbum", "menu_music"))
            }
            if track.artistId != nil {
                items.append(item("artist", "OpenArtist", "menu_open_profile"))
            }
            if list == "page", ownPlaylist != nil {
                items += [separator, item("remove", "RemoveFromPlaylist", "menu_delete", destructive: true)]
            }
            if list == "bar" {
                items += [separator, closing]
            }
            return items
        }
        let (kind, id) = PlumaMusicItemStore.split(key)
        if kind == "transfer", let transfer = Int64(id).flatMap({ music.transfers.transfer(id: $0) }) {
            items.append(item("open", "TransferOpen", "menu_music"))
            if transfer.missing > 0 {
                items.append(item("missing", "TransferMissing", "menu_list"))
            }
            return items + [separator, transfer.isDone ? item("forget", "TransferForget", "menu_delete") : item("forget", "TransferStop", "menu_delete", destructive: true)]
        }
        if kind == "station" {
            return [item("radio", "StartRadio", "menu_voice"), item("artist", "OpenArtist", "menu_open_profile")]
        }
        guard let page = store.page(key) else {
            // The bar plays the files of the chats too, which are not of the section.
            return list == "bar" ? [closing] : []
        }
        switch page {
        case .album, .albumOfTrack, .mix, .playlist:
            items += [item("play", "Listen", "menu_play"), item("shuffle", "Shuffle", "menu_reload"), item("next", "PlayNext", "menu_send_now"), item("queue", "AddToQueue", "menu_list")]
        case .artist:
            items += [item("play", "Listen", "menu_play"), item("radio", "StartRadio", "menu_voice")]
        case .chart, .libraryTracks:
            items += [item("play", "Listen", "menu_play"), item("shuffle", "Shuffle", "menu_reload")]
        default:
            return []
        }
        switch page {
        case let .album(album):
            items.append(contentsOf: downloadItem(music.offline.current.status(collection: .album(album.id)), isAvailable: true))
            items.append(item("share", "SendToChat", "menu_forward"))
        case let .playlist(playlist):
            items.append(contentsOf: downloadItem(music.offline.current.status(collection: .playlist(playlist.id)), isAvailable: true))
            items.append(item("share", "SendToChat", "menu_forward"))
        default:
            break
        }
        if case let .playlist(playlist) = page {
            items.append(item("radio", "StartRadio", "menu_voice"))
            items.append(separator)
            if playlist.isCreator {
                items.append(item("edit", "EditPlaylist", "menu_edit"))
                items.append(item("cover", "ChooseCover", "menu_shared_media"))
                if playlist.hasOwnCover {
                    items.append(item("drawnCover", "AutomaticCover", "menu_reset"))
                }
                items += [item("delete", "DeletePlaylist", "menu_delete", destructive: true)]
            } else {
                // The server gives no ids of the saved playlists: both ways are there, and each is harmless twice.
                items += [item("save", "AddToLibrary", "menu_add_to_favorites"), item("unsave", "RemoveFromLibrary", "menu_remove_from_favorites")]
            }
        } else if let libraryItem = store.libraryItem(key) {
            items.append(separator)
            items.append(music.library.isSaved(libraryItem) ? item("unsave", "RemoveFromLibrary", "menu_remove_from_favorites") : item("save", "AddToLibrary", "menu_add_to_favorites"))
        }
        return items
    }

    // MARK: Actions

    private func implementActions(_ libraries: LoomLibraries) {
        func action(_ name: String, _ perform: @escaping (PlumaMusicScreen, [Value], LoomCall) -> Void) {
            libraries.implementAction("plumaMusic." + name) { [weak self] args, call in
                if let self {
                    perform(self, args, call)
                }
            }
        }
        action("open") { screen, args, _ in screen.open(args.first?.text ?? "") }
        action("play") { screen, args, _ in screen.play(args.first?.text ?? "", list: args.count > 1 ? args[1].text : "") }
        action("playAll") { screen, args, _ in screen.play(all: args.first?.text ?? "", shuffled: false) }
        action("shuffleAll") { screen, args, _ in screen.play(all: args.first?.text ?? "", shuffled: true) }
        action("toggleSaved") { screen, args, _ in screen.toggleSaved(args.first?.text ?? "") }
        action("pick") { screen, args, _ in
            guard args.count > 2 else {
                return
            }
            if args[1].text == "downloads" {
                if let limit = Int64(args[0].text) {
                    screen.music.offline.setLimit(limit)
                }
                return
            }
            screen.pick(args[0].text, key: args[1].text, list: args[2].text)
        }
        action("remember") { screen, args, _ in screen.music.recentSearches.add(args.first?.text ?? "") }
        action("clearRecent") { screen, _, _ in screen.music.recentSearches.clear() }
        action("retry") { screen, args, _ in screen.retry(args.first?.text ?? "") }
        action("loadMore") { screen, args, _ in
            switch args.first?.text {
            case "search":
                screen.search?.list.loadMore()
            case "picker":
                screen.ownPlaylists.loadMore()
            default:
                if case let .list(list)? = screen.content {
                    list.loadMore()
                }
            }
        }
        action("openProfile") { screen, _, _ in
            if let context = screen.context {
                AppActions.perform(.plumaMusicOpenProfile, context)
            }
        }
        action("chooseSection") { screen, args, _ in
            let key = args.first?.text ?? ""
            screen.sectionChosen?(key, screen.store.page(key))
        }
        action("typeQuery") { screen, args, _ in
            screen.queryTyped?(args.first?.text ?? "", args.count > 1 && args[1].isTruthy)
        }
        action("chooseQuery") { screen, args, _ in screen.queryChosen?(args.first?.text ?? "") }
        action("submitQuery") { screen, args, _ in screen.querySubmitted?(args.first?.text ?? "") }
        action("startTransfer") { screen, args, call in
            guard args.count > 1 else {
                return
            }
            screen.music.transfers.start(link: args[1].text, completion: { call.send(args[0].text, [.bool($0)]) })
        }
        action("chooseTransferFile") { screen, _, _ in
            guard let window = screen.context?.window else {
                return
            }
            let transfers = screen.music.transfers
            filePanel(with: ["csv", "json", "zip", "txt"], allowMultiple: false, for: window, completion: { paths in
                if let path = paths?.first {
                    transfers.start(file: path)
                }
            })
        }
        action("signIn") { screen, args, _ in screen.music.transfers.signIn(service: args.first?.text ?? "") }
        action("back") { screen, _, _ in screen.back?() }
        action("openPlayer") { screen, args, _ in
            if let context = screen.context {
                PlumaMusicPlayerWindow.open(context: context, pane: args.first?.text ?? "")
            }
        }
        action("share") { screen, args, _ in screen.share(args.first?.text ?? "") }
        action("download") { screen, args, _ in screen.toggleDownload(args.first?.text ?? "") }
        action("removeDownloads") { screen, _, _ in screen.music.offline.removeAll() }
        action("newPlaylist") { screen, _, _ in
            guard let context = screen.context else {
                return
            }
            PlumaMusicScreens.editPlaylist(context: context, playlist: nil, tracks: [], saved: { [weak music = screen.music] playlist in
                if let context = music?.account {
                    PlumaMusicScreens.open(.playlist(playlist), context: context)
                }
            })
        }
        action("newPlaylistWithTracks") { screen, args, call in
            guard let context = screen.context, let event = args.first?.text else {
                return
            }
            let music = screen.music
            PlumaMusicScreens.editPlaylist(context: context, playlist: nil, tracks: screen.tracksToAdd, saved: { [weak music] playlist in
                call.send(event, [.bool(true)])
                music?.notice(PlumaMusicTexts.text("AddedToPlaylist"), page: .playlist(playlist))
            })
        }
        action("savePlaylist") { screen, args, call in
            guard args.count > 2 else {
                return
            }
            screen.savePlaylist(title: args[1].text, about: args[2].text, completion: { done, field in
                call.send(args[0].text, [.bool(done), .string(field)])
            })
        }
        action("addTo") { screen, args, call in
            guard args.count > 1, case let .playlist(playlist)? = screen.store.page(args[1].text) else {
                return
            }
            let music = screen.music
            screen.edit(playlist, add: screen.tracksToAdd.map(\.id), completion: { [weak music] done in
                call.send(args[0].text, [.bool(done)])
                if done {
                    music?.notice(PlumaMusicTexts.text("AddedToPlaylist"), page: .playlist(playlist))
                }
            })
        }
        action("move") { screen, args, call in
            guard let from = args.first?.asInt, args.count > 1, let to = args[1].asInt else {
                return
            }
            screen.move(from: from, to: to, failed: { call.send("orderFailed", []) })
        }
        action("clearHistory") { screen, _, _ in
            let music = screen.music
            _ = (music.requests.clearHistory() |> deliverOnMainQueue).start(error: { [weak music] _ in
                music?.notice(PlumaMusicTexts.text("ActionFailed"))
            }, completed: { [weak music] in
                music?.library.playlistsChanged()
                music?.home.refresh()
            })
        }
    }

    private func open(_ key: String) {
        let (kind, _) = PlumaMusicItemStore.split(key)
        if kind == "station" {
            radio(key)
        } else if kind == "transfer" {
            pick("open", key: key, list: "")
        } else if let page = store.page(key), let context {
            PlumaMusicScreens.open(page, context: context)
        }
    }

    private func play(_ key: String, list: String) {
        guard let track = store.track(key) else {
            return
        }
        let trackList = store.list(list)
        music.player.tap(track, in: trackList?.tracks ?? [track], more: trackList?.more)
    }

    private func unavailable(_ error: PlumaMusicError?) {
        music.notice(PlumaMusicTexts.error(error ?? .trackUnavailable))
    }

    /// A radio the server has no tracks for is no failure of the section.
    private func radioFailed(_ error: PlumaMusicError?) {
        music.notice(error.map { $0 == .notFound ? PlumaMusicTexts.text("RadioEmpty") : PlumaMusicTexts.error($0) } ?? PlumaMusicTexts.text("RadioEmpty"))
    }

    private func play(all key: String, shuffled: Bool) {
        if let page, let shown = store.page(key), shown.isSame(page), let list = store.list("page") {
            if !music.player.play(all: list.tracks, shuffled: shuffled, more: list.more) {
                unavailable(nil)
            }
        } else if let tracks = tracks(of: key) {
            music.player.start(tracks, shuffled: shuffled, failed: { [weak self] error in self?.unavailable(error) })
        }
    }

    /// The tracks of an item that is known without them.
    private func tracks(of key: String) -> Signal<[PlumaMusicTrack], PlumaMusicError>? {
        let requests = music.requests
        switch store.page(key) {
        case let .album(album)?:
            return requests.album(id: album.id) |> map { $0.tracks }
        case let .albumOfTrack(id, _)?:
            return requests.album(id: id) |> map { $0.tracks }
        case let .artist(id, _)?:
            return requests.artist(id: id) |> map { $0.topTracks }
        case let .playlist(playlist)?:
            return plumaMusicWholePlaylist(requests: requests, id: playlist.id, accessHash: playlist.accessHash) |> map { $0.tracks }
        case let .mix(mix, _)?:
            return .single(mix.tracks)
        case let .chart(chart, _)?:
            return plumaMusicPage(requests.chart(chart, offset: "", limit: PlumaMusicList.pageSize, hash: 0)) |> map { $0.tracks }
        case .libraryTracks?:
            return plumaMusicLibrary(requests: requests, filter: .tracks, offset: "", limit: PlumaMusicList.pageSize) |> map { $0.tracks }
        default:
            return nil
        }
    }

    private func toggleSaved(_ key: String) {
        if let item = store.libraryItem(key) {
            setSaved(item, !music.library.isSaved(item))
        }
    }

    private func setSaved(_ item: PlumaMusicItem, _ value: Bool) {
        // The change goes on when the screen is closed.
        let music = self.music
        _ = (music.library.set(item, value: value) |> deliverOnMainQueue).start(error: { [weak music] _ in
            music?.notice(PlumaMusicTexts.text("ActionFailed"))
        }, completed: { [weak music] in
            guard case .track = item else {
                music?.notice(PlumaMusicTexts.text(value ? "AddedToLibrary" : "RemovedFromLibrary"))
                return
            }
            if value {
                music?.notice(PlumaMusicTexts.text("AddedToLiked"), page: .libraryTracks)
            } else {
                music?.notice(PlumaMusicTexts.text("RemovedFromLiked"))
            }
        })
    }

    private func radio(_ key: String) {
        let failed: (PlumaMusicError?) -> Void = { [weak self] error in self?.radioFailed(error) }
        if let track = store.track(key) {
            music.player.playRadio(.track(track.id), first: track, failed: failed)
            return
        }
        switch store.page(key) {
        case let .artist(id, _)?:
            music.player.playRadio(.artist(id), failed: failed)
        case let .playlist(playlist)?:
            music.player.playRadio(.playlist(playlist.id), failed: failed)
        default:
            break
        }
    }

    // MARK: Sending and keeping

    /// Sends an item by the app's window "Share".
    private func share(_ key: String) {
        guard let context else {
            return
        }
        let media: PlumaMusicMedia
        if let track = store.track(key) {
            media = TelegramMediaPlumaTrack(track: track, startTimestamp: nil)
        } else {
            switch store.page(key) {
            case let .album(album)?:
                media = TelegramMediaPlumaAlbum(album: album)
            case let .playlist(playlist)?:
                media = TelegramMediaPlumaPlaylist(playlist: playlist)
            default:
                return
            }
        }
        AppActions.perform(.plumaMusicShare, context, media)
    }

    /// What of an item is kept on this Mac.
    private func downloadStatus(_ key: String) -> PlumaMusicOfflineStatus? {
        let kept = music.offline.current
        if let track = store.track(key) {
            return kept.status(trackId: track.id)
        }
        switch store.page(key) {
        case let .album(album)?:
            return kept.status(collection: .album(album.id))
        case let .albumOfTrack(id, _)?:
            return kept.status(collection: .album(id))
        case let .playlist(playlist)?:
            return kept.status(collection: .playlist(playlist.id))
        default:
            return nil
        }
    }

    private func toggleDownload(_ key: String) {
        if case .libraryTracks? = store.page(key) {
            music.toggleLikedDownload()
            return
        }
        switch downloadStatus(key) {
        case nil, .failed?:
            download(key)
        case .waiting?, .loading?, .ready?:
            removeDownload(key)
        }
    }

    private func download(_ key: String) {
        let music = self.music
        if let track = store.track(key) {
            music.offline.download([track])
            return
        }
        let content: Signal<(PlumaMusicOfflineContent, [PlumaMusicTrack]), PlumaMusicError>
        switch store.page(key) {
        case let .album(album)?:
            content = music.requests.album(id: album.id) |> map { (.album($0.album), $0.tracks) }
        case let .albumOfTrack(id, _)?:
            content = music.requests.album(id: id) |> map { (.album($0.album), $0.tracks) }
        case let .playlist(playlist)?:
            content = plumaMusicWholePlaylist(requests: music.requests, id: playlist.id, accessHash: playlist.accessHash) |> map { (.playlist($0.playlist), $0.tracks) }
        default:
            return
        }
        // The wish outlives the screen.
        _ = (content |> deliverOnMainQueue).start(next: { [weak music] content, tracks in
            music?.download(content, tracks: tracks)
        }, error: { [weak music] error in
            music?.notice(PlumaMusicTexts.error(error))
        })
    }

    private func removeDownload(_ key: String) {
        if let track = store.track(key) {
            music.offline.remove(trackIds: [track.id])
            return
        }
        switch store.page(key) {
        case let .album(album)?:
            music.offline.remove(collection: .album(album.id))
        case let .albumOfTrack(id, _)?:
            music.offline.remove(collection: .album(id))
        case let .playlist(playlist)?:
            music.offline.remove(collection: .playlist(playlist.id))
        default:
            break
        }
    }

    private func pick(_ action: String, key: String, list: String) {
        guard let context else {
            return
        }
        if let id = Int64(PlumaMusicItemStore.split(key).id), let transfer = music.transfers.transfer(id: id), key == "transfer:\(id)" {
            switch action {
            case "open":
                PlumaMusicScreens.open(transfer.playlist.map { .playlist($0) } ?? .libraryTracks, context: context)
            case "missing":
                PlumaMusicScreens.open(.transferMissing(id: id), context: context)
            default:
                music.transfers.delete(id: id)
            }
            return
        }
        let track = store.track(key)
        switch action {
        case "play":
            play(all: key, shuffled: false)
        case "shuffle":
            play(all: key, shuffled: true)
        case "next", "queue":
            enqueue(key, next: action == "next")
        case "radio":
            radio(key)
        case "save", "unsave":
            if let item = store.libraryItem(key) {
                setSaved(item, action == "save")
            }
        case "share":
            share(key)
        case "download":
            download(key)
        case "removeDownload":
            removeDownload(key)
        case "add":
            if let track {
                PlumaMusicScreens.addToPlaylist(context: context, tracks: [track])
            }
        case "album":
            if let track, let id = track.albumId {
                PlumaMusicScreens.open(.albumOfTrack(id: id, title: track.album ?? ""), context: context)
            }
        case "artist":
            if let track, let id = track.artistId {
                PlumaMusicScreens.open(.artist(id: id, name: track.performer), context: context)
            } else if let page = store.page(key) {
                PlumaMusicScreens.open(page, context: context)
            }
        case "remove":
            if let track, let playlist = ownPlaylist {
                let music = self.music
                edit(playlist, remove: [track.id], completion: { [weak music] done in
                    if !done {
                        music?.notice(PlumaMusicTexts.text("ActionFailed"))
                    }
                })
            }
        case "edit":
            if case let .playlist(playlist)? = store.page(key) {
                PlumaMusicScreens.editPlaylist(context: context, playlist: playlist, tracks: [], saved: { _ in })
            }
        case "cover":
            if case let .playlist(playlist)? = store.page(key) {
                chooseCover(playlist)
            }
        case "drawnCover":
            if case let .playlist(playlist)? = store.page(key) {
                setCover(playlist, picture: nil)
            }
        case "delete":
            if case let .playlist(playlist)? = store.page(key) {
                delete(playlist)
            }
        default:
            break
        }
    }

    private func enqueue(_ key: String, next: Bool) {
        let music = self.music
        let add: ([PlumaMusicTrack]) -> Void = { [weak music] tracks in
            guard let music, !tracks.isEmpty else {
                return
            }
            let hadQueue = music.player.hasQueue
            if next {
                music.player.playNext(tracks)
            } else {
                music.player.addToQueue(tracks)
            }
            if hadQueue {
                music.notice(PlumaMusicTexts.text(next ? "PlaysNext" : "AddedToQueue"))
            }
        }
        if let track = store.track(key) {
            add([track])
        } else if let tracks = tracks(of: key) {
            _ = (tracks |> take(1) |> deliverOnMainQueue).start(next: add, error: { [weak music] error in
                music?.notice(PlumaMusicTexts.error(error))
            })
        }
    }

    private func retry(_ what: String) {
        switch what {
        case "home":
            music.home.refresh()
        case "library":
            recentlyAdded.reload()
        case "picker":
            ownPlaylists.reload()
        default:
            content?.reload()
        }
    }

    // MARK: Playlists

    private func edit(_ playlist: PlumaMusicPlaylist, add: [Int64]? = nil, remove: [Int64]? = nil, order: [Int64]? = nil, completion: @escaping (Bool) -> Void) {
        let music = self.music
        _ = (music.requests.editPlaylist(playlist, add: add, remove: remove, order: order) |> deliverOnMainQueue).start(next: { [weak music] _ in
            music?.library.playlistsChanged()
            completion(true)
        }, error: { _ in
            completion(false)
        })
    }

    private func move(from: Int, to: Int, failed: @escaping () -> Void) {
        guard let playlist = ownPlaylist, case let .playlist(value)? = content, let full = value.state.value, full.tracks.indices.contains(from), full.tracks.indices.contains(to) else {
            failed()
            return
        }
        var ids = full.tracks.map(\.id)
        ids.insert(ids.remove(at: from), at: to)
        let music = self.music
        edit(playlist, order: ids, completion: { [weak music] done in
            if !done {
                failed()
                music?.notice(PlumaMusicTexts.text("ActionFailed"))
            }
        })
    }

    private func savePlaylist(title: String, about: String, completion: @escaping (Bool, String) -> Void) {
        let music = self.music
        let request: Signal<PlumaMusicPlaylist, PlumaMusicError>
        if let editedPlaylist {
            request = music.requests.editPlaylist(editedPlaylist, title: title, about: about)
        } else {
            request = music.requests.createPlaylist(title: title, about: about.isEmpty ? nil : about, tracks: tracksToAdd.map(\.id))
        }
        let saved = playlistSaved
        _ = (request |> deliverOnMainQueue).start(next: { [weak music] playlist in
            music?.library.playlistsChanged()
            completion(true, "")
            saved?(playlist)
        }, error: { error in
            switch error {
            case .titleInvalid:
                completion(false, "name")
            case .aboutTooLong:
                completion(false, "about")
            default:
                completion(false, "")
            }
        })
    }

    private func chooseCover(_ playlist: PlumaMusicPlaylist) {
        guard let window = context?.window else {
            return
        }
        filePanel(with: ["png", "jpg", "jpeg", "heic", "webp", "tiff"], allowMultiple: false, for: window, completion: { [weak self] paths in
            guard let path = paths?.first else {
                return
            }
            DispatchQueue.global(qos: .userInitiated).async {
                let picture = PlumaMusicPicture.cover(path: path)
                DispatchQueue.main.async {
                    if let picture {
                        self?.setCover(playlist, picture: picture)
                    } else {
                        self?.music.notice(PlumaMusicTexts.text("ActionFailed"))
                    }
                }
            }
        })
    }

    /// `picture`: the person's own cover; nil for the one that is drawn of the tracks.
    private func setCover(_ playlist: PlumaMusicPlaylist, picture: Data?) {
        let music = self.music
        _ = (music.requests.setPlaylistCover(playlist, picture: picture) |> deliverOnMainQueue).start(next: { [weak music] _ in
            music?.library.playlistsChanged()
            music?.notice(PlumaMusicTexts.text("CoverChanged"))
        }, error: { [weak music] _ in
            music?.notice(PlumaMusicTexts.text("ActionFailed"))
        })
    }

    private func delete(_ playlist: PlumaMusicPlaylist) {
        let music = self.music
        _ = (music.requests.deletePlaylist(playlist) |> deliverOnMainQueue).start(error: { [weak music] _ in
            music?.notice(PlumaMusicTexts.text("ActionFailed"))
        }, completed: { [weak music] in
            guard let music else {
                return
            }
            music.library.playlistsChanged()
            if let context = music.account {
                PlumaMusicScreens.closePage(.playlist(playlist), context: context)
            }
        })
    }
}

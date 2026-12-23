import Foundation
import SwiftSignalKit
import TelegramCore

enum PlumaMusicLoad<Value: Equatable>: Equatable {
    case loading
    case ready(Value)
    case failed(PlumaMusicError)

    var value: Value? {
        if case let .ready(value) = self {
            return value
        }
        return nil
    }
}

/// The home screen. It is kept while the account is open, so the section opens on what it showed, and asks the server
/// whether that is still so.
final class PlumaMusicHomeStore {
    private let promise = ValuePromise<PlumaMusicLoad<PlumaMusicHomeLayout>>(.loading, ignoreRepeated: true)
    private(set) var state: PlumaMusicLoad<PlumaMusicHomeLayout> = .loading {
        didSet {
            promise.set(state)
        }
    }
    var value: Signal<PlumaMusicLoad<PlumaMusicHomeLayout>, NoError> {
        return promise.get()
    }

    private let requests: PlumaMusicRequests
    private var hash: Int64 = 0
    private var loadTime: Double?
    private let disposable = MetaDisposable()

    /// The server renews its lists once a day and "recently played" with every track.
    private static let refreshInterval: Double = 60

    init(requests: PlumaMusicRequests) {
        self.requests = requests
    }

    deinit {
        disposable.dispose()
    }

    func refreshIfNeeded() {
        if let loadTime, CFAbsoluteTimeGetCurrent() - loadTime < PlumaMusicHomeStore.refreshInterval {
            return
        }
        refresh()
    }

    func refresh() {
        if state.value == nil {
            state = .loading
        }
        disposable.set((requests.home(hash: hash) |> deliverOnMainQueue).start(next: { [weak self] home in
            guard let self else {
                return
            }
            self.loadTime = CFAbsoluteTimeGetCurrent()
            if let home {
                self.hash = home.hash
                self.state = .ready(PlumaMusicHomeLayout(sections: home.sections))
            }
        }, error: { [weak self] error in
            // What is on the screen stays when only the refresh has failed.
            if let self, self.state.value == nil {
                self.state = .failed(error)
            }
        }))
    }
}

/// A list that is read by pages: a part of the library, a chart, the history, one kind of a search.
final class PlumaMusicList {
    struct Items: Equatable {
        var count: Int32 = 0
        var tracks: [PlumaMusicTrack] = []
        var albums: [PlumaMusicAlbum] = []
        var artists: [PlumaMusicArtist] = []
        var playlists: [PlumaMusicPlaylist] = []
        var hasMore = false

        /// A list that changed between two pages gives an item twice; it is shown once.
        mutating func append(_ page: PlumaMusicItems) {
            func add<T>(_ list: inout [T], _ new: [T], _ id: (T) -> Int64) {
                var seen = Set(list.map(id))
                list.append(contentsOf: new.filter { seen.insert(id($0)).inserted })
            }
            count = page.count
            add(&tracks, page.tracks, { $0.id })
            add(&albums, page.albums, { $0.id })
            add(&artists, page.artists, { $0.id })
            add(&playlists, page.playlists, { $0.id })
            hasMore = page.nextOffset != nil
        }
    }

    typealias Fetch = (_ offset: String) -> Signal<PlumaMusicItems, PlumaMusicError>

    static let pageSize: Int32 = 100

    private let promise = ValuePromise<PlumaMusicLoad<Items>>(.loading, ignoreRepeated: true)
    private(set) var state: PlumaMusicLoad<Items> = .loading {
        didSet {
            promise.set(state)
        }
    }
    var value: Signal<PlumaMusicLoad<Items>, NoError> {
        return promise.get()
    }

    private let fetch: Fetch
    private var nextOffset: String?
    private var isLoadingMore = false
    private let disposable = MetaDisposable()
    private let moreDisposable = MetaDisposable()
    private var changedDisposable: Disposable?

    /// `initial`: what this Mac has, shown until the server answers. `changed`: when it comes, the list is read again.
    init(initial: [PlumaMusicTrack] = [], changed: Signal<Void, NoError>? = nil, fetch: @escaping Fetch) {
        self.fetch = fetch
        if !initial.isEmpty {
            state = .ready(Items(count: Int32(initial.count), tracks: initial))
            promise.set(state)
        }
        reload()
        if let changed {
            changedDisposable = (changed |> deliverOnMainQueue).start(next: { [weak self] _ in
                self?.reload()
            })
        }
    }

    deinit {
        disposable.dispose()
        moreDisposable.dispose()
        changedDisposable?.dispose()
    }

    func reload() {
        if state.value == nil {
            state = .loading
        }
        disposable.set((fetch("") |> deliverOnMainQueue).start(next: { [weak self] page in
            guard let self else {
                return
            }
            self.moreDisposable.set(nil)
            self.isLoadingMore = false
            var items = Items()
            items.append(page)
            self.nextOffset = page.nextOffset
            self.state = .ready(items)
        }, error: { [weak self] error in
            if let self, self.state.value == nil {
                self.state = .failed(error)
            }
        }))
    }

    /// The next page, once the end of the list is near.
    func loadMore() {
        guard !isLoadingMore, let nextOffset, state.value != nil else {
            return
        }
        isLoadingMore = true
        moreDisposable.set((fetch(nextOffset) |> deliverOnMainQueue).start(next: { [weak self] page in
            guard let self, case var .ready(items) = self.state else {
                return
            }
            items.append(page)
            if page.nextOffset == nextOffset {
                items.hasMore = false
            }
            self.nextOffset = page.nextOffset == nextOffset ? nil : page.nextOffset
            self.isLoadingMore = false
            self.state = .ready(items)
        }, error: { [weak self] _ in
            // The end of the list is reached again by scrolling, which asks again.
            self?.isLoadingMore = false
        }))
    }

    /// The tracks of the pages that are not read yet, for a queue.
    var restOfTracks: Signal<[PlumaMusicTrack], NoError>? {
        return nextOffset.map { plumaMusicPages(offset: $0, fetch: fetch) |> map { $0.tracks } }
    }
}

/// Every page from `offset` on. A page that fails ends them: a queue has what was read.
func plumaMusicPages(offset: String, fetch: @escaping PlumaMusicList.Fetch) -> Signal<PlumaMusicItems, NoError> {
    return fetch(offset)
    |> map(Optional.init)
    |> `catch` { _ -> Signal<PlumaMusicItems?, NoError> in
        return .single(nil)
    }
    |> mapToSignal { page -> Signal<PlumaMusicItems, NoError> in
        guard let page else {
            return .complete()
        }
        guard let next = page.nextOffset, next != offset else {
            return .single(page)
        }
        return .single(page) |> then(plumaMusicPages(offset: next, fetch: fetch))
    }
}

/// Every liked track. A page that fails fails them all: a list that is downloaded as a whole has to be whole.
func plumaMusicWholeLiked(requests: PlumaMusicRequests) -> Signal<[PlumaMusicTrack], PlumaMusicError> {
    func page(offset: String, loaded: [PlumaMusicTrack]) -> Signal<[PlumaMusicTrack], PlumaMusicError> {
        return requests.library(filter: .tracks, offset: offset, limit: PlumaMusicList.pageSize, hash: 0)
        |> mapToSignal { items -> Signal<[PlumaMusicTrack], PlumaMusicError> in
            guard let items else {
                return .fail(.unavailable)
            }
            let tracks = loaded + items.tracks
            guard let next = items.nextOffset, !next.isEmpty, next != offset else {
                return .single(tracks)
            }
            return page(offset: next, loaded: tracks)
        }
    }
    return page(offset: "", loaded: [])
}

/// Every track of a playlist, for the screens that show, order and play the whole of it.
func plumaMusicWholePlaylist(requests: PlumaMusicRequests, id: Int64, accessHash: Int64) -> Signal<PlumaMusicPlaylistFull, PlumaMusicError> {
    func page(_ loaded: PlumaMusicPlaylistFull?) -> Signal<PlumaMusicPlaylistFull, PlumaMusicError> {
        return requests.playlist(id: id, accessHash: accessHash, offset: Int32(loaded?.tracks.count ?? 0), limit: PlumaMusicList.pageSize, hash: 0)
        |> mapToSignal { result -> Signal<PlumaMusicPlaylistFull, PlumaMusicError> in
            guard let result else {
                return .fail(.unavailable)
            }
            let tracks = (loaded?.tracks ?? []) + result.tracks
            let full = PlumaMusicPlaylistFull(playlist: result.playlist, count: result.count, tracks: tracks, owner: result.owner, hash: result.hash)
            if result.tracks.isEmpty || tracks.count >= Int(result.count) {
                return .single(full)
            }
            return page(full)
        }
    }
    return page(nil)
}

/// One answer: an album, an artist, a playlist.
final class PlumaMusicValue<Value: Equatable> {
    private let promise = ValuePromise<PlumaMusicLoad<Value>>(.loading, ignoreRepeated: true)
    private(set) var state: PlumaMusicLoad<Value> = .loading {
        didSet {
            promise.set(state)
        }
    }
    var value: Signal<PlumaMusicLoad<Value>, NoError> {
        return promise.get()
    }

    private let fetch: () -> Signal<Value, PlumaMusicError>
    private let disposable = MetaDisposable()
    private var changedDisposable: Disposable?

    init(changed: Signal<Void, NoError>? = nil, fetch: @escaping () -> Signal<Value, PlumaMusicError>) {
        self.fetch = fetch
        reload()
        if let changed {
            changedDisposable = (changed |> deliverOnMainQueue).start(next: { [weak self] _ in
                self?.reload()
            })
        }
    }

    deinit {
        disposable.dispose()
        changedDisposable?.dispose()
    }

    func reload() {
        if state.value == nil {
            state = .loading
        }
        disposable.set((fetch() |> deliverOnMainQueue).start(next: { [weak self] value in
            self?.state = .ready(value)
        }, error: { [weak self] error in
            // A playlist deleted on another device is gone from this screen too; any other failure keeps what is shown.
            if let self, self.state.value == nil || error == .notFound {
                self.state = .failed(error)
            }
        }))
    }
}

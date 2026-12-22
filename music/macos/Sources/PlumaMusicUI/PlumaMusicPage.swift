import SwiftSignalKit
import TelegramCore

/// A page of the section in the column on the right, or an item one stands for.
enum PlumaMusicPage: Equatable {
    case album(PlumaMusicAlbum)
    /// An album known by its id alone, from a track.
    case albumOfTrack(id: Int64, title: String)
    case artist(id: Int64, name: String)
    case playlist(PlumaMusicPlaylist)
    case mix(PlumaMusicHomeLayout.Mix, colors: [UInt32])
    case chart(PlumaMusicChart, kind: String)
    case libraryTracks
    case libraryAlbums
    case libraryArtists
    case libraryPlaylists
    case history

    var title: String {
        switch self {
        case let .album(album):
            return album.title
        case let .albumOfTrack(_, title):
            return title
        case let .artist(_, name):
            return name
        case let .playlist(playlist):
            return playlist.title
        case let .mix(mix, _):
            return PlumaMusicTexts.home(kind: mix.kind) ?? ""
        case let .chart(_, kind):
            return PlumaMusicTexts.home(kind: kind) ?? ""
        case .libraryTracks:
            return PlumaMusicTexts.text("Tracks")
        case .libraryAlbums:
            return PlumaMusicTexts.text("Albums")
        case .libraryArtists:
            return PlumaMusicTexts.text("Artists")
        case .libraryPlaylists:
            return PlumaMusicTexts.text("Playlists")
        case .history:
            return PlumaMusicTexts.text("History")
        }
    }

    /// Two pages of one item are one page, whatever else is known of it.
    func isSame(_ other: PlumaMusicPage) -> Bool {
        return key == other.key
    }

    /// The name of the item in the documents (PlumaMusicLibraries.swift).
    var key: String {
        switch self {
        case let .album(album):
            return "album:\(album.id)"
        case let .albumOfTrack(id, _):
            return "album:\(id)"
        case let .artist(id, _):
            return "artist:\(id)"
        case let .playlist(playlist):
            return "playlist:\(playlist.id)"
        case let .mix(mix, _):
            return "mix:" + mix.kind
        case let .chart(_, kind):
            return "chart:" + kind
        case .libraryTracks:
            return "library:tracks"
        case .libraryAlbums:
            return "library:albums"
        case .libraryArtists:
            return "library:artists"
        case .libraryPlaylists:
            return "library:playlists"
        case .history:
            return "library:history"
        }
    }
}

/// What a page has read of the server.
enum PlumaMusicPageContent {
    case album(PlumaMusicValue<PlumaMusicAlbumFull>)
    case artist(PlumaMusicValue<PlumaMusicArtistFull>)
    case playlist(PlumaMusicValue<PlumaMusicPlaylistFull>)
    case list(PlumaMusicList)
    case tracks([PlumaMusicTrack])

    init(_ page: PlumaMusicPage, music: PlumaMusicContext) {
        let requests = music.requests
        func library(_ filter: PlumaMusicFilter) -> PlumaMusicPageContent {
            return .list(PlumaMusicList(changed: music.library.changed, fetch: { offset in
                plumaMusicLibrary(requests: requests, filter: filter, offset: offset, limit: PlumaMusicList.pageSize)
            }))
        }
        switch page {
        case let .album(album):
            self = .album(PlumaMusicValue(fetch: { requests.album(id: album.id) }))
        case let .albumOfTrack(id, _):
            self = .album(PlumaMusicValue(fetch: { requests.album(id: id) }))
        case let .artist(id, _):
            self = .artist(PlumaMusicValue(fetch: { requests.artist(id: id) }))
        case let .playlist(playlist):
            self = .playlist(PlumaMusicValue(changed: music.library.changed, fetch: {
                plumaMusicWholePlaylist(requests: requests, id: playlist.id, accessHash: playlist.accessHash)
            }))
        case let .mix(mix, _):
            self = .tracks(mix.tracks)
        case let .chart(chart, _):
            self = .list(PlumaMusicList(fetch: { offset in
                plumaMusicPage(requests.chart(chart, offset: offset, limit: PlumaMusicList.pageSize, hash: 0))
            }))
        case .libraryTracks:
            self = library(.tracks)
        case .libraryAlbums:
            self = library(.albums)
        case .libraryArtists:
            self = library(.artists)
        case .libraryPlaylists:
            self = library(.playlists)
        case .history:
            self = .list(PlumaMusicList(changed: music.library.changed, fetch: { offset in
                requests.history(offset: offset, limit: PlumaMusicList.pageSize)
            }))
        }
    }

    var changes: Signal<Void, NoError> {
        switch self {
        case let .album(value):
            return value.value |> map { _ in }
        case let .artist(value):
            return value.value |> map { _ in }
        case let .playlist(value):
            return value.value |> map { _ in }
        case let .list(list):
            return list.value |> map { _ in }
        case .tracks:
            return .single(Void())
        }
    }

    func reload() {
        switch self {
        case let .album(value):
            value.reload()
        case let .artist(value):
            value.reload()
        case let .playlist(value):
            value.reload()
        case let .list(list):
            list.reload()
        case .tracks:
            break
        }
    }
}

/// A page asked for without a hash always has its items.
func plumaMusicPage(_ page: Signal<PlumaMusicItems?, PlumaMusicError>) -> Signal<PlumaMusicItems, PlumaMusicError> {
    return page |> mapToSignal { items in
        return items.map { .single($0) } ?? .fail(.unavailable)
    }
}

func plumaMusicLibrary(requests: PlumaMusicRequests, filter: PlumaMusicFilter, offset: String, limit: Int32) -> Signal<PlumaMusicItems, PlumaMusicError> {
    return plumaMusicPage(requests.library(filter: filter, offset: offset, limit: limit, hash: 0))
}

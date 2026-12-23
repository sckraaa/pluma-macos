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
    /// The music kept on this Mac.
    case downloads
    /// Moving music here from other services.
    case transfer
    /// What of a list that was moved the catalog does not have.
    case transferMissing(id: Int64)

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
            return PlumaMusicTexts.text("Liked")
        case .libraryAlbums:
            return PlumaMusicTexts.text("Albums")
        case .libraryArtists:
            return PlumaMusicTexts.text("Artists")
        case .libraryPlaylists:
            return PlumaMusicTexts.text("Playlists")
        case .history:
            return PlumaMusicTexts.text("Home.Recent")
        case .downloads:
            return PlumaMusicTexts.text("Downloaded")
        case .transfer:
            return PlumaMusicTexts.text("TransferFrom")
        case .transferMissing:
            return PlumaMusicTexts.text("TransferMissing")
        }
    }

    /// The playlists the section keeps itself have a picture of their own: its colours and the name of its glyph.
    var paint: (colors: [UInt32], glyph: String)? {
        switch self {
        case .libraryTracks:
            return (PlumaMusicPalette.colors(place: 5), "heartFill")
        case .history:
            return (PlumaMusicPalette.colors(place: 2), "clock")
        case .downloads:
            return (PlumaMusicPalette.colors(place: 4), "arrowDown")
        default:
            return nil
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
        case .downloads:
            return "library:downloads"
        case .transfer:
            return "library:transfer"
        case let .transferMissing(id):
            return "missing:\(id)"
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
    case downloads(PlumaMusicOfflineStore)
    case transfer
    case names(PlumaMusicValue<[String]>)

    init(_ page: PlumaMusicPage, music: PlumaMusicContext) {
        let requests = music.requests
        func library(_ filter: PlumaMusicFilter) -> PlumaMusicPageContent {
            return .list(PlumaMusicList(changed: music.library.changed, fetch: { offset in
                plumaMusicLibrary(requests: requests, filter: filter, offset: offset, limit: PlumaMusicList.pageSize)
            }))
        }
        switch page {
        case let .album(album):
            self = .album(PlumaMusicPageContent.album(id: album.id, music: music))
        case let .albumOfTrack(id, _):
            self = .album(PlumaMusicPageContent.album(id: id, music: music))
        case let .artist(id, _):
            self = .artist(PlumaMusicValue(fetch: { requests.artist(id: id) }))
        case let .playlist(playlist):
            let offline = music.offline
            self = .playlist(PlumaMusicValue(changed: music.library.changed, fetch: {
                plumaMusicWholePlaylist(requests: requests, id: playlist.id, accessHash: playlist.accessHash)
                |> afterNext { full in
                    // What is kept follows the playlist: its new tracks are downloaded.
                    offline.update(.playlist(full.playlist), tracks: full.tracks)
                }
                |> `catch` { error -> Signal<PlumaMusicPlaylistFull, PlumaMusicError> in
                    guard error == .unavailable, let kept = offline.current.collection(id: .playlist(playlist.id)), case let .playlist(playlist) = kept.content else {
                        return .fail(error)
                    }
                    let tracks = kept.trackIds.compactMap { offline.track(id: $0) }
                    return .single(PlumaMusicPlaylistFull(playlist: playlist, count: Int32(tracks.count), tracks: tracks, owner: nil, hash: 0))
                }
            }))
        case let .mix(mix, _):
            self = .tracks(mix.tracks)
        case let .chart(chart, _):
            self = .list(PlumaMusicList(fetch: { offset in
                plumaMusicPage(requests.chart(chart, offset: offset, limit: PlumaMusicList.pageSize, hash: 0))
            }))
        case .libraryTracks:
            let offline = music.offline
            let kept = offline.current.collection(id: .liked)?.trackIds.compactMap { offline.track(id: $0) } ?? []
            self = .list(PlumaMusicList(initial: kept, changed: music.library.changed, fetch: { [weak music] offset in
                plumaMusicLibrary(requests: requests, filter: .tracks, offset: offset, limit: PlumaMusicList.pageSize)
                |> deliverOnMainQueue
                |> afterNext { page in
                    if offset.isEmpty {
                        music?.updateLikedDownload(page: page.tracks)
                    }
                }
            }))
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
        case .downloads:
            self = .downloads(music.offline)
        case .transfer:
            self = .transfer
        case let .transferMissing(id):
            self = .names(PlumaMusicValue(fetch: { requests.transferMissing(id: id) }))
        }
    }

    /// An album; without the server, the one kept on this Mac.
    private static func album(id: Int64, music: PlumaMusicContext) -> PlumaMusicValue<PlumaMusicAlbumFull> {
        let requests = music.requests
        let offline = music.offline
        return PlumaMusicValue(fetch: {
            requests.album(id: id)
            |> afterNext { full in
                offline.update(.album(full.album), tracks: full.tracks)
            }
            |> `catch` { error -> Signal<PlumaMusicAlbumFull, PlumaMusicError> in
                guard error == .unavailable, let kept = offline.current.collection(id: .album(id)), case let .album(album) = kept.content else {
                    return .fail(error)
                }
                return .single(PlumaMusicAlbumFull(album: album, tracks: kept.trackIds.compactMap { offline.track(id: $0) }))
            }
        })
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
        case .tracks, .transfer:
            return .single(Void())
        case let .names(value):
            return value.value |> map { _ in }
        case let .downloads(offline):
            // How far the downloads are is another source's: the page changes with what there is.
            return offline.state |> map { $0.tracks.map(\.track.id) + $0.collections.map(\.date).map(Int64.init) + [$0.size] } |> distinctUntilChanged |> map { _ in }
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
        case let .names(value):
            value.reload()
        case .tracks, .downloads, .transfer:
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

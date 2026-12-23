import AudioPlayerCore
import LoomCore
import SwiftSignalKit
import TelegramCore

/// What a screen has shown so far, by the keys its document names it with, and the records the document draws.
final class PlumaMusicItemStore {
    struct TrackList {
        let tracks: [PlumaMusicTrack]
        let more: Signal<[PlumaMusicTrack], NoError>?
    }

    private let coverName: (TelegramMediaImage?, PlumaMusicCoverSize) -> String
    private var tracks: [Int64: PlumaMusicTrack] = [:]
    private var pages: [String: PlumaMusicPage] = [:]
    private var lists: [String: TrackList] = [:]

    init(coverName: @escaping (TelegramMediaImage?, PlumaMusicCoverSize) -> String) {
        self.coverName = coverName
    }

    static func split(_ key: String) -> (kind: String, id: String) {
        let parts = key.split(separator: ":", maxSplits: 1)
        return parts.count == 2 ? (String(parts[0]), String(parts[1])) : (key, "")
    }

    func track(_ key: String) -> PlumaMusicTrack? {
        let (kind, id) = PlumaMusicItemStore.split(key)
        return kind == "track" ? Int64(id).flatMap { tracks[$0] } : nil
    }

    func page(_ key: String) -> PlumaMusicPage? {
        switch key {
        case "library:tracks":
            return .libraryTracks
        case "library:albums":
            return .libraryAlbums
        case "library:artists":
            return .libraryArtists
        case "library:playlists":
            return .libraryPlaylists
        case "library:history":
            return .history
        case "library:downloads":
            return .downloads
        case "library:transfer":
            return .transfer
        default:
            return pages[key]
        }
    }

    func list(_ name: String) -> TrackList? {
        return lists[name]
    }

    func setList(_ name: String, _ tracks: [PlumaMusicTrack], more: Signal<[PlumaMusicTrack], NoError>? = nil) {
        lists[name] = TrackList(tracks: tracks, more: more)
    }

    func register(_ page: PlumaMusicPage) {
        pages[page.key] = page
    }

    /// The item of the library a key stands for; nil for what is not saved: a mix, a chart, the account's own playlist.
    func libraryItem(_ key: String) -> PlumaMusicItem? {
        if let track = track(key) {
            return .track(track.id)
        }
        switch page(key) {
        case let .album(album)?:
            return .album(album.id)
        case let .albumOfTrack(id, _)?:
            return .album(id)
        case let .artist(id, _)?:
            return .artist(id)
        case let .playlist(playlist)? where !playlist.isCreator:
            return .playlist(id: playlist.id, accessHash: playlist.accessHash)
        default:
            return nil
        }
    }

    // MARK: Records

    func record(_ track: PlumaMusicTrack, saved: PlumaMusicLibrary.Ids) -> Value {
        tracks[track.id] = track
        return .record([
            "id": .string(String(track.id)),
            "key": .string("track:\(track.id)"),
            "title": .string(track.title),
            "subtitle": .string(track.performer),
            "album": .string(track.album ?? ""),
            // The server learns the length of some recordings only when they are met again (radio).
            "duration": .string(track.duration > 0 ? plumaMusicDurationText(track.duration) : ""),
            "cover": .string(coverName(track.cover, .row)),
            "explicit": .bool(track.isExplicit),
            "unavailable": .bool(track.isUnavailable),
            "saved": .bool(saved.contains(.track(track.id)))
        ])
    }

    func records(_ tracks: [PlumaMusicTrack], saved: PlumaMusicLibrary.Ids) -> Value {
        return .list(tracks.map { record($0, saved: saved) })
    }

    /// An album or a playlist kept on this Mac.
    func record(_ content: PlumaMusicOfflineContent) -> Value {
        switch content {
        case let .album(album):
            return record(album)
        case let .playlist(playlist):
            return record(playlist)
        case .liked:
            return ownRecord(.libraryTracks)
        }
    }

    /// One of the playlists the section keeps itself.
    func ownRecord(_ page: PlumaMusicPage) -> Value {
        return .record([
            "key": .string(page.key), "title": .string(page.title), "subtitle": .string(""), "detail": .string(PlumaMusicTexts.text("Playlist")), "cover": .string(""),
            "icon": .string("playlist"), "round": .bool(false), "colors": page.paint.map { PlumaMusicItemStore.colors($0.colors) } ?? .null, "glyph": .string(page.paint?.glyph ?? "")
        ])
    }

    /// A list on its way from another service, or one that came.
    func record(_ transfer: PlumaMusicTransfer) -> Value {
        let page = transfer.playlist.map { PlumaMusicPage.playlist($0) } ?? .libraryTracks
        register(page)
        let count = max(transfer.listed, transfer.total)
        var text = PlumaMusicTexts.text("TransferMoved") + ": \(transfer.moved) / \(count)"
        if transfer.missing > 0 {
            text += " · " + PlumaMusicTexts.text("TransferMissing") + ": \(transfer.missing)"
        }
        let paint = transfer.playlist == nil ? page.paint : nil
        return .record([
            "key": .string("transfer:\(transfer.id)"),
            "title": .string(transfer.playlist?.title ?? page.title),
            "text": .string(text),
            "cover": .string(coverName(transfer.playlist?.cover, .row)),
            "colors": paint.map { PlumaMusicItemStore.colors($0.colors) } ?? .null,
            "glyph": .string(paint?.glyph ?? ""),
            "done": .bool(transfer.isDone),
            "share": .double(Double(min(transfer.moved + transfer.missing, transfer.total)) / Double(max(1, transfer.total)))
        ])
    }

    private func card(_ page: PlumaMusicPage, key: String? = nil, title: String, subtitle: String, kind: String, cover: TelegramMediaImage?, icon: String, round: Bool = false, colors: [UInt32]? = nil) -> Value {
        register(page)
        if let key {
            pages[key] = page
        }
        return .record([
            "key": .string(key ?? page.key),
            "title": .string(title),
            "subtitle": .string(subtitle),
            "detail": .string([kind, subtitle].filter { !$0.isEmpty }.joined(separator: " · ")),
            "cover": .string(coverName(cover, .card)),
            "icon": .string(icon),
            "round": .bool(round),
            "colors": colors.map(PlumaMusicItemStore.colors) ?? .null,
            "glyph": .string("")
        ])
    }

    static func colors(_ colors: [UInt32]) -> Value {
        return .list(colors.map { .string("#" + plumaMusicHex($0)) })
    }

    func record(_ album: PlumaMusicAlbum) -> Value {
        return card(.album(album), title: album.title, subtitle: album.performer, kind: PlumaMusicTexts.text("Album"), cover: album.cover, icon: "album")
    }

    func record(_ artist: PlumaMusicArtist) -> Value {
        return card(.artist(id: artist.id, name: artist.name), title: artist.name, subtitle: "", kind: PlumaMusicTexts.text("Artist"), cover: artist.photo, icon: "artist", round: true)
    }

    /// The radio of an artist: it begins to play instead of opening a page.
    func record(station artist: PlumaMusicArtist) -> Value {
        return card(.artist(id: artist.id, name: artist.name), key: "station:\(artist.id)", title: artist.name, subtitle: PlumaMusicTexts.text("Station"), kind: "", cover: artist.photo, icon: "radio")
    }

    func record(_ playlist: PlumaMusicPlaylist) -> Value {
        return card(.playlist(playlist), title: playlist.title, subtitle: "", kind: PlumaMusicTexts.text("Playlist"), cover: playlist.cover, icon: "playlist")
    }

    /// A playlist in the column of the section.
    func sidebarRecord(_ playlist: PlumaMusicPlaylist) -> Value {
        let page = PlumaMusicPage.playlist(playlist)
        register(page)
        return .record([
            "key": .string(page.key),
            "title": .string(playlist.title),
            "subtitle": .string(PlumaMusicTexts.text("Tracks") + ": " + String(playlist.tracksCount)),
            "cover": .string(coverName(playlist.cover, .row))
        ])
    }

    /// A mix has no picture of its own: it has the colours of its place in the row.
    func record(_ mix: PlumaMusicHomeLayout.Mix, colors: [UInt32]) -> Value {
        return card(.mix(mix, colors: colors), title: PlumaMusicTexts.home(kind: mix.kind) ?? "", subtitle: PlumaMusicItemStore.performers(mix.tracks), kind: "", cover: nil, icon: "note", colors: colors)
    }

    /// Who is in a mix.
    static func performers(_ tracks: [PlumaMusicTrack]) -> String {
        var seen = Set<String>()
        return tracks.map(\.performer).filter { !$0.isEmpty && seen.insert($0).inserted }.prefix(3).joined(separator: ", ")
    }

    func record(_ pick: PlumaMusicHomeLayout.Pick, colors: [UInt32], saved: PlumaMusicLibrary.Ids) -> Value {
        let page: PlumaMusicPage
        let caption: String
        let title: String
        let subtitle: String
        var covers: [String] = []
        var isSaved = false
        var canSave = false
        switch pick {
        case let .mix(mix):
            page = .mix(mix, colors: colors)
            caption = PlumaMusicTexts.text("Home.MadeForYou")
            title = PlumaMusicTexts.home(kind: mix.kind) ?? ""
            subtitle = PlumaMusicTexts.about(mix: mix.kind) ?? PlumaMusicItemStore.performers(mix.tracks)
            for track in mix.tracks where covers.count < 3 {
                let name = coverName(track.cover, .card)
                if !name.isEmpty, !covers.contains(name) {
                    covers.append(name)
                }
            }
        case let .newAlbum(album), let .recentAlbum(album):
            page = .album(album)
            if case .newAlbum = pick {
                caption = PlumaMusicTexts.text("NewRelease")
            } else {
                caption = PlumaMusicTexts.text("ListenAgain")
            }
            title = album.title
            subtitle = album.performer
            covers = [coverName(album.cover, .card)].filter { !$0.isEmpty }
            canSave = true
            isSaved = saved.contains(.album(album.id))
        }
        register(page)
        return .record([
            "key": .string(page.key),
            "caption": .string(caption),
            "title": .string(title),
            "subtitle": .string(subtitle),
            "covers": .list(covers.map { .string($0) }),
            "colors": PlumaMusicItemStore.colors(colors),
            "canSave": .bool(canSave),
            "saved": .bool(isSaved)
        ])
    }
}

func plumaMusicHex(_ color: UInt32) -> String {
    let digits = String(color & 0xffffff, radix: 16)
    return String(repeating: "0", count: 6 - digits.count) + digits
}

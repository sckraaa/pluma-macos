import AlertsUI
import AudioPlayerCore
import Foundation
import InputDataUI
import LoomNative
import ObjectiveC
import Postbox
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore

/// What the section keeps for an account while its context lives.
final class PlumaMusicContext {
    private(set) weak var account: (any AccountContextProtocol)?
    let requests: PlumaMusicRequests
    let library: PlumaMusicLibrary
    let player: PlumaMusicPlayer
    let home: PlumaMusicHomeStore
    let recentSearches: PlumaMusicRecentStore
    /// The music kept on this Mac.
    let offline: PlumaMusicOfflineStore
    /// The section in the column of the chats, while it is there (PlumaMusicWindow).
    weak var window: PlumaMusicWindow?
    weak var playerWindow: PlumaMusicPlayerWindow?
    /// The section is on for this account; known a moment after the start.
    private(set) var isEnabled: Bool
    private var enabledDisposable: Disposable?
    private var limitDisposable: Disposable?
    private let likedDisposable = MetaDisposable()
    /// The lists on their way from other services.
    private(set) lazy var transfers = PlumaMusicTransfers(music: self)
    /// nil until the store has said: what was refused before the start is no news.
    private var isLimitReached: Bool?
    /// The covers the lists named, by the ids of their photos: a document's image has a name alone.
    private let covers = Atomic<[Int64: TelegramMediaImage]>(value: [:])

    private static var associationKey: UInt8 = 0

    static func get(_ context: any AccountContextProtocol) -> PlumaMusicContext {
        assert(Queue.mainQueue().isCurrent())
        if let current = objc_getAssociatedObject(context, &associationKey) as? PlumaMusicContext {
            return current
        }
        let value = PlumaMusicContext(context: context)
        objc_setAssociatedObject(context, &associationKey, value, .OBJC_ASSOCIATION_RETAIN)
        return value
    }

    private init(context: any AccountContextProtocol) {
        account = context
        requests = context.engine.plumaMusic
        library = PlumaMusicLibrary(requests: requests, updates: context.account.stateManager.plumaMusicUpdates())
        player = PlumaMusicPlayer(context: context, requests: requests)
        home = PlumaMusicHomeStore(requests: requests)
        recentSearches = PlumaMusicRecentStore(accountPeerId: context.peerId)
        offline = context.engine.plumaMusicOffline
        isEnabled = PlumaMusic.isEnabledAtStart(context: context)
        enabledDisposable = (PlumaMusic.isEnabled(context: context) |> deliverOnMainQueue).start(next: { [weak self] value in
            self?.isEnabled = value
        })
        limitDisposable = (offline.state |> map { $0.tracks.contains(where: { $0.status == .failed(.limit) }) } |> distinctUntilChanged |> deliverOnMainQueue).start(next: { [weak self] isReached in
            if let self {
                if isReached, self.isLimitReached == false {
                    self.notice(PlumaMusicTexts.text("DownloadLimit"))
                }
                self.isLimitReached = isReached
            }
        })
        player.trackFailed = { [weak self] _, error in
            self?.notice(PlumaMusicTexts.error(error))
        }
    }

    deinit {
        enabledDisposable?.dispose()
        limitDisposable?.dispose()
        likedDisposable.dispose()
    }

    // MARK: Covers

    func coverName(_ image: TelegramMediaImage?, size: PlumaMusicCoverSize) -> String {
        guard let image, !image.representations.isEmpty else {
            return ""
        }
        let id = image.imageId.id
        _ = covers.modify { current in
            guard current[id] != image else {
                return current
            }
            var current = current
            current[id] = image
            return current
        }
        return PlumaMusicImages.coverPrefix + size.rawValue + ":" + String(id)
    }

    /// The cover a name stands for, with the photo's size that is enough for where it is drawn.
    func cover(name: String) -> TelegramMediaImage? {
        let parts = name.dropFirst(PlumaMusicImages.coverPrefix.count).split(separator: ":")
        guard parts.count == 2, let size = PlumaMusicCoverSize(rawValue: String(parts[0])), let id = Int64(parts[1]), let image = covers.with({ $0[id] }) else {
            return nil
        }
        return plumaMusicCover(image, pixels: size.pixels)
    }

    // MARK: Notices and navigation

    func notice(_ text: String) {
        if let window = account?.window {
            showModalText(for: window, text: text)
        }
    }

    /// A notice with a way to what it is about.
    func notice(_ text: String, page: PlumaMusicPage) {
        if let window = account?.window {
            showModalText(for: window, text: text, button: PlumaMusicTexts.text("Go"), callback: { [weak self] _ in
                if let context = self?.account {
                    PlumaMusicScreens.open(page, context: context)
                }
            })
        }
    }

    // MARK: Downloads of whole lists

    /// How many tracks a list may bring without a question.
    private static let quietDownload = 50

    /// Of a kept list what was liked since it was downloaded comes too. `page` is its beginning, where the new ones are.
    func updateLikedDownload(page: [PlumaMusicTrack]) {
        guard let kept = offline.current.collection(id: .liked) else {
            return
        }
        let ids = Set(kept.trackIds)
        guard page.contains(where: { !$0.isUnavailable && !ids.contains($0.id) }) else {
            return
        }
        let offline = self.offline
        likedDisposable.set(plumaMusicWholeLiked(requests: requests).start(next: { tracks in
            offline.update(.liked, tracks: tracks)
        }))
    }

    /// Thousands of tracks are gigabytes and hours: how many there are is said before.
    func download(_ content: PlumaMusicOfflineContent, tracks: [PlumaMusicTrack]) {
        let kept = offline.current
        let missing = tracks.filter { track in
            if case .ready? = kept.status(trackId: track.id) {
                return false
            }
            return !track.isUnavailable
        }
        let offline = self.offline
        guard missing.count > PlumaMusicContext.quietDownload, let window = account?.window else {
            offline.download(content, tracks: tracks)
            return
        }
        // The average of the server's files is 219 kbit/s.
        let size = missing.reduce(0, { $0 + Int64($1.duration) }) * 219_000 / 8
        let text = PlumaMusicTexts.text("Tracks") + ": \(missing.count) · ≈ " + String.prettySized(with: size, round: true) + "\n\n" + PlumaMusicTexts.text("DownloadAllText")
        verifyAlert_button(for: window, header: PlumaMusicTexts.text("DownloadAll"), information: text, ok: PlumaMusicTexts.text("Download"), successHandler: { _ in
            offline.download(content, tracks: tracks)
        })
    }

    /// The liked tracks as a whole: downloads them, stops that keeping what has come, or deletes them from this Mac.
    func toggleLikedDownload() {
        let offline = self.offline
        switch offline.current.status(collection: .liked) {
        case .waiting?, .loading?:
            offline.stop(collection: .liked)
        case let .ready(size)?:
            guard let window = account?.window else {
                return
            }
            let count = offline.current.collection(id: .liked)?.trackIds.count ?? 0
            let text = PlumaMusicTexts.text("Tracks") + ": \(count) · " + String.prettySized(with: size, round: true)
            verifyAlert_button(for: window, header: PlumaMusicTexts.text("RemoveDownload"), information: text, ok: localizedString("Modal.Delete"), successHandler: { _ in
                offline.remove(collection: .liked)
            })
        case nil, .failed?:
            likedDisposable.set((plumaMusicWholeLiked(requests: requests) |> deliverOnMainQueue).start(next: { [weak self] tracks in
                self?.download(.liked, tracks: tracks)
            }, error: { [weak self] error in
                self?.notice(PlumaMusicTexts.error(error))
            }))
        }
    }

}

/// Where a cover is drawn: a list of a hundred rows needs no photo for a page's header.
enum PlumaMusicCoverSize: String {
    case row
    case card
    case page
    case player

    /// The side it is drawn at, on a display with two pixels a point.
    var pixels: Int32 {
        switch self {
        case .row: return 80
        case .card: return 360
        case .page: return 464
        case .player: return 960
        }
    }
}

enum PlumaMusicTexts {
    static func text(_ key: String) -> String {
        return localizedString(["Pluma", "Music", key].joined(separator: "."))
    }

    static func error(_ error: PlumaMusicError) -> String {
        switch error {
        case .trackUnavailable, .notFound:
            return text("TrackUnavailable")
        case .preparing:
            return text("PreparingLong")
        case .unavailable:
            return text("Unavailable")
        case .limitExceeded, .titleInvalid, .aboutTooLong, .transferLinkInvalid, .transferFileInvalid, .transfersTooMany:
            return text("LoadFailed")
        }
    }

    /// The title of a part of the home screen by the server's name of it (home.Kinds); nil for one this build does not
    /// know.
    static func home(kind: String) -> String? {
        let keys = [
            "mix_deeper": "MixDeeper", "mix_recall": "MixRecall", "mix_new": "MixNew", "recent": "Recent", "stations": "Stations",
            "new_albums": "NewAlbums", "artists": "Artists", "chart_cis": "ChartCis", "chart_world": "ChartWorld", "chart_pluma": "ChartPluma",
            "mix_genre_alternative": "MixGenreAlternative", "mix_genre_blues": "MixGenreBlues", "mix_genre_classical": "MixGenreClassical",
            "mix_genre_country": "MixGenreCountry", "mix_genre_electronic": "MixGenreElectronic", "mix_genre_folk": "MixGenreFolk",
            "mix_genre_hiphop": "MixGenreHiphop", "mix_genre_jazz": "MixGenreJazz", "mix_genre_latin": "MixGenreLatin",
            "mix_genre_metal": "MixGenreMetal", "mix_genre_pop": "MixGenrePop", "mix_genre_reggae": "MixGenreReggae",
            "mix_genre_rock": "MixGenreRock", "mix_genre_soul": "MixGenreSoul"
        ]
        return keys[kind].map { text("Home." + $0) }
    }

    /// What a mix is made of, for those that have a line of their own.
    static func about(mix kind: String) -> String? {
        let keys = ["mix_deeper": "MixDeeperText", "mix_recall": "MixRecallText", "mix_new": "MixNewText"]
        return keys[kind].map { text("Home." + $0) }
    }
}

/// The queries searched for lately, kept on this Mac with the account.
final class PlumaMusicRecentStore {
    private let key: String
    private let promise: ValuePromise<[String]>
    private var list: [String]

    init(accountPeerId: PeerId, defaults: UserDefaults = .standard) {
        key = "PlumaMusicRecentSearches.\(accountPeerId.toInt64())"
        self.defaults = defaults
        list = defaults.stringArray(forKey: key) ?? []
        promise = ValuePromise(list, ignoreRepeated: true)
    }

    private let defaults: UserDefaults

    var value: Signal<[String], NoError> {
        return promise.get()
    }

    func add(_ query: String) {
        set(PlumaMusicRecentSearches.adding(query, to: list))
    }

    func clear() {
        set([])
    }

    private func set(_ list: [String]) {
        self.list = list
        defaults.set(list, forKey: key)
        promise.set(list)
    }
}

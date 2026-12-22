@testable import PlumaMusicUI
import TelegramCore
import XCTest

private func track(_ id: Int64) -> PlumaMusicTrack {
    return PlumaMusicTrack(id: id, title: "Track \(id)", performer: "Performer", duration: 200, albumId: nil, album: nil, artistId: nil, cover: nil, isExplicit: false, hasClip: false, hasLyrics: false, isUnavailable: false)
}

private func album(_ id: Int64) -> PlumaMusicAlbum {
    return PlumaMusicAlbum(id: id, title: "Album \(id)", performer: "Performer", artistId: nil, year: nil, cover: nil, tracksCount: 1, duration: 200)
}

private func section(_ kind: String, tracks: [Int64] = [], albums: [Int64] = [], artists: [Int64] = []) -> PlumaMusicSection {
    return PlumaMusicSection(kind: kind, title: nil, tracks: tracks.map(track), albums: albums.map(album), artists: artists.map { PlumaMusicArtist(id: $0, name: "Artist \($0)", photo: nil) }, playlists: [])
}

final class PlumaMusicHomeLayoutTests: XCTestCase {
    func testANewListenerHasTheCharts() {
        let layout = PlumaMusicHomeLayout(sections: [section("chart_cis", tracks: [1, 2]), section("chart_world", tracks: [3])])
        XCTAssertEqual(layout.charts.map(\.chart), [.cis, .world])
        XCTAssertTrue(layout.picks.isEmpty)
        XCTAssertFalse(layout.isEmpty)
    }

    func testPicksGoInTurn() {
        let layout = PlumaMusicHomeLayout(sections: [
            section("mix_deeper", tracks: [1]), section("mix_recall", tracks: [2]), section("mix_new", tracks: [3]),
            section("recent", tracks: [4], albums: [10, 11, 12]),
            section("mix_genre_rock", tracks: [5]),
            section("stations", artists: [20]),
            section("new_albums", albums: [10, 13, 14]),
            section("artists", artists: [21])
        ])
        XCTAssertEqual(layout.picks.map(\.id), ["mix_deeper", "new_13", "recent_10", "mix_recall", "new_14", "recent_11"])
        XCTAssertEqual(layout.genreMixes.map(\.kind), ["mix_genre_rock"])
        XCTAssertEqual(layout.recentTracks.map(\.id), [4])
        XCTAssertEqual(layout.recentAlbums.map(\.id), [10, 11, 12])
        XCTAssertEqual(layout.newAlbums.map(\.id), [10, 13, 14])
        XCTAssertEqual(layout.stations.map(\.id), [20])
        XCTAssertEqual(layout.artists.map(\.id), [21])
    }

    func testAnUnknownKindAndEmptySectionsAreLeftOut() {
        XCTAssertTrue(PlumaMusicHomeLayout(sections: [section("of_a_newer_server", tracks: [1]), section("mix_deeper"), section("chart_cis")]).isEmpty)
    }

    func testNeighboursNeverShareAColour() {
        for start in -3 ..< 20 {
            for place in 0 ..< 40 {
                let colors = PlumaMusicPalette.colors(place: place, start: start)
                XCTAssertNotEqual(colors, PlumaMusicPalette.colors(place: place + 1, start: start))
                // The card under it in a grid of two columns.
                XCTAssertNotEqual(colors, PlumaMusicPalette.colors(place: place + 2, start: start))
            }
        }
    }
}

final class PlumaMusicTextTests: XCTestCase {
    func testDuration() {
        XCTAssertEqual(plumaMusicDurationText(0), "0:00")
        XCTAssertEqual(plumaMusicDurationText(187), "3:07")
        XCTAssertEqual(plumaMusicDurationText(3765), "1:02:45")
        XCTAssertEqual(plumaMusicDurationText(-5), "0:00")
    }

    func testRecentSearches() {
        XCTAssertEqual(PlumaMusicRecentSearches.adding("  ", to: ["a"]), ["a"])
        XCTAssertEqual(PlumaMusicRecentSearches.adding(" B ", to: ["a", "b"]), ["B", "a"])
        XCTAssertEqual(PlumaMusicRecentSearches.adding("x", to: (0 ..< 30).map(String.init)).count, 20)
    }

    func testTheSwitch() {
        var configuration = AppConfiguration.defaultValue
        XCTAssertFalse(plumaMusicIsOn(appConfiguration: configuration))
        configuration.data = .dictionary(["pluma_music": .bool(true)])
        XCTAssertTrue(plumaMusicIsOn(appConfiguration: configuration))
        configuration.data = .dictionary(["pluma_music": .bool(false)])
        XCTAssertFalse(plumaMusicIsOn(appConfiguration: configuration))
    }
}

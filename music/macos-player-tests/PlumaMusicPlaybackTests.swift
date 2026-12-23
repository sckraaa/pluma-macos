@testable import AudioPlayerCore
import TelegramCore
import XCTest

final class PlumaMusicMomentTests: XCTestCase {
    func testDuration() {
        XCTAssertEqual(plumaMusicDurationText(0), "0:00")
        XCTAssertEqual(plumaMusicDurationText(187), "3:07")
        XCTAssertEqual(plumaMusicDurationText(3765), "1:02:45")
        XCTAssertEqual(plumaMusicDurationText(-5), "0:00")
    }

    func testTheLineOffersThePlaceThePersonIsAt() {
        var state = PlumaMusicMoment.State(duration: 201, seconds: nil, offered: 72)
        XCTAssertNil(state.seconds)
        XCTAssertEqual(state.shown, 72)
        state.toggle()
        XCTAssertEqual(state.seconds, 72)
        state.toggle()
        XCTAssertNil(state.seconds)
        XCTAssertEqual(state.shown, 72)
    }

    func testMovingChoosesAndNeverLeavesTheTrack() {
        var state = PlumaMusicMoment.State(duration: 201, seconds: nil)
        XCTAssertTrue(state.move(to: 0.5))
        XCTAssertEqual(state.seconds, 100)
        XCTAssertFalse(state.move(to: 0.5001))
        XCTAssertTrue(state.move(to: 7.0))
        // The server takes no moment at or past the end.
        XCTAssertEqual(state.seconds, 200)
        XCTAssertEqual(state.share, 1.0)
        XCTAssertTrue(state.move(to: -1.0))
        XCTAssertEqual(state.seconds, 0)
    }

    func testAForwardedMomentIsKept() {
        let state = PlumaMusicMoment.State(duration: 100, seconds: 30, offered: 90)
        XCTAssertEqual(state.seconds, 30)
        XCTAssertEqual(state.shown, 30)
        // A record without a length still has a line.
        XCTAssertEqual(PlumaMusicMoment.State(duration: 0, seconds: 5).shown, 1)
    }
}

final class PlumaMusicPlaybackReportsTests: XCTestCase {
    private typealias Report = PlumaMusicPlaybackReports.Report
    private typealias Playback = PlumaMusicPlaybackReports.Playback

    func testStartPauseGoOnAndClose() {
        var reports = PlumaMusicPlaybackReports()
        XCTAssertEqual(reports.update(nil, now: 0.0), [])
        XCTAssertNil(reports.wakeTime)
        // Still being prepared.
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 0.0, isPlaying: false), now: 1.0), [])
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 0.5, isPlaying: true), now: 2.0), [Report(trackId: 1, position: 0, state: .playing)])
        XCTAssertEqual(reports.wakeTime, 62.0)
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 30.0, isPlaying: true), now: 32.0), [])
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 60.4, isPlaying: true), now: 62.0), [Report(trackId: 1, position: 60, state: .playing)])
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 70.0, isPlaying: false), now: 72.0), [Report(trackId: 1, position: 70, state: .paused)])
        XCTAssertNil(reports.wakeTime)
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 70.0, isPlaying: false), now: 90.0), [])
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 70.0, isPlaying: true), now: 91.0), [Report(trackId: 1, position: 70, state: .playing)])
        XCTAssertEqual(reports.update(nil, now: 95.0), [Report(trackId: 1, position: 70, state: .stopped)])
        XCTAssertEqual(reports.update(nil, now: 96.0), [])
    }

    func testTheNextTrackTakesThePlaceOfTheStop() {
        var reports = PlumaMusicPlaybackReports()
        _ = reports.update(Playback(trackId: 1, position: 0.0, isPlaying: true), now: 0.0)
        XCTAssertEqual(reports.update(Playback(trackId: 2, position: 0.0, isPlaying: false), now: 50.0), [])
        XCTAssertEqual(reports.wakeTime, 54.0)
        XCTAssertEqual(reports.update(Playback(trackId: 2, position: 0.0, isPlaying: true), now: 51.0), [Report(trackId: 2, position: 0, state: .playing)])
        XCTAssertEqual(reports.wakeTime, 111.0)
    }

    func testATrackThatIsLongInComingLetsTheOneBeforeStop() {
        var reports = PlumaMusicPlaybackReports()
        _ = reports.update(Playback(trackId: 1, position: 0.0, isPlaying: true), now: 0.0)
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 49.0, isPlaying: true), now: 49.0), [])
        XCTAssertEqual(reports.update(Playback(trackId: 2, position: 0.0, isPlaying: false), now: 50.0), [])
        XCTAssertEqual(reports.update(Playback(trackId: 2, position: 0.0, isPlaying: false), now: 54.0), [Report(trackId: 1, position: 49, state: .stopped)])
        // Closed while it was waited for: it never played, and the first has stopped already.
        XCTAssertEqual(reports.update(nil, now: 60.0), [])
    }

    func testARefusedReportIsSentAgainWithTheNewPosition() {
        var reports = PlumaMusicPlaybackReports()
        _ = reports.update(Playback(trackId: 1, position: 0.0, isPlaying: true), now: 0.0)
        reports.refused(retryAfter: 5.0, now: 0.0)
        XCTAssertEqual(reports.wakeTime, 5.0)
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 4.0, isPlaying: true), now: 4.0), [])
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 5.0, isPlaying: true), now: 5.0), [Report(trackId: 1, position: 5, state: .playing)])
        // A pause is always taken.
        reports.refused(retryAfter: 5.0, now: 5.0)
        XCTAssertEqual(reports.update(Playback(trackId: 1, position: 6.0, isPlaying: false), now: 6.0), [Report(trackId: 1, position: 6, state: .paused)])
    }
}

final class PlumaMusicPositionTests: XCTestCase {
    func testTakingOverKeepsTheSecond() {
        XCTAssertEqual(PlumaMusicPosition.takeOver(42, duration: 180), 42)
        XCTAssertEqual(PlumaMusicPosition.takeOver(42, duration: 0), 42)
        XCTAssertEqual(PlumaMusicPosition.takeOver(-1, duration: 180), 0)
        // A clip shorter than the song has no such second, and the last ones are the end.
        XCTAssertEqual(PlumaMusicPosition.takeOver(179, duration: 180), 0)
        XCTAssertEqual(PlumaMusicPosition.takeOver(200, duration: 180), 0)
    }

    func testAJumpStaysWithinTheTrack() {
        XCTAssertEqual(PlumaMusicPosition.jump(from: 60, by: 5, duration: 180), 65)
        XCTAssertEqual(PlumaMusicPosition.jump(from: 3, by: -5, duration: 180), 0)
        XCTAssertEqual(PlumaMusicPosition.jump(from: 178, by: 5, duration: 180), 179)
        XCTAssertEqual(PlumaMusicPosition.jump(from: 178, by: 5, duration: 0), 183)
    }

    func testTheShapeOfAClip() {
        XCTAssertEqual(PlumaMusicPosition.aspect(width: 0, height: 0), 16.0 / 9.0)
        XCTAssertEqual(PlumaMusicPosition.aspect(width: 1000, height: 1000), 1)
        XCTAssertEqual(PlumaMusicPosition.aspect(width: 100, height: 1000), 0.5)
        XCTAssertEqual(PlumaMusicPosition.aspect(width: 1000, height: 100), 2.4)
    }
}

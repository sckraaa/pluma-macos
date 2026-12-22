@testable import AudioPlayerCore
import TelegramCore
import XCTest

final class PlumaMusicWaitingTests: XCTestCase {
    func testPreparingIsAskedAgain() {
        var waiting = PlumaMusicWaiting(startTime: 100.0)
        XCTAssertEqual(waiting.decide(error: .preparing, now: 108.0), .retry(after: 1.0))
        XCTAssertEqual(waiting.decide(error: .preparing, now: 117.0), .retry(after: 2.0))
        XCTAssertEqual(waiting.decide(error: .limitExceeded(7), now: 118.0), .retry(after: 7.0))
        // Not for ever.
        XCTAssertEqual(waiting.decide(error: .preparing, now: 279.0), .fail(.preparing))
    }

    func testAGoneTrackIsNotAskedAgain() {
        var waiting = PlumaMusicWaiting(startTime: 0.0)
        XCTAssertEqual(waiting.decide(error: .trackUnavailable, now: 1.0), .fail(.trackUnavailable))
        XCTAssertEqual(waiting.decide(error: .notFound, now: 1.0), .fail(.notFound))
    }

    func testAnUnreachableSectionIsGivenUpSoon() {
        var waiting = PlumaMusicWaiting(startTime: 0.0)
        XCTAssertEqual(waiting.decide(error: .unavailable, now: 1.0), .retry(after: 2.0))
        XCTAssertEqual(waiting.decide(error: .unavailable, now: 3.0), .retry(after: 4.0))
        XCTAssertEqual(waiting.decide(error: .preparing, now: 8.0), .retry(after: 1.0))
        XCTAssertEqual(waiting.decide(error: .unavailable, now: 9.0), .retry(after: 2.0))
        XCTAssertEqual(waiting.decide(error: .unavailable, now: 12.0), .retry(after: 4.0))
        XCTAssertEqual(waiting.decide(error: .unavailable, now: 17.0), .fail(.unavailable))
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

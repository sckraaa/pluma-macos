import Foundation
import LoomNative
import Postbox
import SwiftSignalKit
import TelegramContext
import TelegramCore

// pluma: the moment a track is sent with (ADR 0077 of the server repository, sections 10 and 11): the line of the app's
// window "Share" and of the music picker. Moving it is heard; who plays it is the section's player (PlumaMusicUI), which
// the app's actions name.

/// The section's track the person listens to, and its place: not one that is being tried.
public struct PlumaMusicListened {
    public let track: PlumaMusicTrack
    /// In seconds.
    public let position: Double

    public init(track: PlumaMusicTrack, position: Double) {
        self.track = track
        self.position = position
    }
}

public extension AppAction where Input == (PlumaMusicTrack, Double), Output == Void {
    /// The track is heard from a place; what played before it is kept until `plumaMusicEndTrying`.
    static var plumaMusicTryMoment: Self { .init("plumaMusic.tryMoment") }
}

public extension AppAction where Input == Void, Output == Void {
    /// The track was sent, or the window closed: what played before is back at its place.
    static var plumaMusicEndTrying: Self { .init("plumaMusic.endTrying") }
}

public extension AppAction where Input == Void, Output == PlumaMusicListened? {
    static var plumaMusicListened: Self { .init("plumaMusic.listened") }
}

public extension AppAction where Input == PeerId, Output == Signal<PlumaMusicTrack?, NoError> {
    /// What a person listens to now.
    static var plumaMusicListening: Self { .init("plumaMusic.listening") }
}

public extension AppAction where Input == PlumaMusicTrack, Output == Void {
    /// Plays one track; the one that plays already is paused or goes on.
    static var plumaMusicPlay: Self { .init("plumaMusic.play") }
    /// The app's window "Share" with a track.
    static var plumaMusicSend: Self { .init("plumaMusic.send") }
}

public extension AppAction where Input == Void, Output == Void {
    /// Shows the section's full player.
    static var plumaMusicOpenPlayer: Self { .init("plumaMusic.openPlayer") }
}

/// "listening to Kino — Blood Type".
public func plumaMusicListeningText(_ track: PlumaMusicTrack) -> String {
    return localizedString("Pluma.Music.ListeningTo") + " " + [track.performer, track.title].filter { !$0.isEmpty }.joined(separator: " — ")
}

public final class PlumaMusicMoment {
    public struct State: Equatable {
        /// nil: the track goes whole.
        public private(set) var seconds: Int32?
        /// Where the line stands: at the chosen moment, or at the one it would be.
        public private(set) var shown: Int32
        /// The last second a moment may have: the server takes none past the end.
        private let maximum: Int32

        /// `offered`: where the person is in this track, when it is the one that plays.
        init(duration: Int32, seconds: Int32?, offered: Int32 = 0) {
            maximum = max(1, duration - 1)
            self.seconds = seconds
            shown = min(max(0, seconds ?? offered), maximum)
        }

        /// Where the line stands, 0 to 1.
        var share: Double {
            return Double(shown) / Double(maximum)
        }

        mutating func toggle() {
            seconds = seconds == nil ? shown : nil
        }

        /// false: the line is where it was.
        mutating func move(to share: Double) -> Bool {
            let value = Int32((min(1, max(0, share)) * Double(maximum)).rounded())
            if seconds == value {
                return false
            }
            seconds = value
            shown = value
            return true
        }
    }

    public let track: PlumaMusicTrack
    /// The moment the message being forwarded has already.
    public let initial: Int32?
    private let context: any AccountContextProtocol
    private let promise: ValuePromise<State>
    public private(set) var state: State {
        didSet {
            promise.set(state)
        }
    }

    public init(context: any AccountContextProtocol, track: PlumaMusicTrack, initial: Int32? = nil) {
        self.context = context
        self.track = track
        self.initial = initial
        let listened = AppActions.perform(.plumaMusicListened, context) ?? nil
        state = State(duration: track.duration, seconds: initial, offered: listened?.track.id == track.id ? Int32(listened?.position ?? 0) : 0)
        promise = ValuePromise(state, ignoreRepeated: true)
    }

    public var value: Signal<State, NoError> {
        return promise.get()
    }

    /// Where the line stands, 0 to 1.
    public var share: Double {
        return state.share
    }

    public func toggle() {
        state.toggle()
    }

    /// The person moves the line: the moment is chosen, and the track is heard from there.
    public func move(to share: Double) {
        var state = self.state
        if state.move(to: share) {
            self.state = state
            AppActions.perform(.plumaMusicTryMoment, context, (track, Double(state.shown)))
        }
    }

    public func finish() {
        AppActions.perform(.plumaMusicEndTrying, context)
    }

    public var isChanged: Bool {
        return state.seconds != initial
    }

    public var media: TelegramMediaPlumaTrack {
        return TelegramMediaPlumaTrack(track: track, startTimestamp: state.seconds)
    }
}

/// "3:07", "1:02:45".
public func plumaMusicDurationText(_ seconds: Int32) -> String {
    let seconds = max(0, Int(seconds))
    let (hours, minutes, rest) = (seconds / 3600, seconds / 60 % 60, seconds % 60)
    if hours > 0 {
        return String(format: "%d:%02d:%02d", hours, minutes, rest)
    }
    return String(format: "%d:%02d", minutes, rest)
}

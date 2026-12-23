import Foundation
import Postbox
import SwiftSignalKit
import TelegramCore
import TelegramMedia

// pluma: the clip of a track in the place of its sound, in the app's own player (task 158 of the server repository). The
// player plays the video instead of the document of the item; whoever shows the player puts the picture where the cover
// is. A clip is of one item: the next one plays its sound again.

/// The rules of the places in a track.
public enum PlumaMusicPosition {
    /// Where a clip starts that takes over at this second of the song, or the song from its clip, or a track that is gone
    /// on with: at the same second, or at the beginning where there is no such second.
    public static func takeOver(_ position: Double, duration: Double) -> Double {
        return duration > 0 && position >= duration - 2 ? 0 : max(0, position)
    }

    /// Where a jump of some seconds leads, within the track; one over the end stops just before it.
    public static func jump(from position: Double, by seconds: Double, duration: Double) -> Double {
        let target = position + seconds
        return max(0, duration > 0 ? min(target, max(0, duration - 1)) : target)
    }

    /// The shape of a clip's picture, within what a player has room for.
    public static func aspect(width: Double, height: Double) -> Double {
        guard width > 0, height > 0 else {
            return 16.0 / 9.0
        }
        return max(0.5, min(2.4, width / height))
    }
}

public final class PlumaMusicClip {
    let messageId: MessageId
    public let file: TelegramMediaFile
    /// The picture, for one place at a time. The sound goes on when nobody shows it.
    public let view = MediaPlayerView()
    private let readyPromise = ValuePromise<Bool>(false, ignoreRepeated: true)

    init(messageId: MessageId, file: TelegramMediaFile) {
        self.messageId = messageId
        self.file = file
        view.hasSentFramesToDisplay = { [weak self] in
            self?.readyPromise.set(true)
        }
    }

    /// The first frame is there.
    public var isReady: Signal<Bool, NoError> {
        return readyPromise.get()
    }

    public var aspect: Double {
        let size = file.dimensions?.size ?? .zero
        return PlumaMusicPosition.aspect(width: Double(size.width), height: Double(size.height))
    }

    var reference: MediaResourceReference {
        return FileMediaReference.standalone(media: file).resourceReference(file.resource)
    }

    func attach(_ player: MediaPlayer) {
        player.attachPlayerView(view)
    }
}

public extension APController {
    /// The clip that plays instead of the sound of the current item.
    var plumaCurrentClip: PlumaMusicClip? {
        return plumaClip.flatMap { $0.messageId == currentSong?.entry.index.id ? $0 : nil }
    }

    /// Goes on with the clip of the current track from the second the song is at.
    func plumaWatch(_ file: TelegramMediaFile) {
        guard let song = currentSong, state.status != .stopped else {
            return
        }
        let position = currentTime
        let isPlaying = state.status == .playing
        plumaClip = PlumaMusicClip(messageId: song.entry.index.id, file: file)
        // An item keeps the longest length it was told: the song and its clip have lengths of their own.
        song.status = song.status.withUpdatedDuration(0)
        plumaResume(at: PlumaMusicPosition.takeOver(position, duration: file.duration ?? 0), isPlaying: isPlaying)
    }

    /// Back to the sound of the track, at the same second.
    func plumaStopWatching() {
        guard plumaCurrentClip != nil else {
            plumaClip = nil
            return
        }
        let position = currentTime
        let isPlaying = state.status == .playing
        plumaClip = nil
        if let song = currentSong {
            song.status = song.status.withUpdatedDuration(0)
        }
        let duration = Double((self as? PlumaMusicTrackPlayer)?.currentTrack?.duration ?? 0)
        plumaResume(at: PlumaMusicPosition.takeOver(position, duration: duration), isPlaying: isPlaying)
    }
}

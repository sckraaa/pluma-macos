import AudioPlayerCore
import Cocoa
import LoomCore
import LoomNative
import LoomUI

/// The picture of a clip in the player's document: Media("plumaClip:…"). The clip outlives it, and its sound goes on
/// when the player is closed.
final class PlumaMusicClipView: NSView, LoomNativeControl {
    static let prefix = "plumaClip:"

    private let clip: PlumaMusicClip

    static func make(_ element: Element, clip: PlumaMusicClip?) -> LoomNativeControl? {
        guard element.style.image.hasPrefix(prefix), let clip else {
            return nil
        }
        return PlumaMusicClipView(clip: clip)
    }

    private init(clip: PlumaMusicClip) {
        self.clip = clip
        super.init(frame: .zero)
        wantsLayer = true
        autoresizesSubviews = false
        layer?.masksToBounds = true
        layer?.cornerRadius = 14
        layer?.backgroundColor = NSColor.black.cgColor
        addSubview(clip.view)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    var view: NSView {
        return self
    }

    override var isFlipped: Bool {
        return true
    }

    /// The document has the clicks.
    override func hitTest(_ point: NSPoint) -> NSView? {
        return nil
    }

    override func setFrameSize(_ newSize: NSSize) {
        super.setFrameSize(newSize)
        clip.view.frame = bounds
    }

    func update(_ element: Element, theme: LoomTheme, animated: Bool) {}
}

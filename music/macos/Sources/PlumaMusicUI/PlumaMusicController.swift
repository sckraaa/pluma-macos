import Cocoa
import InputDataUI
import LoomCore
import LoomUI
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramUtils

/// The tab of the section, in the place upstream gives News. In a window of two columns the section takes the whole of it
/// (PlumaMusicWindow) and this column has only what is seen for a moment while it opens; a window of one column has the
/// home screen, the library and the search here, and the pages over them (PlumaMusicScreens).
public final class PlumaMusicController<Context: AccountContextProtocol>: TelegramGenericViewController<View, Context> {
    private var screen: PlumaMusicScreen?
    private var home: LoomScreenController?
    private weak var musicWindow: PlumaMusicWindow?
    /// Whether the app's window has two columns.
    private var isWide = false
    private var isShown = false

    /// Goes back to the chats.
    public var leave: (() -> Void)?

    public override var wantsContainerGlass: Bool {
        return false
    }

    public override var containerCornerRadius: CGFloat {
        return 0
    }

    public override init(_ context: Context) {
        super.init(context)
        self.bar = .init(height: 0)
        self.insets = NSEdgeInsets()
    }

    private static var contentCornerRadius: Double {
        if #available(macOS 26.0, *) {
            return 20
        }
        return 8
    }

    public override func viewDidLoad() {
        super.viewDidLoad()
        genericView.autoresizesSubviews = true
        readyOnce()
    }

    private func loadHome() {
        guard home == nil, let environment = (context as? LoomUIContextProviding)?.loomUI else {
            return
        }
        let screen = PlumaMusicScreen(context: context)
        let state: [String: Value] = ["radius": .double(Self.contentCornerRadius), "bottomInset": .double(Double(containerContentInsets.bottom))]
        guard let home = LoomScreens.make(.bundled(id: "pluma.music.main", bundle: .module), environment: environment, account: context, state: state, libraries: screen.libraries(), images: screen.images) as? LoomScreenController else {
            return
        }
        self.screen = screen
        home.isEmbeddedPage = true
        home.loadViewIfNeeded(genericView.bounds)
        home.view.frame = genericView.bounds
        home.view.autoresizingMask = [.width, .height]
        genericView.addSubview(home.view)
        self.home = home
    }

    /// The window has got two columns, or one is left of them.
    public func setWide(_ value: Bool) {
        guard isWide != value else {
            return
        }
        isWide = value
        if isShown {
            showParts()
        }
    }

    private func showParts() {
        if isWide {
            musicWindow = PlumaMusicWindow.open(context: context, closed: { [weak self] in
                self?.leave?()
            })
        }
        if isWide, musicWindow != nil {
            home?.view.removeFromSuperview()
            home = nil
            screen = nil
        } else {
            closeWindow(animated: false)
            loadHome()
            screen?.music.home.refreshIfNeeded()
        }
    }

    private func closeWindow(animated: Bool) {
        if let musicWindow {
            PlumaMusicContext.get(context).window = nil
            musicWindow.remove(animated: animated)
        }
        musicWindow = nil
    }

    /// Something opens in the column of the chats: a chat, a profile. The section and its full
    /// player give way to it.
    public func rootWillChange() {
        PlumaMusicPlayerWindow.closeCurrent(context: context)
        PlumaMusicContext.get(context).window?.closeOverChats(animated: true)
        if musicWindow != nil {
            leave?()
        }
    }

    public override func updateContainerContentInsets(_ insets: NSEdgeInsets, transition: ContainedViewLayoutTransition) {
        super.updateContainerContentInsets(insets, transition: transition)
        if isLoaded() {
            _ = home?.handle("insets", [.double(Double(insets.bottom))])
        }
    }

    public override func escapeKeyAction() -> KeyHandlerResult {
        guard let home else {
            return .rejected
        }
        let state = home.currentState
        if state["searchFocused"]?.isTruthy == true || !(state["query"]?.text ?? "").isEmpty {
            return home.handle("cancelSearch") ? .invoked : .rejected
        }
        return .rejected
    }

    public override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        isShown = true
        showParts()
        context.window.set(handler: { [weak self] _ in
            return self?.escapeKeyAction() ?? .invokeNext
        }, with: self, for: .Escape, priority: .low)
    }

    public override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        isShown = false
        closeWindow(animated: true)
        context.window.removeAllHandlers(for: self)
    }

    public override func focusSearch(animated: Bool, text: String? = nil) {
        if let musicWindow {
            musicWindow.focusSearch(text)
        } else {
            _ = home?.handle("focusSearch", [text.map { .string($0) } ?? .null])
        }
    }

    public override func scrollup(force: Bool = false) {
        super.scrollup(force: force)
        if let musicWindow {
            musicWindow.scrollup()
        } else {
            _ = home?.handle("toTop", [])
        }
    }
}

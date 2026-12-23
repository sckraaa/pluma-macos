import Cocoa
import InputDataUI
import LoomCore
import LoomUI
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramUtils

/// The tab of the section, in the place upstream gives News. In a window of two columns this one has the search, the
/// sections and the playlists, and what is chosen here is shown in the column of the chats (PlumaMusicWindow); a window of
/// one column has the home screen, the library and the search here, and the pages over them (PlumaMusicScreens).
public final class PlumaMusicController<Context: AccountContextProtocol>: TelegramGenericViewController<View, Context> {
    private var screen: PlumaMusicScreen?
    private var home: LoomScreenController?
    private var sections: LoomScreenController?
    /// Kept while another tab is chosen: the section is found as it was left.
    private var musicWindow: PlumaMusicWindow?
    /// Whether the app's window has two columns.
    private var isWide = false
    private var isShown = false

    /// The page of the settings is being closed, as another tab was chosen: the chat under it is not opened anew.
    public var isRootReturning = false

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

    private func load(_ id: String, screen: PlumaMusicScreen, state: [String: Value]) -> LoomScreenController? {
        var state = state
        state["bottomInset"] = .double(Double(containerContentInsets.bottom))
        guard let controller = PlumaMusicOverlay.screen(id, screen: screen, context: context, state: state) else {
            return nil
        }
        self.screen = screen
        controller.loadViewIfNeeded(genericView.bounds)
        controller.view.frame = genericView.bounds
        controller.view.autoresizingMask = [.width, .height]
        genericView.addSubview(controller.view)
        return controller
    }

    private func loadHome() {
        if home == nil {
            PlumaMusicContext.get(context).player.askPlace()
            home = load("pluma.music.main", screen: PlumaMusicScreen(context: context), state: ["radius": .double(Self.contentCornerRadius)])
        }
    }

    private func loadSidebar(for window: PlumaMusicWindow) {
        guard sections == nil else {
            return
        }
        let screen = PlumaMusicScreen(context: context)
        screen.sectionChosen = { [weak window] key, page in window?.open(section: key, page: page) }
        screen.querySubmitted = { [weak window] text in window?.submit(text) }
        screen.queryTyped = { [weak window] text, isFocused in window?.search(text, isFocused: isFocused) }
        sections = load("pluma.music.sidebar", screen: screen, state: ["section": .string(window.section)])
        window.sectionChanged = { [weak self] in _ = self?.sections?.handle("setSection", [.string($0)]) }
        window.queryChanged = { [weak self] in _ = self?.sections?.handle("setQuery", [.string($0)]) }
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
            home?.view.removeFromSuperview()
            home = nil
            let window = musicWindow ?? PlumaMusicWindow.make(context: context)
            musicWindow = window
            loadSidebar(for: window)
            window.attach(context: context, animated: true)
        } else {
            musicWindow?.detach(animated: false)
            musicWindow = nil
            sections?.view.removeFromSuperview()
            sections = nil
            loadHome()
            screen?.music.home.refreshIfNeeded()
        }
    }

    /// The other column begins where this one ends.
    public override func viewDidResized(_ size: NSSize) {
        super.viewDidResized(size)
        musicWindow?.needsLayout = true
    }

    /// Something opens in the column of the chats: a chat, a profile. The section and its full
    /// player give way to it.
    public func rootWillChange() {
        PlumaMusicPlayerWindow.closeCurrent(context: context)
        PlumaMusicContext.get(context).window?.closeOverChats(animated: true)
        if isShown, isWide, !isRootReturning {
            leave?()
        }
    }

    public override func updateContainerContentInsets(_ insets: NSEdgeInsets, transition: ContainedViewLayoutTransition) {
        super.updateContainerContentInsets(insets, transition: transition)
        if isLoaded() {
            _ = (home ?? sections)?.handle("insets", [.double(Double(insets.bottom))])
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

    /// The tab's bar says only this much when the window gets or loses a column, and when a chat closes in one column.
    /// What is typed is searched for. The screens are parts of this one, so the keys of the window come to them from here.
    private func searchTyped() -> KeyHandlerResult {
        guard let part = home ?? sections else {
            return .rejected
        }
        let state = part.currentState
        guard (state["searchFocused"] ?? state["typing"])?.isTruthy == true, !(state["query"]?.text ?? "").isEmpty else {
            return .rejected
        }
        return part.handle("submitQuery") ? .invoked : .rejected
    }

    public override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        guard !isShown else {
            return
        }
        isShown = true
        showParts()
        context.window.set(handler: { [weak self] _ in
            return self?.escapeKeyAction() ?? .invokeNext
        }, with: self, for: .Escape, priority: .low)
        context.window.set(handler: { [weak self] _ in
            return self?.searchTyped() ?? .rejected
        }, with: self, for: .Return, priority: .medium)
    }

    public override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        isShown = false
        musicWindow?.detach(animated: animated)
        context.window.removeAllHandlers(for: self)
    }

    public override func focusSearch(animated: Bool, text: String? = nil) {
        _ = (home ?? sections)?.handle("focusSearch", [text.map { .string($0) } ?? .null])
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

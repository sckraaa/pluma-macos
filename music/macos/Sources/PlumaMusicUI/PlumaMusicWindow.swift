import Cocoa
import InputDataUI
import LoomCore
import LoomNative
import LoomUI
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore
import TelegramTheme
import TelegramUtils

/// What lies over the columns of the app's window: the section, and its full player over everything. It is under the app's
/// modals, which come into the window later.
class PlumaMusicOverlay: View {
    private(set) weak var context: (any AccountContextProtocol)?

    required init(frame: NSRect) {
        super.init(frame: frame)
        autoresizesSubviews = true
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    /// The view that holds the columns, and the columns themselves.
    private static func columns(in window: NSWindow) -> (host: NSView, split: NSView)? {
        var level = window.contentView.map { [$0] } ?? []
        for _ in 0 ..< 6 {
            for view in level {
                if view is LoomSplitView, let host = view.superview {
                    return (host, view)
                }
            }
            level = level.flatMap(\.subviews)
        }
        return nil
    }

    func install(context: any AccountContextProtocol, above other: NSView? = nil, animated: Bool) -> Bool {
        guard let (host, split) = PlumaMusicOverlay.columns(in: context.window) else {
            return false
        }
        self.context = context
        frame = host.bounds
        autoresizingMask = [.width, .height]
        host.addSubview(self, positioned: .above, relativeTo: other ?? split)
        if animated {
            layer?.animateAlpha(from: 0, to: 1, duration: 0.2)
        }
        context.window.set(handler: { [weak self] _ in
            guard let self, self.window != nil, !hasModals(context.window) else {
                return .rejected
            }
            return self.escape() ? .invoked : .rejected
        }, with: self, for: .Escape, priority: .high)
        return true
    }

    func remove(animated: Bool) {
        context?.window.removeAllHandlers(for: self)
        // What is under it is the app's again at once; the picture fades.
        _ = window?.makeFirstResponder(nil)
        if animated, let layer {
            layer.animateAlpha(from: 1, to: 0, duration: 0.18, removeOnCompletion: false, completion: { [weak self] _ in
                self?.removeFromSuperview()
            })
        } else {
            removeFromSuperview()
        }
    }

    /// Escape goes one step back; false when there is nothing to go back from.
    func escape() -> Bool {
        return false
    }

    /// Nothing under the section gets the pointer.
    override func mouseDown(with event: NSEvent) {
        window?.performDrag(with: event)
    }

    override func scrollWheel(with event: NSEvent) {}

    static func screen(_ id: String, screen: PlumaMusicScreen, context: any AccountContextProtocol, state: [String: Value]) -> LoomScreenController? {
        guard let environment = (context as? LoomUIContextProviding)?.loomUI,
              let controller = LoomScreens.make(.bundled(id: id, bundle: .module), environment: environment, account: context, state: state, libraries: screen.libraries(), images: screen.images) as? LoomScreenController else {
            return nil
        }
        controller.isEmbeddedPage = true
        // The closures of the libraries do not keep the screen; its controller does.
        controller.hostObject("plumaMusicScreen", make: PlumaMusicScreens.Holder.init).screen = screen
        return controller
    }

    /// Room for the window's buttons at the left of a header.
    var buttonsInset: CGFloat {
        guard let window = context?.window, !window.isFullScreen else {
            return 0
        }
        return 78
    }
}

/// The section over the whole window, as wide as it is (the owner's requirement of 2026-12-22): the home screen, the
/// search and the library, the pages over them, and the player's bar along the bottom. "Back" of the first of them, or a
/// chat that opens, goes back to the chats. A window of one column shows the section in it (PlumaMusicController).
/// A page opened from a chat (a card's "Open") has the whole window too, with nothing under it but that chat.
final class PlumaMusicWindow: PlumaMusicOverlay {
    private struct Entry {
        let page: PlumaMusicPage?
        let screen: PlumaMusicScreen
        let controller: LoomScreenController
    }

    private var stack: [Entry] = []
    private var bar: LoomScreenController?
    private var barDisposable: Disposable?
    private var isBarShown = false
    private let pages = View()
    private var closed: (() -> Void)?
    /// Opened with a page from the chats, not by the tab.
    private(set) var isOverChats = false

    private static let barHeight: CGFloat = 72

    static func open(context: any AccountContextProtocol, closed: @escaping () -> Void) -> PlumaMusicWindow? {
        let music = PlumaMusicContext.get(context)
        if let current = music.window {
            if !current.isOverChats {
                return current
            }
            current.closeOverChats(animated: false)
        }
        let view = PlumaMusicWindow(frame: .zero)
        view.closed = closed
        guard view.install(context: context, animated: true) else {
            return nil
        }
        music.window = view
        view.setUp(context: context, music: music, page: nil)
        return view
    }

    /// False when the app's window has no columns to lie over.
    static func openOverChats(_ page: PlumaMusicPage, context: any AccountContextProtocol) -> Bool {
        let music = PlumaMusicContext.get(context)
        let view = PlumaMusicWindow(frame: .zero)
        view.isOverChats = true
        view.closed = { [weak view] in view?.closeOverChats(animated: true) }
        guard view.install(context: context, animated: true) else {
            return false
        }
        music.window = view
        view.setUp(context: context, music: music, page: page)
        return true
    }

    func closeOverChats(animated: Bool) {
        guard isOverChats, let context else {
            return
        }
        PlumaMusicContext.get(context).window = nil
        remove(animated: animated)
    }

    private func setUp(context: any AccountContextProtocol, music: PlumaMusicContext, page: PlumaMusicPage?) {
        backgroundColor = theme.colors.background
        addSubview(pages)
        if let page {
            open(page)
        } else {
            let root = PlumaMusicScreen(context: context)
            root.back = { [weak self] in self?.goBack() }
            if let controller = PlumaMusicOverlay.screen("pluma.music.main", screen: root, context: context, state: headerState) {
                show(Entry(page: nil, screen: root, controller: controller), animated: false)
            }
        }
        let barScreen = PlumaMusicScreen(context: context)
        if let bar = PlumaMusicOverlay.screen("pluma.music.bar", screen: barScreen, context: context, state: [:]) {
            self.bar = bar
            bar.loadViewIfNeeded(NSMakeRect(0, 0, bounds.width, PlumaMusicWindow.barHeight))
            addSubview(bar.view)
        }
        barDisposable = (music.player.changes |> deliverOnMainQueue).start(next: { [weak self, weak music] in
            let isShown = music?.player.controller.map { $0.state.status != .stopped } ?? false
            if let self, self.isBarShown != isShown {
                self.isBarShown = isShown
                self.layoutParts(animated: true)
            }
        })
        if page == nil {
            music.home.refreshIfNeeded()
        }
        layoutParts(animated: false)
    }

    deinit {
        barDisposable?.dispose()
    }

    private var headerState: [String: Value] {
        return ["wide": .bool(true), "buttons": .double(Double(buttonsInset)), "radius": .int(0), "bottomInset": .int(0)]
    }

    override func layout() {
        super.layout()
        layoutParts(animated: false)
    }

    private func layoutParts(animated: Bool) {
        let height = PlumaMusicWindow.barHeight
        let pagesFrame = NSMakeRect(0, 0, bounds.width, bounds.height - (isBarShown ? height : 0))
        let barFrame = NSMakeRect(0, isBarShown ? bounds.height - height : bounds.height, bounds.width, height)
        pages.frame = pagesFrame
        if let view = stack.last?.controller.view, view.frame != pages.bounds {
            view.frame = pages.bounds
        }
        if let bar {
            if animated {
                bar.view.animator().frame = barFrame
            } else {
                bar.view.frame = barFrame
            }
        }
    }

    // MARK: The pages

    var shownPage: PlumaMusicPage? {
        return stack.last?.page
    }

    func open(_ page: PlumaMusicPage) {
        guard let context else {
            return
        }
        if let shown = shownPage, shown.isSame(page) {
            stack.last?.controller.scrollup(force: true)
            return
        }
        let screen = PlumaMusicScreen(context: context, page: page)
        screen.back = { [weak self] in self?.goBack() }
        if let controller = PlumaMusicOverlay.screen(PlumaMusicScreens.pageId, screen: screen, context: context, state: headerState) {
            show(Entry(page: page, screen: screen, controller: controller), animated: !stack.isEmpty)
        }
    }

    /// Back to the home screen, with the tabs and the search.
    func openRoot() {
        while stack.count > 1 {
            pop(animated: stack.count == 2)
        }
    }

    func close(_ page: PlumaMusicPage) {
        if shownPage?.isSame(page) == true {
            goBack()
        }
    }

    private func show(_ entry: Entry, animated: Bool) {
        let previous = stack.last
        previous?.controller.viewWillDisappear(animated)
        stack.append(entry)
        entry.controller.loadViewIfNeeded(pages.bounds)
        entry.controller.view.frame = pages.bounds
        entry.controller.view.autoresizingMask = [.width, .height]
        entry.controller.viewWillAppear(animated)
        pages.addSubview(entry.controller.view)
        previous?.controller.view.removeFromSuperview()
        previous?.controller.viewDidDisappear(animated)
        entry.controller.viewDidAppear(animated)
        if animated {
            entry.controller.view.layer?.animateAlpha(from: 0, to: 1, duration: 0.15)
        }
    }

    private func pop(animated: Bool) {
        guard stack.count > 1, let last = stack.popLast(), let next = stack.last else {
            return
        }
        last.controller.viewWillDisappear(animated)
        next.controller.view.frame = pages.bounds
        next.controller.viewWillAppear(animated)
        pages.addSubview(next.controller.view)
        last.controller.view.removeFromSuperview()
        last.controller.viewDidDisappear(animated)
        next.controller.viewDidAppear(animated)
        if animated {
            next.controller.view.layer?.animateAlpha(from: 0, to: 1, duration: 0.15)
        }
    }

    private func goBack() {
        if stack.count > 1 {
            pop(animated: true)
        } else {
            closed?()
        }
    }

    override func escape() -> Bool {
        if stack.count == 1, let home = stack.first?.controller {
            let state = home.currentState
            if state["searchFocused"]?.isTruthy == true || !(state["query"]?.text ?? "").isEmpty {
                _ = home.handle("cancelSearch")
                return true
            }
        }
        goBack()
        return true
    }

    func focusSearch(_ text: String?) {
        openRoot()
        _ = stack.first?.controller.handle("focusSearch", [text.map { .string($0) } ?? .null])
    }

    func scrollup() {
        _ = stack.last?.controller.handle("toTop", [])
    }

    override func updateLocalizationAndTheme(theme: PresentationTheme) {
        super.updateLocalizationAndTheme(theme: theme)
        backgroundColor = theme.colors.background
        // The app tells its own controllers; these are the section's to tell.
        for entry in stack {
            entry.controller.updateLocalizationAndTheme(theme: theme)
        }
        bar?.updateLocalizationAndTheme(theme: theme)
    }
}

/// The section's full player over the whole window: over the section and over the chats alike.
final class PlumaMusicPlayerWindow: PlumaMusicOverlay {
    private var screen: LoomScreenController?
    private var disposable: Disposable?

    /// `pane`: "lyrics" or "queue" beside the cover; empty, the one that was there last.
    static func open(context: any AccountContextProtocol, pane: String = "") {
        let music = PlumaMusicContext.get(context)
        if let current = music.playerWindow {
            if !pane.isEmpty {
                _ = current.screen?.handle("showPane", [.string(pane)])
            }
            return
        }
        guard let controller = music.player.controller, controller.state.status != .stopped else {
            return
        }
        let view = PlumaMusicPlayerWindow(frame: .zero)
        guard view.install(context: context, above: music.window, animated: true) else {
            return
        }
        music.playerWindow = view
        view.setUp(context: context, music: music, pane: pane)
    }

    private func setUp(context: any AccountContextProtocol, music: PlumaMusicContext, pane: String) {
        backgroundColor = theme.colors.background
        let screen = PlumaMusicScreen(context: context)
        screen.back = { [weak self] in self?.close() }
        guard let controller = PlumaMusicOverlay.screen("pluma.music.player", screen: screen, context: context, state: ["buttons": .double(Double(buttonsInset)), "pane": .string(pane)]) else {
            return
        }
        self.screen = controller
        controller.loadViewIfNeeded(bounds)
        controller.view.frame = bounds
        controller.view.autoresizingMask = [.width, .height]
        controller.viewWillAppear(true)
        addSubview(controller.view)
        controller.viewDidAppear(true)
        disposable = (music.player.changes |> deliverOnMainQueue).start(next: { [weak self, weak music] in
            // Nothing is in the player any more.
            if music?.player.controller.map({ $0.state.status == .stopped }) ?? true {
                self?.close()
            }
        })
    }

    deinit {
        disposable?.dispose()
    }

    private func close() {
        guard superview != nil, let context else {
            return
        }
        disposable?.dispose()
        PlumaMusicContext.get(context).playerWindow = nil
        remove(animated: true)
    }

    override func escape() -> Bool {
        close()
        return true
    }

    /// A page of the section opens under the player: the player gives way.
    static func closeCurrent(context: any AccountContextProtocol) {
        PlumaMusicContext.get(context).playerWindow?.close()
    }

    override func updateLocalizationAndTheme(theme: PresentationTheme) {
        super.updateLocalizationAndTheme(theme: theme)
        backgroundColor = theme.colors.background
        screen?.updateLocalizationAndTheme(theme: theme)
    }
}

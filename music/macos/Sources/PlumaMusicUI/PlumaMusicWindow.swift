import Cocoa
import AudioPlayerCore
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

/// What lies over a part of the app's window: the section over the column of the chats, and its full player over
/// everything. It is under the app's modals, which come into the window later.
class PlumaMusicOverlay: View {
    private(set) weak var context: (any AccountContextProtocol)?
    private var isInstalled = false
    private var hostObserver: NSObjectProtocol?

    required init(frame: NSRect) {
        super.init(frame: frame)
        autoresizesSubviews = true
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    func install(context: any AccountContextProtocol, in host: NSView, above other: NSView? = nil, animated: Bool) {
        self.context = context
        isInstalled = true
        frame = host.bounds
        // The app's views place their parts themselves and leave this one as it is.
        removeHostObserver()
        host.postsFrameChangedNotifications = true
        hostObserver = NotificationCenter.default.addObserver(forName: NSView.frameDidChangeNotification, object: host, queue: nil, using: { [weak self] _ in
            if let self, let host = self.superview, self.frame != host.bounds {
                self.frame = host.bounds
                self.needsLayout = true
            }
        })
        layer?.removeAllAnimations()
        host.addSubview(self, positioned: .above, relativeTo: other)
        if animated {
            layer?.animateAlpha(from: 0, to: 1, duration: 0.2)
        }
        context.window.set(handler: { [weak self] _ in
            guard let self, self.window != nil, !hasModals(context.window) else {
                return .rejected
            }
            return self.escape() ? .invoked : .rejected
        }, with: self, for: .Escape, priority: .high)
        // The chat under it does not get what is typed.
        context.window.set(responder: { [weak self] in self }, with: self, priority: .high)
        if context.window.firstResponder is NSText {
            _ = context.window.makeFirstResponder(self)
        }
    }

    deinit {
        removeHostObserver()
    }

    private func removeHostObserver() {
        if let hostObserver {
            NotificationCenter.default.removeObserver(hostObserver)
        }
        hostObserver = nil
    }

    func remove(animated: Bool) {
        isInstalled = false
        removeHostObserver()
        context?.window.removeAllHandlers(for: self)
        context?.window.removeObserver(for: self)
        // What is under it is the app's again at once; the picture fades.
        if window?.firstResponder === self {
            _ = window?.makeFirstResponder(nil)
        }
        if animated, let layer {
            layer.animateAlpha(from: 1, to: 0, duration: 0.18, removeOnCompletion: false, completion: { [weak self] _ in
                // It may be back by now.
                if let self, !self.isInstalled {
                    self.removeFromSuperview()
                }
            })
        } else {
            removeFromSuperview()
        }
    }

    override var acceptsFirstResponder: Bool {
        return true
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

    static func screen(_ id: String, screen: PlumaMusicScreen, context: any AccountContextProtocol, state: [String: Value], media: LoomNativeControlFactory? = nil) -> LoomScreenController? {
        guard let environment = (context as? LoomUIContextProviding)?.loomUI,
              let controller = LoomScreens.make(.bundled(id: id, bundle: .module), environment: environment, account: context, state: state, libraries: screen.libraries(), media: media, images: screen.images) as? LoomScreenController else {
            return nil
        }
        controller.isEmbeddedPage = true
        // The closures of the libraries do not keep the screen; its controller does.
        controller.hostObject("plumaMusicScreen", make: PlumaMusicScreens.Holder.init).screen = screen
        return controller
    }
}

/// The section in the column of the chats, in a window of two columns (the owner's requirement of 2026-12-22): the home
/// screen, the library, the search and the pages over them, with the player floating at the bottom. What is shown is
/// chosen in the column of the section's tab (pluma.music.sidebar), which stands where the list of the chats does. The chat
/// that was open stays under it. A window of one column shows the section in it (PlumaMusicController).
/// A page opened from a chat (a card's "Open") is shown the same way, with "back" to that chat.
final class PlumaMusicWindow: PlumaMusicOverlay {
    private struct Entry {
        let page: PlumaMusicPage?
        let screen: PlumaMusicScreen
        let controller: LoomScreenController
    }

    static let homeSection = "home"
    static let librarySection = "library"

    private var stack: [Entry] = []
    private var bar: LoomScreenController?
    private var barDisposable: Disposable?
    private var isBarShown = false
    private var shownTheme: PresentationTheme?
    private let pages = View()
    /// Opened with a page from the chats, not by the tab.
    private let isOverChats: Bool
    /// What is chosen in the column: a section or a playlist; empty while something is searched for.
    private(set) var section = ""
    var sectionChanged: ((String) -> Void)?
    /// A query was chosen or cleared here, not in the column's field.
    var queryChanged: ((String) -> Void)?

    private static let barHeight: CGFloat = 62
    private static let barMargin: CGFloat = 14

    private init(isOverChats: Bool) {
        self.isOverChats = isOverChats
        super.init(frame: .zero)
    }

    required init(frame: NSRect) {
        isOverChats = false
        super.init(frame: frame)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    /// The section of the tab: it is kept while another tab is chosen, and `attach` shows it as it was left.
    static func make(context: any AccountContextProtocol) -> PlumaMusicWindow {
        let view = PlumaMusicWindow(isOverChats: false)
        view.setUp(context: context, page: nil)
        return view
    }

    static func openOverChats(_ page: PlumaMusicPage, context: any AccountContextProtocol) {
        let view = PlumaMusicWindow(isOverChats: true)
        view.setUp(context: context, page: page)
        view.attach(context: context, animated: true)
    }

    func attach(context: any AccountContextProtocol, animated: Bool) {
        let music = PlumaMusicContext.get(context)
        if let current = music.window, current !== self {
            current.closeOverChats(animated: false)
        }
        music.window = self
        install(context: context, in: context.bindings.rootNavigation().view, animated: animated)
        // The app tells of a new theme or language what is in its window; this one may have been away from it.
        if let shownTheme, shownTheme !== theme {
            updateLocalizationAndTheme(theme: theme)
        }
        _ = bar?.handle("returned", [])
        needsLayout = true
        if !isOverChats {
            music.home.refreshIfNeeded()
        }
    }

    func detach(animated: Bool) {
        guard let context else {
            return
        }
        let music = PlumaMusicContext.get(context)
        if music.window === self {
            music.window = nil
        }
        remove(animated: animated)
    }

    func closeOverChats(animated: Bool) {
        if isOverChats {
            detach(animated: animated)
        }
    }

    private func setUp(context: any AccountContextProtocol, page: PlumaMusicPage?) {
        shownTheme = theme
        backgroundColor = theme.colors.listBackground
        addSubview(pages)
        if let page {
            show(page, context: context, isSection: false)
        } else {
            let root = PlumaMusicScreen(context: context)
            root.queryChosen = { [weak self] in self?.queryChanged?($0) }
            if let controller = PlumaMusicOverlay.screen("pluma.music.main", screen: root, context: context, state: state) {
                show(Entry(page: nil, screen: root, controller: controller), animated: false)
            }
            section = PlumaMusicWindow.homeSection
        }
        PlumaMusicContext.get(context).player.askPlace()
        let barScreen = PlumaMusicScreen(context: context)
        if let bar = PlumaMusicOverlay.screen("pluma.music.bar", screen: barScreen, context: context, state: [:]) {
            self.bar = bar
            bar.loadViewIfNeeded(NSMakeRect(0, 0, 600, PlumaMusicWindow.barHeight))
            bar.view.isHidden = true
            addSubview(bar.view)
        }
        barDisposable = (PlumaMusicContext.get(context).player.changes |> deliverOnMainQueue).start(next: { [weak self, weak context] in
            guard let self, let context else {
                return
            }
            let isShown = PlumaMusicContext.get(context).player.isShown
            if self.isBarShown != isShown {
                self.isBarShown = isShown
                self.layoutParts(animated: self.window != nil)
                for entry in self.stack {
                    _ = entry.controller.handle("insets", [.double(Double(self.bottomInset))])
                }
            }
        })
    }

    deinit {
        barDisposable?.dispose()
    }

    /// Room for the floating bar at the end of the pages.
    private var bottomInset: CGFloat {
        return isBarShown ? PlumaMusicWindow.barHeight + PlumaMusicWindow.barMargin : 0
    }

    private var state: [String: Value] {
        return ["wide": .bool(true), "radius": .int(0), "bottomInset": .double(Double(bottomInset))]
    }

    override func layout() {
        super.layout()
        layoutParts(animated: false)
    }

    private func layoutParts(animated: Bool) {
        // The app's column of the chats lies under the other one too; what is seen of it is its slot.
        let navigation = context?.bindings.rootNavigation()
        let leading = navigation?.slotLeadingInset ?? 0
        let width = max(0, bounds.width - leading - (navigation?.slotTrailingInset ?? 0))
        pages.frame = NSMakeRect(leading, 0, width, bounds.height)
        if let controller = stack.last?.controller, controller.view.frame != pages.bounds {
            controller.view.frame = pages.bounds
        }
        guard let bar else {
            return
        }
        // Where the window's buttons are over this column, a header begins after them.
        let buttons = Double(navigation?.navigationBarLeftPosition ?? 0)
        for entry in stack where entry.controller.currentState["buttons"]?.asDouble != buttons {
            _ = entry.controller.handle("setButtons", [.double(buttons)])
        }
        let margin = PlumaMusicWindow.barMargin
        let height = PlumaMusicWindow.barHeight
        let barWidth = max(0, width - margin * 2)
        let shown = NSMakeRect(leading + margin, bounds.height - height - margin, barWidth, height)
        let hidden = shown.offsetBy(dx: 0, dy: height + margin)
        if animated {
            bar.view.frame = isBarShown ? hidden : shown
            bar.view.isHidden = false
            NSAnimationContext.runAnimationGroup({ animation in
                animation.duration = 0.25
                bar.view.animator().frame = isBarShown ? shown : hidden
            }, completionHandler: { [weak self] in
                if let self {
                    self.bar?.view.isHidden = !self.isBarShown
                }
            })
        } else {
            bar.view.frame = shown
            bar.view.isHidden = !isBarShown
        }
    }

    // MARK: The pages

    private var shownPage: PlumaMusicPage? {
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
        show(page, context: context, isSection: false)
    }

    /// What was chosen in the column takes the place of all that is open.
    func open(section key: String, page: PlumaMusicPage?) {
        guard let context else {
            return
        }
        if section == key, stack.count == (page == nil ? 1 : 2) {
            scrollup()
            return
        }
        clearSearch()
        openRoot()
        if let page {
            show(page, context: context, isSection: true)
        } else {
            _ = stack.first?.controller.handle("showTab", [.int(key == PlumaMusicWindow.librarySection ? 1 : 0)])
        }
        setSection(key)
    }

    private func setSection(_ value: String) {
        if section != value {
            section = value
            sectionChanged?(value)
        }
    }

    private func show(_ page: PlumaMusicPage, context: any AccountContextProtocol, isSection: Bool) {
        let screen = PlumaMusicScreen(context: context, page: page)
        screen.back = { [weak self] in self?.goBack() }
        var state = self.state
        state["back"] = .bool(!isSection)
        if let controller = PlumaMusicOverlay.screen(PlumaMusicScreens.pageId, screen: screen, context: context, state: state) {
            show(Entry(page: page, screen: screen, controller: controller), animated: !stack.isEmpty)
        }
    }

    private func openRoot() {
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
        needsLayout = true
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
            // The page chosen in the column is closed: a playlist that was deleted.
            if stack.count == 1, !section.isEmpty, section != PlumaMusicWindow.librarySection {
                _ = stack.first?.controller.handle("showTab", [.int(0)])
                setSection(PlumaMusicWindow.homeSection)
            }
        } else {
            closeOverChats(animated: true)
        }
    }

    override func escape() -> Bool {
        if stack.count == 1, let home = stack.first?.controller, !isOverChats {
            let state = home.currentState
            if state["searchFocused"]?.isTruthy == true || !(state["query"]?.text ?? "").isEmpty {
                clearSearch()
                queryChanged?("")
                setSection(state["tab"]?.asInt == 1 ? PlumaMusicWindow.librarySection : PlumaMusicWindow.homeSection)
                return true
            }
            return false
        }
        goBack()
        return true
    }

    // MARK: The search

    /// What the field of the column has, and whether it is being typed in.
    func search(_ text: String, isFocused: Bool) {
        guard let home = stack.first?.controller else {
            return
        }
        let isSearching = isFocused || !text.isEmpty
        if isFocused {
            openRoot()
        }
        _ = home.handle("setSearch", [.string(text), .bool(isFocused)])
        if isSearching {
            setSection("")
        } else if section.isEmpty, stack.count == 1 {
            setSection(home.currentState["tab"]?.asInt == 1 ? PlumaMusicWindow.librarySection : PlumaMusicWindow.homeSection)
        }
    }

    /// Return in the field of the column.
    func submit(_ text: String) {
        search(text, isFocused: true)
        _ = stack.first?.controller.handle("find", [.string(text), .bool(true)])
    }

    private func clearSearch() {
        _ = stack.first?.controller.handle("cancelSearch")
    }

    func scrollup() {
        _ = stack.last?.controller.handle("toTop", [])
    }

    override func updateLocalizationAndTheme(theme: PresentationTheme) {
        super.updateLocalizationAndTheme(theme: theme)
        shownTheme = theme
        backgroundColor = theme.colors.listBackground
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
            // What the account stopped at goes on first.
            music.player.resume()
            return
        }
        guard let (host, columns) = columns(in: context.window) else {
            return
        }
        let view = PlumaMusicPlayerWindow(frame: .zero)
        view.install(context: context, in: host, above: columns, animated: true)
        music.playerWindow = view
        view.setUp(context: context, music: music, pane: pane)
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

    /// Room for the window's buttons at the left of a header.
    private var buttonsInset: CGFloat {
        guard let window = context?.window, !window.isFullScreen else {
            return 0
        }
        return 90
    }

    private func setUp(context: any AccountContextProtocol, music: PlumaMusicContext, pane: String) {
        backgroundColor = theme.colors.background
        let screen = PlumaMusicScreen(context: context)
        screen.back = { [weak self] in self?.close() }
        guard let controller = PlumaMusicOverlay.screen("pluma.music.player", screen: screen, context: context, state: ["buttons": .double(Double(buttonsInset)), "pane": .string(pane)], media: { [weak music] element, _ in
            PlumaMusicClipView.make(element, clip: music?.player.controller?.plumaCurrentClip)
        }) else {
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

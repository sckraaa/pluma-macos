import Cocoa
import InputDataUI
import LoomCore
import LoomUI
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramUtils

/// The tab of the section, in the place upstream gives News: the home screen, the library and the search in the column of
/// the lists; the pages open on the right (PlumaMusicScreens).
public final class PlumaMusicController<Context: AccountContextProtocol>: TelegramGenericViewController<View, Context> {
    private var screen: PlumaMusicScreen?
    private var home: LoomScreenController?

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
        guard let environment = (context as? LoomUIContextProviding)?.loomUI else {
            readyOnce()
            return
        }
        let screen = PlumaMusicScreen(context: context)
        let state: [String: Value] = ["radius": .double(Self.contentCornerRadius), "bottomInset": .double(Double(containerContentInsets.bottom))]
        guard let home = LoomScreens.make(.bundled(id: "pluma.music.main", bundle: .module), environment: environment, account: context, state: state, libraries: screen.libraries(), images: screen.images) as? LoomScreenController else {
            readyOnce()
            return
        }
        self.screen = screen
        home.isEmbeddedPage = true
        home.loadViewIfNeeded(genericView.bounds)
        home.view.frame = genericView.bounds
        home.view.autoresizingMask = [.width, .height]
        genericView.autoresizesSubviews = true
        genericView.addSubview(home.view)
        self.home = home
        readyOnce()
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

    public override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        screen?.music.home.refreshIfNeeded()
    }

    public override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        context.window.set(handler: { [weak self] _ in
            return self?.escapeKeyAction() ?? .invokeNext
        }, with: self, for: .Escape, priority: .low)
    }

    public override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        context.window.removeAllHandlers(for: self)
    }

    public override func focusSearch(animated: Bool, text: String? = nil) {
        _ = home?.handle("focusSearch", [text.map { .string($0) } ?? .null])
    }

    public override func scrollup(force: Bool = false) {
        super.scrollup(force: force)
        _ = home?.handle("toTop", [])
    }
}

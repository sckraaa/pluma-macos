import InputDataUI
import LoomCore
import LoomUI
import TGUIKit
import TelegramContext
import TelegramCore

/// The pages and the forms of the section over its tab.
enum PlumaMusicScreens {
    static let pageId = "pluma.music.details"

    final class Holder {
        var screen: PlumaMusicScreen?
    }

    static func page(context: any AccountContextProtocol, page: PlumaMusicPage) -> LoomScreenController? {
        guard let environment = (context as? LoomUIContextProviding)?.loomUI else {
            return nil
        }
        let screen = PlumaMusicScreen(context: context, page: page)
        let controller = LoomScreens.make(.bundled(id: pageId, bundle: .module), environment: environment, account: context, title: page.title, libraries: screen.libraries(), images: screen.images) as? LoomScreenController
        // The closures of the libraries do not keep the screen; its controller does.
        controller?.hostObject("plumaMusicScreen", make: Holder.init).screen = screen
        screen.pageTitleChanged = { [weak controller] title in
            if controller?.titleText != title {
                controller?.titleText = title
            }
        }
        return controller
    }

    /// Opens a page over the section, or over the chat it was opened from; a window of one column shows it in the column.
    /// The page that is there already stays.
    static func open(_ page: PlumaMusicPage, context: any AccountContextProtocol) {
        PlumaMusicPlayerWindow.closeCurrent(context: context)
        if let window = PlumaMusicContext.get(context).window {
            window.open(page)
            return
        }
        if context.layout == .dual {
            PlumaMusicWindow.openOverChats(page, context: context)
            return
        }
        let navigation = context.bindings.rootNavigation()
        if let current = shownPage(navigation.controller), current.isSame(page) {
            navigation.controller.scrollup(force: true)
            return
        }
        if let controller = self.page(context: context, page: page) {
            navigation.push(controller)
        }
    }

    private static func shownPage(_ controller: ViewController) -> PlumaMusicPage? {
        guard let controller = controller as? LoomScreenController, controller.screenId == pageId else {
            return nil
        }
        return controller.hostObject("plumaMusicScreen", make: Holder.init).screen?.page
    }

    static func closePage(_ page: PlumaMusicPage, context: any AccountContextProtocol) {
        if let window = PlumaMusicContext.get(context).window {
            window.close(page)
            return
        }
        let navigation = context.bindings.rootNavigation()
        if let current = shownPage(navigation.controller), current.isSame(page) {
            navigation.back()
        }
    }

    static func editPlaylist(context: any AccountContextProtocol, playlist: PlumaMusicPlaylist?, tracks: [PlumaMusicTrack], saved: @escaping (PlumaMusicPlaylist) -> Void) {
        let screen = PlumaMusicScreen(context: context, tracksToAdd: tracks, editedPlaylist: playlist)
        screen.playlistSaved = saved
        show(id: "pluma.music.playlist.edit", title: PlumaMusicTexts.text(playlist == nil ? "NewPlaylist" : "EditPlaylist"), screen: screen, state: [
            "name": .string(playlist?.title ?? ""),
            "about": .string(playlist?.about ?? ""),
            "button": .record(["title": .string("Modal.Save"), "enabled": .bool(playlist != nil)])
        ], context: context)
    }

    static func addToPlaylist(context: any AccountContextProtocol, tracks: [PlumaMusicTrack]) {
        show(id: "pluma.music.playlist.pick", title: PlumaMusicTexts.text("AddToPlaylist"), screen: PlumaMusicScreen(context: context, tracksToAdd: tracks), state: [:], context: context)
    }

    private static func show(id: String, title: String, screen: PlumaMusicScreen, state: [String: Value], context: any AccountContextProtocol) {
        guard let environment = (context as? LoomUIContextProviding)?.loomUI else {
            return
        }
        // Held by the modal until it is closed.
        guard let modal = LoomScreens.make(.bundled(id: id, bundle: .module), environment: environment, account: context, title: title, state: state, libraries: screen.libraries(), images: screen.images, onClose: { _ = screen }) as? ModalViewController else {
            return
        }
        showModal(with: modal, for: context.window)
    }
}

import AuthenticationServices
import Foundation

/// The page of another music service the person signs in on, in the browser of the system: the services do not let their
/// sign-in into an app's own view, and nobody but the browser sees the password.
@available(macOS 10.15, *)
final class PlumaMusicSignInPage: NSObject, ASWebAuthenticationPresentationContextProviding {
    struct Ticket {
        let id: String
        let value: String
    }

    enum Result {
        /// The person let the service give the library.
        case allowed(Ticket)
        /// They closed the page or refused; the page has said so.
        case closed
        /// The page did not open.
        case failed
    }

    private static let address = "https://oauth.sckra.dev/music/start/"
    private static let scheme = "plm"

    private let window: NSWindow
    private var session: ASWebAuthenticationSession?

    init(window: NSWindow) {
        self.window = window
    }

    func open(id: String, completion: @escaping (Result) -> Void) {
        session?.cancel()
        guard let path = id.addingPercentEncoding(withAllowedCharacters: .alphanumerics), let url = URL(string: PlumaMusicSignInPage.address + path) else {
            completion(.failed)
            return
        }
        let session = ASWebAuthenticationSession(url: url, callbackURLScheme: PlumaMusicSignInPage.scheme) { [weak self] back, error in
            DispatchQueue.main.async {
                self?.session = nil
                completion(PlumaMusicSignInPage.result(back: back, error: error))
            }
        }
        session.presentationContextProvider = self
        self.session = session
        if !session.start() {
            self.session = nil
            completion(.failed)
        }
    }

    func cancel() {
        session?.cancel()
        session = nil
    }

    static func result(back: URL?, error: Error?) -> Result {
        guard let back else {
            return (error as? ASWebAuthenticationSessionError)?.code == .canceledLogin ? .closed : .failed
        }
        let items = URLComponents(url: back, resolvingAgainstBaseURL: false)?.queryItems ?? []
        guard let id = items.first(where: { $0.name == "id" })?.value, let ticket = items.first(where: { $0.name == "ticket" })?.value else {
            return .closed
        }
        return .allowed(Ticket(id: id, value: ticket))
    }

    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        return window
    }
}

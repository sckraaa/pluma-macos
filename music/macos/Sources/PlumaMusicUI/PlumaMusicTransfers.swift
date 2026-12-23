import Cocoa
import SwiftSignalKit
import TelegramCore

/// The lists the person moves from other services, asked for again while one of them is on its way and its page is there.
final class PlumaMusicTransfers {
    struct State: Equatable {
        var list: [PlumaMusicTransfer] = []
        var isSending = false
        /// The services the server has a sign-in to, and the one whose library is being read.
        var services: [String] = []
        var reading: String?
    }

    /// How often the lists on their way are asked for.
    private static let interval = 3.0
    /// The server draws the cover of a playlist a little after its last track came; it is asked for this many times.
    private static let coverTries = 5
    /// The most the server reads of a file.
    private static let maxFile = 32 * 1024 * 1024

    private let promise = ValuePromise<State>(State(), ignoreRepeated: true)
    private(set) var state = State() {
        didSet {
            promise.set(state)
        }
    }

    private let requests: PlumaMusicRequests
    private let library: PlumaMusicLibrary
    private let window: () -> NSWindow?
    private let notice: (String) -> Void
    private let listDisposable = MetaDisposable()
    private let actionDisposable = MetaDisposable()
    private let servicesDisposable = MetaDisposable()
    private let signInDisposable = MetaDisposable()
    /// PlumaMusicSignInPage, which older systems have not.
    private var page: AnyObject?
    private var signInTimer: SwiftSignalKit.Timer?
    private var timer: SwiftSignalKit.Timer?
    private var watchers = 0
    private var moved: Int32?
    private var coverTry = 0

    init(music: PlumaMusicContext) {
        requests = music.requests
        library = music.library
        window = { [weak music] in music?.account?.window }
        notice = { [weak music] in music?.notice($0) }
    }

    deinit {
        listDisposable.dispose()
        actionDisposable.dispose()
        servicesDisposable.dispose()
        signInDisposable.dispose()
        timer?.invalidate()
        signInTimer?.invalidate()
    }

    /// While somebody listens the lists are kept fresh.
    var value: Signal<State, NoError> {
        return Signal { [weak self] subscriber in
            self?.watch(1)
            let disposable = self?.promise.get().start(next: subscriber.putNext)
            return ActionDisposable {
                disposable?.dispose()
                Queue.mainQueue().async {
                    self?.watch(-1)
                }
            }
        } |> runOn(Queue.mainQueue())
    }

    private func watch(_ change: Int) {
        watchers += change
        timer?.invalidate()
        timer = nil
        if watchers > 0 {
            load()
            loadServices()
        }
    }

    private func loadServices() {
        guard #available(macOS 10.15, *), state.services.isEmpty else {
            return
        }
        servicesDisposable.set((requests.signInServices() |> deliverOnMainQueue).start(next: { [weak self] services in
            self?.state.services = services
        }))
    }

    private func load() {
        listDisposable.set((requests.transfers() |> deliverOnMainQueue).start(next: { [weak self] list in
            self?.arrived(list)
        }, error: { [weak self] _ in
            self?.loadLater()
        }))
    }

    private func loadLater() {
        timer?.invalidate()
        timer = nil
        guard watchers > 0 else {
            return
        }
        let timer = SwiftSignalKit.Timer(timeout: PlumaMusicTransfers.interval, repeat: false, completion: { [weak self] in
            self?.load()
        }, queue: .mainQueue())
        self.timer = timer
        timer.start()
    }

    private func arrived(_ list: [PlumaMusicTransfer]) {
        state.list = list
        let moved = list.reduce(0, { $0 &+ $1.moved })
        if let before = self.moved, moved > before {
            library.playlistsChanged()
        }
        self.moved = moved
        if list.contains(where: { !$0.isDone }) {
            coverTry = 0
            loadLater()
        } else if coverTry < PlumaMusicTransfers.coverTries, list.contains(where: { $0.moved > 0 && $0.playlist.map({ $0.cover == nil }) ?? false }) {
            coverTry += 1
            loadLater()
        }
    }

    // MARK: A link and a file

    private func start(_ signal: Signal<[PlumaMusicTransfer], PlumaMusicError>, completion: @escaping (Bool) -> Void) {
        state.isSending = true
        actionDisposable.set((signal |> deliverOnMainQueue).start(next: { [weak self] list in
            guard let self else {
                return
            }
            self.state.isSending = false
            self.coverTry = 0
            self.arrived(list)
            self.library.playlistsChanged()
            completion(true)
        }, error: { [weak self] error in
            self?.state.isSending = false
            self?.failed(error)
            completion(false)
        }))
    }

    func start(link: String, completion: @escaping (Bool) -> Void) {
        if !state.isSending {
            start(requests.startTransfer(link: link), completion: completion)
        }
    }

    func start(file path: String) {
        guard !state.isSending else {
            return
        }
        let url = URL(fileURLWithPath: path)
        let size = (try? url.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0
        guard size > 0, size <= PlumaMusicTransfers.maxFile, let data = try? Data(contentsOf: url) else {
            failed(.transferFileInvalid)
            return
        }
        start(requests.startTransfer(file: data, name: url.lastPathComponent), completion: { _ in })
    }

    private func failed(_ error: PlumaMusicError) {
        switch error {
        case .transferLinkInvalid:
            notice(PlumaMusicTexts.text("TransferLinkInvalid"))
        case .transferFileInvalid:
            notice(PlumaMusicTexts.text("TransferFileInvalid"))
        case .transfersTooMany:
            notice(PlumaMusicTexts.text("TransferTooMany"))
        case .unavailable:
            notice(PlumaMusicTexts.text("Unavailable"))
        case .preparing, .trackUnavailable, .notFound, .limitExceeded, .titleInvalid, .aboutTooLong:
            notice(PlumaMusicTexts.text("ActionFailed"))
        }
    }

    // MARK: A sign-in

    /// Takes the whole library of a service the person signs in to.
    func signIn(service: String) {
        guard #available(macOS 10.15, *), let window = window(), state.reading == nil else {
            return
        }
        state.reading = service
        signInDisposable.set((requests.startSignIn(service: service) |> deliverOnMainQueue).start(next: { [weak self] signIn in
            guard let self else {
                return
            }
            let page = PlumaMusicSignInPage(window: window)
            self.page = page
            page.open(id: signIn.id, completion: { [weak self] result in
                guard let self else {
                    return
                }
                self.page = nil
                switch result {
                case let .allowed(ticket):
                    self.follow(self.requests.finishSignIn(id: ticket.id, ticket: ticket.value), failed: { [weak self] _ in
                        self?.read(failure: .failed)
                    })
                case .closed:
                    self.state.reading = nil
                case .failed:
                    self.state.reading = nil
                    self.failed(.unavailable)
                }
            })
        }, error: { [weak self] error in
            self?.state.reading = nil
            self?.failed(error)
        }))
    }

    /// Asks the server until it has read the library.
    private func follow(_ signal: Signal<PlumaMusicSignIn, PlumaMusicError>, failed: @escaping (PlumaMusicError) -> Void) {
        signInDisposable.set((signal |> deliverOnMainQueue).start(next: { [weak self] signIn in
            guard let self else {
                return
            }
            if signIn.isDone {
                self.library.playlistsChanged()
                self.load()
                self.read(failure: signIn.failure)
            } else {
                self.followLater(id: signIn.id)
            }
        }, error: failed))
    }

    private func followLater(id: String) {
        signInTimer?.invalidate()
        let timer = SwiftSignalKit.Timer(timeout: PlumaMusicTransfers.interval, repeat: false, completion: { [weak self] in
            guard let self else {
                return
            }
            self.follow(self.requests.signIn(id: id), failed: { [weak self] error in
                if case .notFound = error {
                    self?.read(failure: .failed)
                } else {
                    self?.followLater(id: id)
                }
            })
        }, queue: .mainQueue())
        signInTimer = timer
        timer.start()
    }

    private func read(failure: PlumaMusicSignIn.Failure?) {
        state.reading = nil
        switch failure {
        case nil:
            break
        case .empty?:
            notice(PlumaMusicTexts.text("TransferSignInEmpty"))
        case .refused?:
            notice(PlumaMusicTexts.text("TransferSignInRefused"))
        case .limited?:
            notice(PlumaMusicTexts.text("TransferSignInLimited"))
        case .partial?:
            notice(PlumaMusicTexts.text("TransferSignInPartial"))
        case .tooMuch?:
            notice(PlumaMusicTexts.text("TransferTooMany"))
        case .failed?:
            notice(PlumaMusicTexts.text("TransferSignInFailed"))
        }
    }

    // MARK: A list

    func transfer(id: Int64) -> PlumaMusicTransfer? {
        return state.list.first(where: { $0.id == id })
    }

    /// Stops a list on its way, or takes a finished one off; what was moved stays.
    func delete(id: Int64) {
        actionDisposable.set((requests.deleteTransfer(id: id) |> deliverOnMainQueue).start(error: { [weak self] error in
            self?.failed(error)
            self?.load()
        }, completed: { [weak self] in
            self?.load()
        }))
    }
}

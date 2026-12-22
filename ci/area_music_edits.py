"""The Music section's edits of upstream's files (tasks 144-148 of the server
repository, ADR 0077 sections 10 and 11): (file, old, new, count).

- The player: APController opens to a queue in a file of its own
  (music/macos-player), as APProfileSavedController is one in the same file;
  the bar over the chats and its list take that queue.
- The tab: the section stands where upstream has News, between the chats and
  the settings; Contacts leave the bar once, when the section comes, and the
  setting of upstream puts them back.
- The documents' functions (music/macos-loom) join upstream's.
"""

PLAYER = "packages/AudioPlayerCore/Sources/AudioPlayerCore/AudioPlayerController.swift"
PLAYER_BAR = "packages/AudioPlayerUI/Sources/AudioPlayerUI/InlineAudioPlayerView.swift"
PLAYER_LIST = "packages/AudioPlayerUI/Sources/AudioPlayerUI/AudioPlayerListLoomLibrary.swift"
PLAYER_LIST_DOCUMENT = "packages/AudioPlayerUI/Sources/AudioPlayerUI/Loom/audio.playerlist.loom"
LOOM_LIBRARIES = "packages/LoomTelegram/Sources/LoomTelegram/TelegramLibraries.swift"
APP_ACTIONS = "Telegram-Mac/packages-integration/hooks/AppActionsInstall.swift"
MAIN_VIEW = "Telegram-Mac/app/MainViewController.swift"

# What a queue in another file of the module needs of the player: its place
# in the items, its generation of a playback, the state it sets while there is
# no sound yet.
PLAYER_EDITS = (
    (PLAYER, "    public fileprivate(set) var state:APState {\n", "    public internal(set) var state:APState { // pluma: PlumaMusicPlayerController\n", 1),
    (PLAYER, "    fileprivate func updateMetadata(from item: APSongItem) {\n", "    func updateMetadata(from item: APSongItem) { // pluma\n", 1),
    (PLAYER, "        public fileprivate(set) var status: Status\n", "        public internal(set) var status: Status // pluma\n", 1),
    (PLAYER, "    fileprivate var playbackGeneration: UInt64 = 0\n", "    var playbackGeneration: UInt64 = 0 // pluma\n", 1),
    (PLAYER, "    private let controlCenter: MediaPlaybackControlCenter\n", "    let controlCenter: MediaPlaybackControlCenter // pluma\n", 1),
    (PLAYER, "    public private(set) var state: State = State.default {\n", "    public internal(set) var state: State = State.default { // pluma\n", 1),
    (PLAYER, "    fileprivate let items:Atomic<[APItem]> = Atomic(value:[])\n", "    let items:Atomic<[APItem]> = Atomic(value:[]) // pluma\n", 1),
    (PLAYER, "    fileprivate var current:Int = -1\n    fileprivate var played:[Int] = []\n",
     "    var current:Int = -1 // pluma\n    var played:[Int] = [] // pluma\n", 1),
    (PLAYER, "    fileprivate var song:APSongItem? {\n", "    var song:APSongItem? { // pluma\n", 1),
    (PLAYER, "    fileprivate var pullItems:[APItem] {\n", "    var pullItems:[APItem] { // pluma\n", 1),
    (PLAYER, "    fileprivate func dequeueCurrent() {\n", "    func dequeueCurrent() { // pluma\n", 1),
    (PLAYER, "    fileprivate func play(with item:APSongItem) {\n",
     "    // pluma: where an item begins, in seconds.\n"
     "    func plumaStartPosition(_ item: APSongItem) -> Double? {\n"
     "        return nil\n"
     "    }\n"
     "\n"
     "    func play(with item:APSongItem) { // pluma\n", 1),
    (PLAYER,
     "        guard self.playbackGeneration == generation, self.mediaPlayer === player else { return }\n"
     "        player.play()\n",
     "        guard self.playbackGeneration == generation, self.mediaPlayer === player else { return }\n"
     "        player.play()\n"
     "        if let position = self.plumaStartPosition(item), position > 0 { // pluma\n"
     "            player.seek(timestamp: position, play: true)\n"
     "        }\n", 1),
)

# The bar: the music's own speed, what it says while the server gets a
# recording, its list; a track is no message to go to.
BAR_EDITS = (
    (PLAYER_BAR, "    if controller is APChatMusicController {\n",
     "    if controller is APChatMusicController || controller is PlumaMusicPlayerController { // pluma\n", 2),
    (PLAYER_BAR, "    private var chromeState: APController.State?\n",
     "    private var chromeState: APController.State?\n    private var chromeWaiting: String? // pluma\n", 1),
    (PLAYER_BAR,
     "        if chromeSong == songID, chromeState == state,\n",
     "        let waiting = (controller as? PlumaMusicPlayerController)?.waitingText // pluma\n"
     "        if chromeSong == songID, chromeState == state, chromeWaiting == waiting,\n", 1),
    (PLAYER_BAR, "        chromeState = state\n", "        chromeState = state\n        chromeWaiting = waiting\n", 1),
    (PLAYER_BAR,
     "            \"artist\": .string(song.songName.isEmpty ? \"\" : song.performerName),\n",
     "            \"artist\": .string(waiting ?? (song.songName.isEmpty ? \"\" : song.performerName)), // pluma\n", 1),
    (PLAYER_BAR,
     "        guard let window = _window, let context = self.context else { return }\n",
     "        guard let window = _window, let context = self.context else { return }\n"
     "        if let controller = controller as? PlumaMusicPlayerController { // pluma\n"
     "            if case let .song(message)? = controller.currentSong?.entry, let playlist = audioPlayerListLoomController(context: controller.context, player: controller, source: .chat(message.id.peerId, MessageIndex(message), [])) {\n"
     "                showModal(with: playlist, for: window)\n"
     "            }\n"
     "            return\n"
     "        }\n", 1),
    (PLAYER_BAR,
     "    private func gotoMessage() {\n",
     "    private func gotoMessage() {\n"
     "        if controller is PlumaMusicPlayerController { // pluma\n"
     "            showAudioPlayerList()\n"
     "            return\n"
     "        }\n", 1),
)

# The list of what plays: the queue in its order, as it changes; its tracks
# are not kept in a profile, which holds documents of the account's own.
LIST_EDITS = (
    (PLAYER_LIST,
     "            case let .chat(peerId, index, messages):\n",
     "            case let .chat(_, index, _) where player is PlumaMusicPlayerController: // pluma\n"
     "                let anchor = LoomMediaImages.key(index.id)\n"
     "                return (player as! PlumaMusicPlayerController).queueMessages |> deliverOnMainQueue |> map { [weak self] messages in\n"
     "                    self?.record(messages, mode: \"music\", anchor: anchor) ?? .null\n"
     "                }\n"
     "            case let .chat(peerId, index, messages):\n", 1),
    (PLAYER_LIST,
     "            let expanded = profile ? items : expandSharedMediaMessages(",
     "            let expanded = profile || mode == \"music\" ? items : expandSharedMediaMessages( // pluma\n                ", 1),
    (PLAYER_LIST,
     "            guard let message = session.messages[id], let file = message.file,\n"
     "                  let resource = peerMediaMusicArtworkResource(file) else { return .single(nil) }\n",
     "            guard let message = session.messages[id], let file = message.file,\n"
     "                  let resource = peerMediaMusicArtworkResource(file) else { return .single(nil) }\n"
     "            if let cover = (player as? PlumaMusicPlayerController)?.cover(messageId: message.id) { // pluma: a photo of the catalog\n"
     "                return .single(LoomMessageImages.photo(postbox: context.account.postbox, reference: .standalone(media: cover), scale: scale))\n"
     "            }\n", 1),
    (PLAYER_LIST,
     "                    let duration = file.duration.flatMap { Int(exactly: $0.rounded(.towardZero)) }\n",
     "                    // pluma: the server learns the length of some tracks only when they play.\n"
     "                    let duration = file.duration.flatMap { mode == \"music\" && $0 < 1 ? nil : Int(exactly: $0.rounded(.towardZero)) }\n", 1),
    (PLAYER_LIST,
     "                \"saveId\": savedReference(song).map",
     "                \"saveId\": player is PlumaMusicPlayerController ? .null : savedReference(song).map", 1),
    (PLAYER_LIST_DOCUMENT,
     "func heading(data) = data.mode == \"chat\"",
     "func heading(data) = data.mode == \"music\" ? l10n(\"Pluma.Music.Title\") : data.mode == \"chat\"", 1),
    (PLAYER_LIST_DOCUMENT,
     "        .onMenu { emit(\"trackMenu\", item.id, item.saveId) }\n",
     "        .onMenu { if tracks.mode != \"music\" { emit(\"trackMenu\", item.id, item.saveId) } }\n", 1),
)

LOOM_EDITS = (
    (LOOM_LIBRARIES,
     "    public static let declarations: [LoomLibrary] = [\n",
     "    public static let declarations: [LoomLibrary] = [\n        plumaMusic,\n", 1),
)

APP_EDITS = (
    (APP_ACTIONS, "import NewsUI\n", "import NewsUI\nimport PlumaMusicUI\nimport AudioPlayerCore\n", 1),
    (APP_ACTIONS,
     "    AppActions.register(.blockedPeersOpenPeerInfo) { context, input in\n",
     "    // pluma: the Music section (task 144).\n"
     "    AppActions.register(.plumaMusicShowPlayer) { context, controller in\n"
     "        (context as? AccountContext)?.sharedContext.showInlinePlayer(InlineAudioPlayerView.ContextObject(controller: controller, context: context))\n"
     "    }\n"
     "    AppActions.register(.plumaMusicPlayer) { context, _ in\n"
     "        (context as? AccountContext)?.sharedContext.inlineAudioController ?? .single(nil)\n"
     "    }\n"
     "    AppActions.register(.plumaMusicOpenProfile) { context, _ in\n"
     "        guard let context = context as? AccountContext else { return }\n"
     "        PeerInfoController.push(navigation: context.bindings.rootNavigation(), context: context, peerId: context.peerId, shake: false)\n"
     "    }\n"
     "    AppActions.register(.blockedPeersOpenPeerInfo) { context, input in\n", 1),
    (MAIN_VIEW, "import NewsUI\n", "import NewsUI\nimport PlumaMusicUI\n", 1),
    (MAIN_VIEW,
     "    private let news: NewsController<AccountContext>\n",
     "    private let news: NewsController<AccountContext>\n"
     "    // pluma: the Music section stands in the slot of News (task 145).\n"
     "    private let music: PlumaMusicController<AccountContext>\n"
     "    private var showsMusicTab = false\n", 1),
    (MAIN_VIEW,
     "        tabSlots.install(showsNews: isNewsFeedEnabled(context: context), showsContactsSlot: showsContactsSlot)\n",
     "        showsMusicTab = PlumaMusic.isEnabledAtStart(context: context) // pluma\n"
     "        if showsMusicTab {\n"
     "            tabSlots.setVisible(.news, true)\n"
     "        }\n"
     "        tabSlots.install(showsNews: isNewsFeedEnabled(context: context), showsContactsSlot: showsContactsSlot)\n", 1),
    (MAIN_VIEW,
     "        case .news: return news\n",
     "        case .news: return showsMusicTab ? music : news // pluma\n", 1),
    (MAIN_VIEW,
     "        case .news:\n            return TabAnimatedItem(.tab_news,",
     "        case .news:\n"
     "            if showsMusicTab { // pluma\n"
     "                return TabItem(image: plumaMusicTabIcon(theme.colors.text), selectedImage: plumaMusicTabIcon(theme.colors.accentIcon), controller: music)\n"
     "            }\n"
     "            return TabAnimatedItem(.tab_news,", 1),
    (MAIN_VIEW,
     "            self.tabSlots.setVisible(.news, show)\n",
     "            self.tabSlots.setVisible(.news, show || self.showsMusicTab) // pluma\n", 1),
    (MAIN_VIEW,
     "        newsTabDisposable.set((newsFeedEnabled(context: context)",
     "        // pluma: the section comes and goes with the server's app config (task 145).\n"
     "        musicTabDisposable.set((PlumaMusic.isEnabled(context: context) |> deliverOnMainQueue).start(next: { [weak self] show in\n"
     "            self?.updateMusicTab(show)\n"
     "        }))\n"
     "\n"
     "        newsTabDisposable.set((newsFeedEnabled(context: context)", 1),
    (MAIN_VIEW,
     "    private let newsTabDisposable = MetaDisposable()\n",
     "    private let newsTabDisposable = MetaDisposable()\n"
     "    private let musicTabDisposable = MetaDisposable() // pluma\n"
     "\n"
     "    // pluma: Contacts leave the bar when the section comes, as they do beside News on a phone, and come back when it goes;\n"
     "    // in between the setting of the tab is the person's (Settings, General).\n"
     "    private static let plumaContactsMovedKey = \"PlumaMusicContactsMoved\"\n"
     "\n"
     "    private func updateMusicTab(_ show: Bool) {\n"
     "        if show != showsMusicTab {\n"
     "            tabSlots.setVisible(.news, false)\n"
     "            showsMusicTab = show\n"
     "            tabSlots.setVisible(.news, show || isNewsFeedEnabled(context: context))\n"
     "            updateTabAccessibility()\n"
     "        }\n"
     "        let defaults = UserDefaults.standard\n"
     "        if show != defaults.bool(forKey: Self.plumaContactsMovedKey) {\n"
     "            defaults.set(show, forKey: Self.plumaContactsMovedKey)\n"
     "            _ = updateBaseAppSettingsInteractively(accountManager: context.sharedContext.accountManager, {\n"
     "                $0.withUpdatedShowContactsTab(!show)\n"
     "            }).start()\n"
     "        }\n"
     "    }\n", 1),
    (MAIN_VIEW,
     "                (.news, newsTabIcon(theme.colors.grayIcon), newsTabIcon(theme.colors.accentIcon)),\n",
     "                (.news, showsMusicTab ? plumaMusicTabIcon(theme.colors.text) : newsTabIcon(theme.colors.grayIcon), showsMusicTab ? plumaMusicTabIcon(theme.colors.accentIcon) : newsTabIcon(theme.colors.accentIcon)), // pluma\n", 1),
    (MAIN_VIEW,
     "            } else if tab.controller === phoneCalls {\n                title = L.telegram.layoutRecentCallsViewController\n",
     "            } else if tab.controller === music { // pluma\n                title = PlumaMusic.title\n"
     "            } else if tab.controller === phoneCalls {\n                title = L.telegram.layoutRecentCallsViewController\n", 1),
    (MAIN_VIEW,
     "        self.news = NewsController(context)\n",
     "        self.news = NewsController(context)\n        self.music = PlumaMusicController(context) // pluma\n", 1),
    (MAIN_VIEW,
     "        newsTabDisposable.dispose()\n",
     "        newsTabDisposable.dispose()\n        musicTabDisposable.dispose() // pluma\n", 1),
)

EDITS = PLAYER_EDITS + BAR_EDITS + LIST_EDITS + LOOM_EDITS + APP_EDITS

# The part of the core the section's requests are, and the way a track's
# document is read again. They are pluma-ios's (music/core/PlumaMusicRequests.swift
# and MUSIC_CORE_EDITS of its patch), newer than PLUMA_IOS_REF: when that
# commit has them, the patch stops, and music/macos-core and these edits go.
CORE_REQUESTS = "submodules/telegram-ios/submodules/TelegramCore/Sources/PlumaMusic/PlumaMusicRequests.swift"
FETCHED_MEDIA = "submodules/telegram-ios/submodules/TelegramCore/Sources/Network/FetchedMediaResource.swift"
CORE_EDITS = (
    (FETCHED_MEDIA,
     "final class MediaReferenceRevalidationContext {\n",
     "final class MediaReferenceRevalidationContext {\n"
     "    let plumaMusicFiles = PlumaMusicFiles() // pluma: the documents of tracks (task 144).\n", 1),
    (FETCHED_MEDIA,
     "    var updatedReference = info.reference\n"
     "    if case let .media(media, resource) = updatedReference {\n"
     "        if case let .message(messageReference, mediaValue) = media {\n",
     "    // pluma: a track of the Music section (task 144).\n"
     "    if case let .media(media, _) = info.reference, let result = plumaRevalidatedTrackFile(network: network, files: revalidationContext.plumaMusicFiles, media: media.media, resource: resource) {\n"
     "        return result\n"
     "    }\n"
     "    var updatedReference = info.reference\n"
     "    if case let .media(media, resource) = updatedReference {\n"
     "        if case let .message(messageReference, mediaValue) = media {\n", 1),
)

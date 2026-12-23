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
EXPANSION = "packages/MessageUtils/Sources/MessageUtils/SharedMediaExpansion.swift"
LOOM_LINE = "packages/Loom/Sources/LoomUI/LinearProgress.swift"
PLAYER_BAR = "packages/AudioPlayerUI/Sources/AudioPlayerUI/InlineAudioPlayerView.swift"
PLAYER_LIST = "packages/AudioPlayerUI/Sources/AudioPlayerUI/AudioPlayerListLoomLibrary.swift"
PLAYER_LIST_DOCUMENT = "packages/AudioPlayerUI/Sources/AudioPlayerUI/Loom/audio.playerlist.loom"
LOOM_LIBRARIES = "packages/LoomTelegram/Sources/LoomTelegram/TelegramLibraries.swift"
APP_ACTIONS = "Telegram-Mac/packages-integration/hooks/AppActionsInstall.swift"
MAIN_VIEW = "Telegram-Mac/app/MainViewController.swift"
LOOM_INSTALL = "Telegram-Mac/packages-integration/hooks/LoomUIInstall.swift"

# What a queue in another file of the module needs of the player: its place
# in the items, its generation of a playback, the state it sets while there is
# no sound yet.
PLAYER_EDITS = (
    (PLAYER, "            isAtEnd = played.count >= pullItems.count - 1\n",
     "            isAtEnd = plumaIsQueueOver ?? (played.count >= pullItems.count - 1) // pluma\n", 1),
    (PLAYER, "    public func audioPlayerDidFinishPlaying() {\n",
     "    // pluma: a queue with an order of its own says when it ends.\n"
     "    var plumaIsQueueOver: Bool? { return nil }\n\n"
     "    public func audioPlayerDidFinishPlaying() {\n", 1),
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
     "    // pluma: where the next item begins, in seconds: once.\n"
     "    var plumaNextPosition: Double?\n"
     "    func plumaStartPosition(_ item: APSongItem) -> Double? {\n"
     "        defer { plumaNextPosition = nil }\n"
     "        return plumaNextPosition\n"
     "    }\n"
     "    // pluma: the clip that plays instead of the sound of an item (PlumaMusicClip).\n"
     "    var plumaClip: PlumaMusicClip?\n"
     "    private func plumaClip(of item: APSongItem) -> PlumaMusicClip? {\n"
     "        if let clip = plumaClip, clip.messageId != item.entry.index.id {\n"
     "            plumaClip = nil\n"
     "        }\n"
     "        return plumaClip\n"
     "    }\n"
     "\n"
     "    func play(with item:APSongItem) { // pluma\n", 1),
    (PLAYER,
     "    public private(set) var status: MediaPlayerStatus = ",
     "    public internal(set) var status: MediaPlayerStatus = ", 1), # the clip of a track has a length of its own
    (PLAYER,
     "        let player = MediaPlayer(postbox: account.postbox, userLocation: item.userLocation, userContentType: .audio, reference: item.reference, streamable: streamable, video: false, preferSoftwareDecoding: false, enableSound: true, baseRate: baseRate, volume: self.volume, fetchAutomatically: false, extractsAudioFeatures: self is APProfileSavedController)\n",
     "        let clip = self.plumaClip(of: item) // pluma\n"
     "        let player = MediaPlayer(postbox: account.postbox, userLocation: item.userLocation, userContentType: clip == nil ? .audio : .video, reference: clip?.reference ?? item.reference, streamable: streamable, video: clip != nil, preferSoftwareDecoding: false, enableSound: true, baseRate: baseRate, volume: self.volume, fetchAutomatically: clip != nil, extractsAudioFeatures: self is APProfileSavedController) // pluma\n"
     "        clip?.attach(player)\n", 1),
    (PLAYER,
     "        guard self.playbackGeneration == generation, self.mediaPlayer === player else { return }\n"
     "        player.play()\n",
     "        guard self.playbackGeneration == generation, self.mediaPlayer === player else { return }\n"
     "        player.play()\n"
     "        if let position = self.plumaStartPosition(item), position > 0 { // pluma\n"
     "            player.seek(timestamp: position, play: true)\n"
     "        }\n", 1),
)

# The music of a chat: its messages with a track are music files to the player,
# whose documents PlumaMusicChatTracks asks for (task 150).
CHAT_QUEUE_EDITS = (
    (PLAYER,
     "        let messageFilter = self.messageFilter\n        let apply:",
     "        let messageFilter = self.messageFilter\n"
     "        let plumaTracks = (self as? APChatMusicController)?.plumaTracks // pluma\n"
     "        let apply:", 1),
    (PLAYER,
     "where messageFilter?(viewEntry.message) ?? true {\n"
     "                        let messages = tags.contains(.music) ? expandSharedMediaMessages([viewEntry.message], where: sharedMediaPredicate(for: tags)) : [viewEntry.message]\n",
     "where messageFilter?(viewEntry.message) ?? true {\n"
     "                        let messages = tags.contains(.music) ? expandSharedMediaMessages([plumaTracks?.message(viewEntry.message) ?? viewEntry.message], where: sharedMediaPredicate(for: tags)) : [viewEntry.message] // pluma\n", 1),
    (PLAYER,
     "                entries.append(.song(message))\n            }\n            apply = ",
     "                entries.append(.song(plumaTracks?.message(message) ?? message)) // pluma\n            }\n            apply = ", 1),
    (PLAYER,
     "            self?.merge(with: transition)\n\n            if isFirst {\n",
     "            plumaTracks?.prepare(transition) // pluma\n"
     "            self?.merge(with: transition)\n\n            if isFirst {\n", 1),
    (PLAYER,
     "    fileprivate override var tags: MessageTags {\n        return .music\n    }\n",
     "    // pluma: the section's tracks among the messages (task 150).\n"
     "    private(set) lazy var plumaTracks = PlumaMusicChatTracks(controller: self, source: PlumaMusicPlayerSource(engine: context.engine))\n"
     "\n"
     "    override func plumaStartPosition(_ item: APSongItem) -> Double? {\n"
     "        return super.plumaStartPosition(item) ?? plumaTracks.startPosition(item)\n"
     "    }\n"
     "    override func play(with item: APSongItem) {\n"
     "        if !plumaTracks.waits(for: item) {\n"
     "            super.play(with: item)\n"
     "        }\n"
     "    }\n"
     "    public override func play() -> Bool {\n"
     "        return plumaTracks.play() || super.play()\n"
     "    }\n"
     "    public override func stop() {\n"
     "        plumaTracks.stopped()\n"
     "        super.stop()\n"
     "    }\n"
     "    public override func complete() {\n"
     "        plumaTracks.ended()\n"
     "        super.complete()\n"
     "    }\n"
     "    public override func cleanup() {\n"
     "        plumaTracks.ended()\n"
     "        super.cleanup()\n"
     "    }\n"
     "    public override func audioPlayerDidFinishPlaying() {\n"
     "        plumaTracks.willGoOn()\n"
     "        super.audioPlayerDidFinishPlaying()\n"
     "    }\n"
     "    @discardableResult public override func next() -> Bool {\n"
     "        plumaTracks.willGoOn()\n"
     "        return super.next()\n"
     "    }\n"
     "    @discardableResult public override func prev() -> Bool {\n"
     "        plumaTracks.willGoOn()\n"
     "        return super.prev()\n"
     "    }\n"
     "\n"
     "    fileprivate override var tags: MessageTags {\n        return .music\n    }\n", 1),
    # A track in the lists of a chat's music, and in the player's list of them.
    (EXPANSION,
     "public func expandSharedMediaMessages(_ messages: [Message], where predicate: (Media) -> Bool, reverseMedia: Bool = false) -> [Message] {\n"
     "    var result: [Message] = []\n"
     "    for message in messages {\n",
     "public func expandSharedMediaMessages(_ messages: [Message], where predicate: (Media) -> Bool, reverseMedia: Bool = false) -> [Message] {\n"
     "    var result: [Message] = []\n"
     "    for message in messages {\n"
     "        if message.plumaTrackMedia != nil { // pluma: a music file to the lists and the player\n"
     "            let track = message.withPlumaTrackAsFile()\n"
     "            if track.media.contains(where: predicate) {\n"
     "                result.append(track)\n"
     "            }\n"
     "            continue\n"
     "        }\n", 1),
)

# The bar: a track of the section has one speed, what it says while the server gets a
# recording, its list; a track is no message to go to.
BAR_EDITS = (
    (PLAYER_BAR, "private func effectivePlayingRate(for controller: APController) -> Double {\n",
     "private func effectivePlayingRate(for controller: APController) -> Double {\n"
     "    if controller.plumaHasOneSpeed { // pluma\n"
     "        return 1\n"
     "    }\n", 1),
    # A chat may have files between the tracks, each kind with its speed.
    (PLAYER_BAR, "        let rate = effectivePlayingRate(for: controller)\n",
     "        let rate = effectivePlayingRate(for: controller)\n"
     "        if controller is PlumaMusicTrackPlayer, controller.baseRate != rate { // pluma\n"
     "            controller.baseRate = rate\n"
     "        }\n", 1),
    (PLAYER_BAR, "    private var chromeState: APController.State?\n",
     "    private var chromeState: APController.State?\n    private var chromeWaiting: String? // pluma\n", 1),
    (PLAYER_BAR,
     "        if chromeSong == songID, chromeState == state,\n",
     "        let waiting = (controller as? PlumaMusicTrackPlayer)?.waitingText // pluma\n"
     "        if chromeSong == songID, chromeState == state, chromeWaiting == waiting,\n", 1),
    (PLAYER_BAR, "        chromeState = state\n", "        chromeState = state\n        chromeWaiting = waiting\n", 1),
    (PLAYER_BAR,
     "            \"artist\": .string(song.songName.isEmpty ? \"\" : song.performerName),\n",
     "            \"artist\": .string(waiting ?? (song.songName.isEmpty ? \"\" : song.performerName)), // pluma\n", 1),
    (PLAYER_BAR,
     "        guard let window = _window, let context = self.context else { return }\n",
     "        guard let window = _window, let context = self.context else { return }\n"
     "        if let controller = controller as? PlumaMusicPlayerController { // pluma\n"
     "            if controller.context.peerId == context.peerId {\n"
     "                AppActions.perform(.plumaMusicOpenPlayer, context)\n"
     "            }\n"
     "            return\n"
     "        }\n", 1),
    (PLAYER_BAR,
     "    private func gotoMessage() {\n",
     "    private func gotoMessage() {\n"
     "        if let controller = controller as? PlumaMusicTrackPlayer, controller.currentTrack != nil, let context, context.peerId == controller.context.peerId { // pluma\n"
     "            AppActions.perform(.plumaMusicOpenPlayer, context)\n"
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
     "                // pluma: the profile keeps files of the messenger, and a track of the catalog is none.\n"
     "                \"saveId\": (player as? PlumaMusicTrackPlayer)?.currentTrack != nil ? .null : savedReference(song).map", 1),
    (PLAYER_LIST,
     "                    \"saveId\": .string(String(file.fileId.id)),\n",
     "                    \"saveId\": file.resource is EmptyMediaResource ? .null : .string(String(file.fileId.id)), // pluma: a track of the catalog has none\n", 1),
    (PLAYER_LIST_DOCUMENT,
     "func heading(data) = data.mode == \"chat\"",
     "func heading(data) = data.mode == \"music\" ? l10n(\"Pluma.Music.Title\") : data.mode == \"chat\"", 1),
    (PLAYER_LIST_DOCUMENT,
     "        .onMenu { emit(\"trackMenu\", item.id, item.saveId) }\n",
     "        .onMenu { if tracks.mode != \"music\" && item.saveId != nil { emit(\"trackMenu\", item.id, item.saveId) } }\n", 1),
)

# A line that plays is painted anew in a new theme: Loom compares the names of its colours only.
LOOM_EDITS = (
    (LOOM_LINE,
     "    private var paintedTint: ColorRef?\n",
     "    private var paintedTint: ColorRef?\n    private var paintedTheme: AnyHashable? // pluma\n", 1),
    (LOOM_LINE,
     "        if paintedValid, paintedTint == s.tint,",
     "        if paintedValid, paintedTheme == AnyHashable(theme.identity), paintedTint == s.tint,", 1),
    (LOOM_LINE,
     "            paintedTint = s.tint\n",
     "            paintedTint = s.tint\n            paintedTheme = AnyHashable(theme.identity)\n", 1),
    (LOOM_LIBRARIES,
     "    public static let declarations: [LoomLibrary] = [\n",
     "    public static let declarations: [LoomLibrary] = [\n        plumaMusic,\n        plumaMusicAttach,\n        plumaMusicApp,\n        plumaMoment,\n", 1),
)

APP_EDITS = (
    (APP_ACTIONS, "import NewsUI\n", "import NewsUI\nimport PlumaMusicUI\nimport AudioPlayerCore\n", 1),
    (LOOM_INSTALL, "import StoriesUI\n", "import StoriesUI\nimport PlumaMusicUI\n", 1),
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
     "    AppActions.register(.plumaMusicShare) { context, media in\n"
     "        if let modal = ShareModalController(PlumaMusicShareObject(context, media: media)) {\n"
     "            showModal(with: modal, for: context.window)\n"
     "        }\n"
     "    }\n"
     "    AppActions.register(.plumaMusicSend) { context, track in\n"
     "        if let modal = ShareModalController(PlumaMusicShareObject(context, media: TelegramMediaPlumaTrack(track: track, startTimestamp: nil))) {\n"
     "            showModal(with: modal, for: context.window)\n"
     "        }\n"
     "    }\n"
     "    AppActions.register(.plumaMusicShowClip) { context, input in\n"
     "        guard let context = context as? AccountContext else { return }\n"
     "        let (file, track) = input\n"
     "        let id = MessageId(peerId: context.peerId, namespace: Namespaces.Message.Local, id: Int32(truncatingIfNeeded: track.id & 0x7fffffff))\n"
     "        let message = Message(file, stableId: UInt32(truncatingIfNeeded: id.id), messageId: id)\n"
     "        showGalleryMedia(context: context, medias: [file], parent: message, firstIndex: 0)\n"
     "    }\n"
     "    AppActions.register(.plumaMusicOpenMessage) { context, message in PlumaMusic.openMessage(message, context: context) }\n"
     "    AppActions.register(.plumaMusicIsAvailable) { context, _ in PlumaMusic.isAvailable(context: context) }\n"
     "    AppActions.register(.plumaMusicTryMoment) { context, input in PlumaMusic.tryMoment(context: context, track: input.0, position: input.1) }\n"
     "    AppActions.register(.plumaMusicEndTrying) { context, _ in PlumaMusic.endTrying(context: context) }\n"
     "    AppActions.register(.plumaMusicListened) { context, _ in PlumaMusic.listened(context: context) }\n"
     "    AppActions.register(.plumaMusicListening) { context, peerId in PlumaMusic.listening(context: context, peerId: peerId) }\n"
     "    AppActions.register(.plumaMusicPlay) { context, track in PlumaMusic.play(context: context, track: track) }\n"
     "    AppActions.register(.plumaMusicOpenPlayer) { context, _ in PlumaMusic.openPlayer(context: context) }\n"
     "    AppActions.register(.plumaMusicAttach) { context, interaction in\n"
     "        PlumaMusic.attach(context: context, isSingle: interaction.presentation.slowMode != nil, send: { [weak interaction] media, comment in\n"
     "            guard let interaction else { return }\n"
     "            if !comment.isEmpty {\n"
     "                _ = Sender.enqueue(input: ChatTextInputState(inputText: comment), context: context, peerId: interaction.peerId, replyId: nil, threadId: interaction.chatLocation.threadId).start()\n"
     "            }\n"
     "            // One by one: tracks have no album of their own, and the server takes none.\n"
     "            for item in media {\n"
     "                interaction.sendMedias([item], ChatTextInputState(), false, nil, false, nil, false, nil, false)\n"
     "            }\n"
     "        })\n"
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
    # The section takes the whole of a window of two columns, and gives way to
    # what opens in the column of the chats.
    (MAIN_VIEW,
     "        layoutDisposable.set(context.layoutValue.start(next: { [weak self] state in\n            guard let `self` = self else {\n                return\n            }\n",
     "        music.leave = { [weak self] in // pluma\n"
     "            guard let self else { return }\n"
     "            self.tabController.select(index: self.chatIndex)\n"
     "        }\n"
     "        layoutDisposable.set(context.layoutValue.start(next: { [weak self] state in\n            guard let `self` = self else {\n                return\n            }\n"
     "            self.music.setWide(state == .dual) // pluma\n", 1),
    (MAIN_VIEW,
     "        defer { entertainmentSidebarNavigationChanged?() }\n",
     "        defer { entertainmentSidebarNavigationChanged?() }\n        music.rootWillChange() // pluma\n", 1),
    # From the settings to another tab: their page is closed, nothing is opened in its place.
    (MAIN_VIEW,
     "            } else {\n                settingsReturn.clear()\n",
     "            } else {\n                settingsReturn.clear()\n"
     "                music.isRootReturning = true // pluma\n"
     "                defer { music.isRootReturning = false }\n", 1),
    (LOOM_INSTALL,
     "    libraries.implementAction(\"ui.confirm\") { args, call in\n",
     "    PlumaMusic.implement(libraries, account: { account($0) }) // pluma\n"
     "    libraries.implementAction(\"ui.confirm\") { args, call in\n", 1),
    (MAIN_VIEW,
     "        newsTabDisposable.dispose()\n",
     "        newsTabDisposable.dispose()\n        musicTabDisposable.dispose() // pluma\n", 1),
)

EDITS = PLAYER_EDITS + CHAT_QUEUE_EDITS + BAR_EDITS + LIST_EDITS + LOOM_EDITS + APP_EDITS

"""The Music section's edits of upstream's files where a chat, its lists and the
rest of the app show it (tasks 149-155 of the server repository, ADR 0077
sections 9 to 11): (file, old, new, count). What they call is in music/macos,
music/macos-chat (a part of ChatUI) and music/macos-share (a part of ShareUI).
"""

CHAT = "packages/ChatUI/Sources/ChatUI"
AUDIO_ITEM = f"{CHAT}/ChatCompactMediaAudioItem.swift"
AUDIO_DRAWN = f"{CHAT}/ChatLoomDrawnAudio.swift"
AUDIO_LIVE = f"{CHAT}/ChatLoomDrawnAudioLive.swift"
AUDIO_DOCUMENT = f"{CHAT}/Loom/chat.history.drawn.audio.loom"
TEXT_ENTRY = f"{CHAT}/ChatCompactTextEntry.swift"
FORWARD = f"{CHAT}/ChatCompactForward.swift"
CARD = f"{CHAT}/WPLayout.swift"
CARD_DRAWN = f"{CHAT}/ChatLoomDrawnWebpage.swift"
CARD_ACTIONS = f"{CHAT}/ChatLoomDrawnRichActions.swift"
ATTACH_MENU = f"{CHAT}/ChatInputAttachView.swift"
PULL_TEXT = "packages/MessageTextUtils/Sources/MessageTextUtils/PullText.swift"
SHARE = "packages/ShareUI/Sources/ShareUI"
SHARE_PACKAGE = "packages/ShareUI/Package.swift"
SHARE_CONTROLLER = f"{SHARE}/ShareModalController.swift"
SHARE_LIBRARY = f"{SHARE}/ShareModalLoomLibrary.swift"
SHARE_OBJECTS = f"{SHARE}/ShareObjects.swift"
SHARE_DOCUMENT = f"{SHARE}/Loom/share.modal.loom"
TITLE = f"{CHAT}/ChatHeaderBubblesView.swift"
TITLE_LIBRARY = f"{CHAT}/ChatHeaderTitleLoomLibrary.swift"
TITLE_DOCUMENT = f"{CHAT}/Loom/chat.header.part.title.loom"
CHAT_LIST = "packages/ChatListUI/Sources/ChatListUI/Loom/chatlist.list.loom"
PROFILE = "packages/PeerInfoUI/Sources/PeerInfoUI/PeerInfoProfileHeader.swift"
PROFILE_MUSIC = "packages/PeerInfoUI/Sources/PeerInfoUI/PeerInfoProfileMusic.swift"
SETTINGS = "packages/SettingsUI/Sources/SettingsUI"
PRIVACY = f"{SETTINGS}/PrivacySecurityLoomLibrary.swift"
PRIVACY_DOCUMENT = f"{SETTINGS}/Loom/settings.privacy.loom"
PRIVACY_KIND = f"{SETTINGS}/SelectivePrivacySettingsController.swift"
PRIVACY_SCREEN = f"{SETTINGS}/SelectivePrivacyLoomLibrary.swift"
SETTINGS_DATA = f"{SETTINGS}/SettingsRootData.swift"
LINKS = "Telegram-Mac/utils/InAppLinks.swift"
SETTINGS_SEARCH = f"{SETTINGS}/SettingsSearchableItems.swift"
DATA_DOCUMENT = "packages/DataUsageUI/Sources/DataUsageUI/Loom/settings.data_storage.loom"
SHARED_LIST = "packages/PeerMediaUI/Sources/PeerMediaUI/PeerMediaListPresentation.swift"

# The bubble of a track (task 150): the bubble of a music file with the catalog's
# names and cover, the cover its button, and the line of progress under it.
BUBBLE_EDITS = (
    (AUDIO_ITEM, "    let file: TelegramMediaFile\n    let kind: ChatLoomDrawnAudio.Kind\n",
     "    let file: TelegramMediaFile\n"
     "    // pluma: the track of the Music section, and whether its line shows: always with a moment, else while it plays.\n"
     "    let plumaTrack: TelegramMediaPlumaTrack?\n"
     "    private(set) var plumaShowsLine: Bool\n"
     "    let kind: ChatLoomDrawnAudio.Kind\n", 1),
    (AUDIO_ITEM, "forwardType == nil || render == .list || message.media.first is TelegramMediaFile,",
     "forwardType == nil || render == .list || message.media.first is TelegramMediaFile || message.plumaTrackMedia != nil, // pluma\n             ", 1),
    (AUDIO_ITEM, "              let file = message.media.first as? TelegramMediaFile, file.isMusic || file.isInstantVideo,\n",
     "              let file = message.media.first as? TelegramMediaFile ?? message.plumaTrackMedia?.track.placeholderFile, file.isMusic || file.isInstantVideo, // pluma\n", 1),
    (AUDIO_ITEM,
     "        let parameters = ChatMediaLayoutParameters.layout(for: file, isWebpage: false, chatInteraction: interaction,\n",
     "        var parameters = ChatMediaLayoutParameters.layout(for: file, isWebpage: false, chatInteraction: interaction,\n", 1),
    (AUDIO_ITEM,
     "        if let round = parameters as? ChatMediaVideoMessageLayoutParameters, canTranscribeMessage(message, context: context) {\n",
     "        let plumaTrack = message.plumaTrackMedia\n"
     "        if let plumaTrack { // pluma\n"
     "            parameters = PlumaMusicBubble.parameters(parameters, track: plumaTrack.track)\n"
     "        }\n"
     "        self.plumaTrack = plumaTrack\n"
     "        self.plumaShowsLine = plumaTrack?.startTimestamp != nil\n"
     "        if let round = parameters as? ChatMediaVideoMessageLayoutParameters, canTranscribeMessage(message, context: context) {\n", 1),
    (AUDIO_ITEM,
     "        let measured = Self.measure(size.width, parameters: parameters,",
     "        let measured = Self.measure(size.width, plumaLine: plumaTrack.map { $0.startTimestamp != nil }, parameters: parameters,", 1),
    (AUDIO_ITEM,
     "                Self.measure(width, parameters: self.parameters,",
     "                Self.measure(width, plumaLine: self.plumaTrack != nil ? self.plumaShowsLine : nil, parameters: self.parameters,", 1),
    (AUDIO_ITEM, "    private static func measure(_ width: CGFloat, parameters:",
     "    // pluma: `plumaLine`: nil for a music file, else whether the track's line shows.\n"
     "    private static func measure(_ width: CGFloat, plumaLine: Bool?, parameters:", 1),
    (AUDIO_ITEM,
     "            let size = CGSize(width: max(measuredCaption?.size.width ?? 0, music.makeLabelsForWidth(labelWidth)) + 50, height: 40)\n",
     "            var size = CGSize(width: max(measuredCaption?.size.width ?? 0, music.makeLabelsForWidth(labelWidth)) + 50, height: 40)\n"
     "            if let plumaLine { // pluma\n"
     "                size.width = max(size.width, min(PlumaMusicBubble.minWidth, block))\n"
     "                size.height = plumaLine ? PlumaMusicBubble.heightWithLine : 40\n"
     "            }\n", 1),
    (AUDIO_ITEM,
     "            var dateBelow = music.durationLayout.layoutSize.width + 50 + right.width + Geometry.dateGap > size.width\n",
     "            // pluma: under the line there is only its time, and the date at its right.\n"
     "            var dateBelow = (plumaLine == true ? 40 : music.durationLayout.layoutSize.width) + 50 + right.width + Geometry.dateGap > size.width\n", 1),
    (AUDIO_ITEM,
     "    override func makeSize(_ width: CGFloat, oldWidth: CGFloat) -> Bool {\n        if width != layoutWidth {\n",
     "    // pluma: the track of this message is in the player, or no longer.\n"
     "    func plumaPlayerChanged(isIn: Bool) {\n"
     "        let shows = isIn || plumaTrack?.startTimestamp != nil\n"
     "        guard plumaTrack != nil, shows != plumaShowsLine else { return }\n"
     "        plumaShowsLine = shows\n"
     "        let width = layoutWidth\n"
     "        layoutWidth = -1\n"
     "        _ = makeSize(width, oldWidth: width)\n"
     "        noteHeightOfRow(animated: true)\n"
     "        ChatLoomDrawnRichTextRefresh.invalidate(self)\n"
     "    }\n"
     "\n"
     "    override func makeSize(_ width: CGFloat, oldWidth: CGFloat) -> Bool {\n        if width != layoutWidth {\n", 1),
    (AUDIO_ITEM,
     "        guard rendered else { return nil }\n        if let caption, let frame = geometry.caption {\n",
     "        guard rendered else { return nil }\n"
     "        if plumaTrack != nil { // pluma\n"
     "            result.addPlumaLine(parameters.presentation, size: geometry.media.size, isShown: plumaShowsLine)\n"
     "        }\n"
     "        if let caption, let frame = geometry.caption {\n", 1),
    (AUDIO_DRAWN,
     "        let center = floorToScreenPixels(item.presentation.scaleFactor, size.height / 2.0)\n        let name = parameters.nameLayout\n",
     "        let center = floorToScreenPixels(item.presentation.scaleFactor, min(40, size.height) / 2.0) // pluma: the line is under the names\n"
     "        let name = parameters.nameLayout\n", 1),
    (AUDIO_DRAWN,
     "            \"cover\": .string(live?.cover(message: message, file: file) ?? \"\"),\n",
     "            \"cover\": .string((message.plumaTrackMedia.flatMap { live?.plumaCover($0, message: message) } ?? live?.cover(message: message, file: file)) ?? \"\"), // pluma\n", 1),
    (AUDIO_LIVE,
     "        subscribeStatus(entry)\n        autoDownload(entry)\n",
     "        subscribeStatus(entry)\n"
     "        if message.plumaTrackMedia == nil { // pluma: a track has no file of its own to load\n"
     "            autoDownload(entry)\n"
     "        }\n", 1),
    (AUDIO_LIVE,
     "        var fields = record(kind: entry.kind, parameters: entry.parameters, item: item, message: entry.message, file: entry.file,\n",
     "        if let item = item as? ChatCompactMediaAudioItem, item.plumaTrack != nil { // pluma\n"
     "            let state = songState(entry.message)\n"
     "            item.plumaPlayerChanged(isIn: state != nil && state != .stoped)\n"
     "            guard tracked[entry.id] === entry else { return }\n"
     "        }\n"
     "        var fields = record(kind: entry.kind, parameters: entry.parameters, item: item, message: entry.message, file: entry.file,\n", 1),
    (AUDIO_LIVE,
     "            _ = parameters\n        case .file:\n",
     "            _ = parameters\n"
     "            if let media = message.plumaTrackMedia { // pluma\n"
     "                fields[\"bars\"] = nil\n"
     "                fields.merge(ChatLoomDrawnAudio.plumaPlayback(media, song: song, isPaused: player?.state.status == .paused)) { _, new in new }\n"
     "            }\n"
     "        case .file:\n", 1),
    (AUDIO_LIVE,
     "    func cover(message: Message, file: TelegramMediaFile) -> String {\n        images.cover(message: message, file: file)\n    }\n",
     "    func cover(message: Message, file: TelegramMediaFile) -> String {\n        images.cover(message: message, file: file)\n    }\n"
     "\n"
     "    func plumaCover(_ media: TelegramMediaPlumaTrack, message: Message) -> String { // pluma\n"
     "        images.plumaCover(media, message: message, context: context)\n"
     "    }\n", 1),
    (AUDIO_LIVE,
     "    func transcribe(_ glyph: LocalAnimatedSticker) -> String {\n        Self.glyphPrefix + glyph.rawValue\n    }\n",
     "    func transcribe(_ glyph: LocalAnimatedSticker) -> String {\n        Self.glyphPrefix + glyph.rawValue\n    }\n"
     "\n"
     "    func plumaStore(_ key: String, _ source: @escaping (CGFloat) -> LoomMessageImages.Source) -> String { // pluma\n"
     "        let name = ChatLoomDrawnAudioLive.prefix + key\n"
     "        if references.count >= 2048 { references.removeAll(keepingCapacity: true) }\n"
     "        references[name] = source\n"
     "        return name\n"
     "    }\n", 1),
    (AUDIO_DOCUMENT,
     "                if v.bars {\n                    AudioBars(a: a, v: v)\n                }\n            }.frame(width: 40, height: 40)\n        }\n",
     "                if v.bars {\n                    AudioBars(a: a, v: v)\n                }\n"
     "                if a.tk {\n                    PlumaTrackButton(v: v)\n                }\n"
     "            }.frame(width: 40, height: 40)\n        }\n"
     "        if a.ln {\n            PlumaTrackLine(a: a, v: v)\n        }\n", 1),
    (AUDIO_DOCUMENT,
     "component AudioMusic(a, v) {\n",
     "component PlumaTrackButton(v) {\n"
     "    ZStack {\n"
     "        Circle().fill(\"#000000@0.38\").frame(width: 40, height: 40)\n"
     "        if v.pg == \"wait\" {\n"
     "            Spinner().color(\"#ffffff\").frame(width: 20, height: 20)\n"
     "        } else if v.pg == \"pause\" {\n"
     "            HStack(spacing: 4) {\n"
     "                Rect().fill(\"#ffffff\").cornerRadius(1.5).frame(width: 4, height: 14)\n"
     "                Rect().fill(\"#ffffff\").cornerRadius(1.5).frame(width: 4, height: 14)\n"
     "            }\n"
     "        } else {\n"
     "            Path(\"M2 1.6 C2 0.5 3.1 -0.1 4 0.5 L13.6 6.9 C14.4 7.4 14.4 8.6 13.6 9.1 L4 15.5 C3.1 16.1 2 15.5 2 14.4 Z\")\n"
     "                .fill(\"#ffffff\").frame(width: 16, height: 16).offset(x: 1)\n"
     "        }\n"
     "    }.frame(width: 40, height: 40)\n"
     "}\n"
     "\n"
     "component PlumaTrackLine(a, v) {\n"
     "    ZStack(alignment: .topLeading) {\n"
     "        Rect().background(a.lb).frame(width: a.lw, height: a.lh).cornerRadius(a.lh / 2)\n"
     "        Rect().background(a.lf).frame(width: max(a.lh, a.lw * v.pr), height: a.lh).cornerRadius(a.lh / 2).animation(duration: 0.2, curve: \"linear\")\n"
     "    }.frame(width: a.lw, height: a.lh).offset(x: a.lx, y: a.ly)\n"
     "    Text(v.tx).font(size: 11, weight: .medium).monospaced(\"digits\").color(a.tc2).lineLimit(1).offset(x: a.lx, y: a.ty)\n"
     "}\n"
     "\n"
     "component AudioMusic(a, v) {\n", 1),
    (FORWARD,
     "    static func showsMusicForward(_ message: Message) -> Bool {\n",
     "    static func showsMusicForward(_ message: Message) -> Bool {\n"
     "        if message.plumaTrackMedia != nil { return message.forwardInfo != nil } // pluma: the server keeps who a track is from\n", 1),
)

# The card of an album or a playlist: the app's card of a link (task 150).
CARD_EDITS = (
    (TEXT_ENTRY,
     "        message.text.isEmpty && (game(message) != nil || ",
     "        message.text.isEmpty && (game(message) != nil || PlumaMusicBubble.card(message) != nil || ", 1),
    (TEXT_ENTRY,
     "    static func webpage(_ message: Message, allowsPreview: Bool) -> Webpage? {\n",
     "    static func webpage(_ message: Message, allowsPreview: Bool) -> Webpage? {\n"
     "        if let card = PlumaMusicBubble.card(message) { return .content(card) } // pluma\n", 1),
    (CARD,
     "        return parent.anyMedia as! TelegramMediaWebpage\n",
     "        if isPlumaMusic { // pluma\n"
     "            return TelegramMediaWebpage(webpageId: MediaId(namespace: 0, id: Int64(parent.stableId)), content: .Loaded(content))\n"
     "        }\n"
     "        return parent.anyMedia as! TelegramMediaWebpage\n", 1),
    (CARD,
     "    public var action_text:String? {\n",
     "    public var action_text:String? {\n"
     "        if isPlumaMusic { return PlumaMusicBubble.openText } // pluma\n", 1),
    (CARD,
     "        if openUniqueGift(morphSource: morphSource) {\n            return\n        }\n",
     "        if openUniqueGift(morphSource: morphSource) {\n            return\n        }\n"
     "        if isPlumaMusic { // pluma\n"
     "            PlumaMusicBubble.open(parent, context: context)\n"
     "            return\n"
     "        }\n", 1),
    (CARD_DRAWN,
     "                let reference = layout.parent.adAttribute != nil ? ImageMediaReference",
     "                let reference = layout.parent.adAttribute != nil || layout.isPlumaMusic ? ImageMediaReference", 1),
    (CARD_ACTIONS,
     "    static func article(_ layout: WPArticleLayout) -> Bool {\n",
     "    static func article(_ layout: WPArticleLayout) -> Bool {\n"
     "        if layout.isPlumaMusic { // pluma\n"
     "            layout.invokeAction()\n"
     "            return true\n"
     "        }\n", 1),
)

# What a message of the section is called where only its text shows, and a track
# in the list of a chat's music.
TEXT_EDITS = (
    (PULL_TEXT,
     "        case _ as TelegramMediaUnsupported:\n",
     "        case let music as PlumaMusicMedia: // pluma\n"
     "            let kind = music is TelegramMediaPlumaTrack ? \"🎵 \" : (music is TelegramMediaPlumaAlbum ? \"💿 \" : \"🎶 \")\n"
     "            if messageText.isEmpty {\n"
     "                messageText = kind + plumaMusicMessageText(music, album: localizedString(\"Pluma.Music.Album\"), playlist: localizedString(\"Pluma.Music.Playlist\"))\n"
     "            } else {\n"
     "                messageText = kind + messageText\n"
     "            }\n"
     "        case _ as TelegramMediaUnsupported:\n", 1),
    (SHARED_LIST,
     "        let canSave = file != nil && !copyProtected(message, interface: interface)\n",
     "        let canSave = file.map { !($0.resource is EmptyMediaResource) } == true && !copyProtected(message, interface: interface) // pluma: a track is no file to keep\n", 1),
)

# The music picker of the paperclip, second after the gallery (task 151). Secret
# chats have no media of the section.
ATTACH_EDITS = (
    (ATTACH_MENU,
     "            if let shortcuts = chatInteraction.presentation.shortcuts, let peer = chatInteraction.peer, chatInteraction.presentation.chatMode == .history {\n",
     "            if chatInteraction.peerId.namespace != Namespaces.Peer.SecretChat, chatInteraction.mode.customChatContents == nil, AppActions.perform(.plumaMusicIsAvailable, context) == true { // pluma\n"
     "                items.append(ContextMenuItem(localizedString(\"Pluma.Music.Title\"), handler: {\n"
     "                    if let permissionText = permissionText(from: peer, for: .banSendMusic) {\n"
     "                        showModalText(for: context.window, text: permissionText)\n"
     "                    } else {\n"
     "                        AppActions.perform(.plumaMusicAttach, context, chatInteraction)\n"
     "                    }\n"
     "                }, itemImage: MenuAnimation.menu_music.value))\n"
     "            }\n"
     "\n"
     "            if let shortcuts = chatInteraction.presentation.shortcuts, let peer = chatInteraction.peer, chatInteraction.presentation.chatMode == .history {\n", 1),
)

# The window "Share" sends the section's music, and a track from a moment: the
# line between the list and the comment (task 152).
SHARE_EDITS = (
    (SHARE_PACKAGE, "    (\"AlertsUI\", \"../AlertsUI\"),\n", "    (\"AlertsUI\", \"../AlertsUI\"),\n    (\"AudioPlayerCore\", \"../AudioPlayerCore\"),\n", 1),
    (SHARE_CONTROLLER,
     "    guard let config = ShareModalLoomLibrary.make(\n",
     "    let share = PlumaMusicShareObject.replacing(share) // pluma\n"
     "    guard let config = ShareModalLoomLibrary.make(\n", 1),
    (SHARE_OBJECTS,
     "public class ShareMessageObject: ShareObject, ShareDeliveryProviding {\n    let messageIds: [MessageId]\n    private let message: Message\n",
     "public class ShareMessageObject: ShareObject, ShareDeliveryProviding {\n    let messageIds: [MessageId]\n    private let message: Message\n"
     "    var plumaMessage: Message { return message } // pluma\n", 1),
    (SHARE_LIBRARY,
     "        let libraries = LoomLibraries([LoomTelegramLibraries.share])\n",
     "        let libraries = LoomLibraries([LoomTelegramLibraries.share, LoomTelegramLibraries.plumaMoment]) // pluma\n"
     "        PlumaMusicMomentLibrary.implement(libraries, moment: (share as? PlumaMusicShareObject)?.moment)\n", 1),
    (SHARE_LIBRARY,
     "        guard !pickerClosed else { return }\n        pickerClosed = true\n",
     "        guard !pickerClosed else { return }\n        pickerClosed = true\n"
     "        (share as? PlumaMusicShareObject)?.moment?.finish() // pluma\n", 1),
    (SHARE_DOCUMENT, "import share\n", "import plumaMoment\nimport share\n", 1),
    (SHARE_DOCUMENT,
     "state highlighted = \"\"\n",
     "state highlighted = \"\"\n"
     "state moment = [\"shown\": false, \"on\": false, \"value\": 0, \"time\": \"\", \"length\": \"\"] from plumaMoment.state()\n", 1),
    (SHARE_DOCUMENT,
     "component ShareListRow(row) {\n",
     "component PlumaMomentBar() {\n"
     "    VStack(spacing: 0) {\n"
     "        Divider().fillWidth()\n"
     "        VStack(spacing: 6) {\n"
     "            HStack(spacing: 8) {\n"
     "                Checkbox(selected: moment.on)\n"
     "                Text(l10n(\"Pluma.Music.StartAt\")).font(size: 13).color(.text).lineLimit(1)\n"
     "                Text(moment.time).font(size: 13, weight: .medium).monospaced(\"digits\").color(moment.on ? \"accent\" : \"secondary\").id(\"momentTime\")\n"
     "                Spacer()\n"
     "                Text(moment.length).font(size: 12).monospaced(\"digits\").color(.secondary)\n"
     "            }.fillWidth().id(\"momentToggle\")\n"
     "                .accessibility(l10n(\"Pluma.Music.StartAt\"), value: moment.on ? moment.time : \"\", role: \"checkBox\")\n"
     "                .onTap { plumaMoment.toggle() }\n"
     "            Slider(moment.value, lineWidth: 4).linear([\"align\": \"center\", \"round\": true, \"radius\": 2])\n"
     "                .background(\"text@0.15\").tint(moment.on ? \"accent\" : \"grayIcon\").fillWidth().frame(height: 16)\n"
     "                .accessibility(l10n(\"Pluma.Music.SendFromMoment\"), role: \"slider\", value: moment.time).id(\"momentLine\")\n"
     "                .onChange { plumaMoment.move(newValue) }\n"
     "        }.padding(h: 14, top: 10, bottom: 8).fillWidth()\n"
     "    }.background(.card).fillWidth().id(\"moment\")\n"
     "}\n"
     "\n"
     "component ShareListRow(row) {\n", 1),
    (SHARE_DOCUMENT,
     "    }.fillWidth().grow().id(\"listScroll\")\n",
     "    }.fillWidth().grow().id(\"listScroll\")\n\n    if moment.shown { PlumaMomentBar() }\n", 1),
    # The field says that it searches, as the app's field of one chat does.
    (SHARE_DOCUMENT,
     "                    TokenField(l10n(placeholderKey), text: $tokenText, tokens: tokenItems(), failed: failedTokenIds)\n"
     "                        .id(\"tokenField\")\n"
     "                        .fillWidth()\n"
     "                        .onChange { emit(\"tokenTextChanged\", newValue) }\n"
     "                        .onRemove { emit(\"removeToken\", id) }\n",
     "                    HStack(spacing: 0, alignment: .top) {\n"
     "                        Svg(\"\"\"<svg viewBox=\"0 0 24 24\"><circle cx=\"10.500\" cy=\"10.500\" r=\"6.500\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.900\"/><path d=\"m15.500 15.500 5 5\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.900\" stroke-linecap=\"round\"/></svg>\"\"\").color(.grayIcon).frame(width: 16, height: 16).margin(leading: 9, top: 7).accessibility(\"\", role: \"none\").id(\"searchIcon\")\n"
     "                        TokenField(l10n(placeholderKey), text: $tokenText, tokens: tokenItems(), failed: failedTokenIds)\n"
     "                            .id(\"tokenField\")\n"
     "                            .grow()\n"
     "                            .onChange { emit(\"tokenTextChanged\", newValue) }\n"
     "                            .onRemove { emit(\"removeToken\", id) }\n"
     "                    }.background(.surface).cornerRadius(10).fillWidth()\n", 1),
)

# What a person listens to (task 154): the line under the name in the title of a
# chat, the mark in the list of chats, the strip of the profile.
LISTENING_EDITS = (
    (TITLE, "import InlineStickers\n", "import InlineStickers\nimport AudioPlayerCore // pluma\nimport TelegramContext\n", 1),
    (TITLE,
     "    private var peerView: PeerView?\n    private var story: ",
     "    // pluma: what the person of this chat listens to.\n"
     "    private let plumaListeningDisposable = MetaDisposable()\n"
     "    private var plumaListeningPeerId: PeerId?\n"
     "    private var plumaListening: PlumaMusicTrack?\n"
     "\n"
     "    private func updatePlumaListening() {\n"
     "        var peerId = peerView?.peerId\n"
     "        if peerId?.namespace != Namespaces.Peer.CloudUser || peerId == chatInteraction.interactionContext.peerId || chatInteraction.mode != .history {\n"
     "            peerId = nil\n"
     "        }\n"
     "        guard peerId != plumaListeningPeerId else { return }\n"
     "        plumaListeningPeerId = peerId\n"
     "        plumaListening = nil\n"
     "        plumaListeningDisposable.set((peerId.flatMap { AppActions.perform(.plumaMusicListening, chatInteraction.interactionContext, $0) } ?? .single(nil)).start(next: { [weak self] track in\n"
     "            guard let self, self.plumaListeningPeerId == peerId, self.plumaListening != track else { return }\n"
     "            self.plumaListening = track\n"
     "            self.updateStatusText(presentation: self.chatInteraction.presentation)\n"
     "        }))\n"
     "    }\n"
     "\n"
     "    private var peerView: PeerView?\n    private var story: ", 1),
    (TITLE,
     "        self.counters = counters\n        self.peerView = peerView\n",
     "        self.counters = counters\n        self.peerView = peerView\n        updatePlumaListening() // pluma\n", 1),
    (TITLE,
     "        let connectionText: String?\n        switch connectionStatus {\n",
     "        loomState.plumaListening = false // pluma\n"
     "        if let track = plumaListening, presentation.chatLocation.threadId == nil {\n"
     "            loomState.plumaListening = true\n"
     "            // The bars stand in the room of the first characters (chat.header.part.title.loom).\n"
     "            result = PeerStatusStringResult(result.title, .initialize(string: \"\\u{2003}\\u{2005}\" + plumaMusicListeningText(track), color: theme.colors.accent, font: .normal(.small)), presence: result.presence)\n"
     "        }\n"
     "\n"
     "        let connectionText: String?\n        switch connectionStatus {\n", 1),
    (TITLE,
     "        if let connectionText {\n            result = PeerStatusStringResult(",
     "        if let connectionText {\n            loomState.plumaListening = false // pluma\n            result = PeerStatusStringResult(", 1),
    (TITLE,
     "        titleScramble?.ticker.invalidate()\n        statusScramble?.ticker.invalidate()\n        statusDotsTimer?.invalidate()\n",
     "        plumaListeningDisposable.dispose() // pluma\n"
     "        titleScramble?.ticker.invalidate()\n        statusScramble?.ticker.invalidate()\n        statusDotsTimer?.invalidate()\n", 1),
    (TITLE_LIBRARY,
     "    var statusShown = false\n    var shimmer = false\n",
     "    var statusShown = false\n    var shimmer = false\n    var plumaListening = false // pluma\n", 1),
    (TITLE_LIBRARY,
     "            \"statusShown\": .bool(state.statusShown),\n",
     "            \"statusShown\": .bool(state.statusShown),\n            \"plumaListening\": .bool(state.plumaListening), // pluma\n", 1),
    (TITLE_DOCUMENT,
     "component HeaderTitle(p, width, ns) {\n",
     "component PlumaListeningBars(ink) {\n"
     "    HStack(spacing: 1.5, alignment: .bottom) {\n"
     "        for bar in range(3) key bar {\n"
     "            Rect().fill(ink).cornerRadius(1).frame(width: 2, height: [6, 9, 7][bar]).anchor(x: 0.5, y: 1)\n"
     "                .keyframes(scaleY: [0.35, 1], duration: [0.62, 0.48, 0.74][bar], repeat: true, autoreverse: true, curve: \"easeInOut\")\n"
     "        }\n"
     "    }.frame(width: 9, height: 9).accessibility(role: \"none\")\n"
     "}\n"
     "\n"
     "component HeaderTitle(p, width, ns) {\n", 1),
    (TITLE_DOCUMENT,
     "        if p.act.on == true {\n",
     "        if p.statusShown && p.plumaListening == true {\n"
     "            PlumaListeningBars(ink: \"accent\").margin(leading: p.baseX, top: p.statusY + 2).id(ns + \"listening\")\n"
     "        }\n"
     "        if p.act.on == true {\n", 1),
    (CHAT_LIST, "import motion\n", "import motion\nimport plumaMusicApp\n", 1),
    (CHAT_LIST,
     "state captionAppearance = 0 from",
     "state plumaListening = [:] from plumaMusicApp.listening(map(filter(rows.pinned + rows.rest, r => r.kind == \"chat\"), r => r.peerId))\n"
     "state captionAppearance = 0 from", 1),
    (CHAT_LIST,
     "component ChatTitleLine(chat, active) {\n",
     "component PlumaListeningMark(ink) {\n"
     "    HStack(spacing: 1.5, alignment: .bottom) {\n"
     "        for bar in range(3) key bar {\n"
     "            Rect().fill(ink).cornerRadius(1).frame(width: 2, height: [6, 10, 7][bar]).anchor(x: 0.5, y: 1)\n"
     "                .keyframes(scaleY: [0.35, 1], duration: [0.62, 0.48, 0.74][bar], repeat: !reduceMotion, autoreverse: true, curve: \"easeInOut\")\n"
     "        }\n"
     "    }.frame(width: 9, height: 10).margin(leading: 5).accessibility(l10n(\"Pluma.Music.ListeningTo\"), role: \"staticText\")\n"
     "}\n"
     "\n"
     "component ChatTitleLine(chat, active) {\n", 1),
    (CHAT_LIST,
     "        if chat.muted { Image(active ? \"icon.chatListMutedActive\" : \"icon.chatListMuted\").margin(leading: 4) }\n        if chat.monoforum {\n",
     "        if plumaListening[chat.peerId] == true { PlumaListeningMark(ink: active ? \"listSelectionText\" : \"accent\").id(\"listening-\" + chat.id) }\n"
     "        if chat.muted { Image(active ? \"icon.chatListMutedActive\" : \"icon.chatListMuted\").margin(leading: 4) }\n        if chat.monoforum {\n", 1),
    (PROFILE,
     "        return !editing && musicFile != nil\n    }\n",
     "        return !editing && (musicFile != nil || plumaTrack != nil)\n    }\n"
     "    // pluma: what the person listens to now stands in the strip of the profile's music.\n"
     "    private(set) var plumaTrack: PlumaMusicTrack?\n"
     "    private let plumaListeningDisposable = MetaDisposable()\n", 1),
    (PROFILE,
     "        if let peer = peer, threadData == nil, peer.hasVideo {\n",
     "        if !editing, threadId == nil, peerView.peerId.namespace == Namespaces.Peer.CloudUser { // pluma\n"
     "            plumaListeningDisposable.set((AppActions.perform(.plumaMusicListening, context, peerView.peerId) ?? .single(nil)).start(next: { [weak self] track in\n"
     "                guard let self, self.plumaTrack != track else { return }\n"
     "                self.plumaTrack = track\n"
     "                _ = self.makeSize(self.width, oldWidth: 0)\n"
     "                self.noteHeightOfRow(animated: true)\n"
     "                self.redraw(animated: true)\n"
     "            }))\n"
     "        }\n"
     "\n"
     "        if let peer = peer, threadData == nil, peer.hasVideo {\n", 1),
    (PROFILE,
     "        fetchPeerAvatar.dispose()\n        onlineMemberCountDisposable.dispose()\n",
     "        fetchPeerAvatar.dispose()\n        plumaListeningDisposable.dispose() // pluma\n        onlineMemberCountDisposable.dispose()\n", 1),
    (PROFILE,
     "    func openProfileMusic() {\n",
     "    func openProfileMusic() {\n"
     "        if let plumaTrack { // pluma\n"
     "            if peer?.id == context.peerId {\n"
     "                AppActions.perform(.plumaMusicOpenPlayer, context)\n"
     "            } else {\n"
     "                AppActions.perform(.plumaMusicPlay, context, plumaTrack)\n"
     "            }\n"
     "            return\n"
     "        }\n", 1),
    (PROFILE,
     "        if let musicFile = item.musicFile, !item.editing {\n            let music = profileMusic ?? PeerInfoProfileMusic()\n            profileMusic = music\n",
     "        if let musicFile = item.plumaTrack?.placeholderFile ?? item.musicFile, !item.editing { // pluma\n            let music = profileMusic ?? PeerInfoProfileMusic()\n            profileMusic = music\n"
     "            music.plumaIsListening = item.plumaTrack != nil\n", 1),
    (PROFILE_MUSIC,
     "    var changed: (() -> Void)?\n",
     "    var changed: (() -> Void)?\n    var plumaIsListening = false // pluma: the strip has what the person listens to\n", 1),
    (PROFILE_MUSIC, "file: self.playbackTrack?.file ?? file,", "file: self.plumaIsListening ? file : self.playbackTrack?.file ?? file,", 1),
    (PROFILE_MUSIC, "        if playbackTrack?.playing == true, let barColor {\n", "        if playbackTrack?.playing == true || plumaIsListening, let barColor { // pluma\n", 1),
)

# "What I'm listening to" in Privacy and Security: a key of its own (task 154).
PRIVACY_EDITS = (
    (PRIVACY_KIND, "    case savedMusic\n}\n", "    case savedMusic\n    case plumaListening // pluma\n}\n", 1),
    (PRIVACY, "birthday, savedMusic, forwards, voiceMessages\n\n    var kind", "birthday, savedMusic, plumaListening, forwards, voiceMessages // pluma\n\n    var kind", 1),
    (PRIVACY, "        case .savedMusic: return .savedMusic\n", "        case .savedMusic: return .savedMusic\n        case .plumaListening: return .plumaListening // pluma\n", 1),
    (PRIVACY, "        case .savedMusic: return \\.savedMusic\n", "        case .savedMusic: return \\.savedMusic\n        case .plumaListening: return \\.plumaListeningSettings // pluma\n", 1),
    (PRIVACY,
     "                \"savedMusic\": .string(stringForSelectiveSettings(settings: privacy.savedMusic)),\n",
     "                \"savedMusic\": .string(stringForSelectiveSettings(settings: privacy.savedMusic)),\n"
     "                \"plumaListening\": .string(privacy.plumaListening.map { stringForSelectiveSettings(settings: $0) } ?? \"\"), // pluma\n", 1),
    (PRIVACY, "\"birthday\", \"savedMusic\", \"forwards\",", "\"birthday\", \"savedMusic\", \"plumaListening\", \"forwards\",", 1),
    (PRIVACY_DOCUMENT, "\"savedMusic\": \"\", \"forwards\": \"\",", "\"savedMusic\": \"\", \"plumaListening\": \"\", \"forwards\": \"\",", 1),
    (PRIVACY_DOCUMENT,
     ".onTap { privacySecurity.openPrivacy(\"savedMusic\") }\n",
     ".onTap { privacySecurity.openPrivacy(\"savedMusic\") }\n"
     "            if p.plumaListening != \"\" {\n"
     "                RowSeparator()\n"
     "                ValueRow(id: \"plumaListening\", title: l10n(\"Pluma.Music.ListeningPrivacy\"), value: p.plumaListening, loading: pending, shimmerWidth: 60).onTap { privacySecurity.openPrivacy(\"plumaListening\") }\n"
     "            }\n", 1),
    (PRIVACY_SCREEN, "        case .savedMusic: return L.selectivePrivacy.savedMusic\n", "        case .savedMusic: return L.selectivePrivacy.savedMusic\n        case .plumaListening: return PlumaMusicPrivacy.title // pluma\n", 1),
    (PRIVACY_SCREEN, "        case .savedMusic: return .settingsPrivacySavedMusic\n", "        case .savedMusic, .plumaListening: return .settingsPrivacySavedMusic // pluma\n", 1),
    (PRIVACY_SCREEN, "        case .savedMusic: return nil\n", "        case .savedMusic, .plumaListening: return nil // pluma\n", 1),
    (PRIVACY_SCREEN, "        case .savedMusic: return \"savedMusic\"\n", "        case .savedMusic, .plumaListening: return \"savedMusic\" // pluma: the same screen\n", 1),
    (PRIVACY_SCREEN,
     "        case .forwards:\n            header = L.privacySettingsController.forwardsWhoCanForward\n",
     "        case .plumaListening: // pluma\n"
     "            header = PlumaMusicPrivacy.header\n"
     "            info = PlumaMusicPrivacy.info\n"
     "            disable = L.privacySettingsController.neverShareWith\n"
     "            enable = L.privacySettingsController.alwaysShareWith\n"
     "        case .forwards:\n            header = L.privacySettingsController.forwardsWhoCanForward\n", 1),
    (PRIVACY_SCREEN, "        case .presence, .profilePhoto, .bio, .birthday, .savedMusic, .gifts:\n", "        case .presence, .profilePhoto, .bio, .birthday, .savedMusic, .plumaListening, .gifts: // pluma\n", 1),
    (PRIVACY_SCREEN, "        case .bio, .birthday, .gifts, .savedMusic:\n", "        case .bio, .birthday, .gifts, .savedMusic, .plumaListening: // pluma\n", 1),
    (PRIVACY_SCREEN, "        case .savedMusic: return .savedMusic\n", "        case .savedMusic: return .savedMusic\n        case .plumaListening: return .plumaListening // pluma\n", 1),
    (SETTINGS_DATA,
     "            case .savedMusic:\n                privacy?.savedMusic = updated\n",
     "            case .savedMusic:\n                privacy?.savedMusic = updated\n            case .plumaListening: // pluma\n                privacy?.plumaListening = updated\n", 1),
    (SETTINGS_SEARCH,
     "                case .savedMusic:\n                    current = info.savedMusic\n",
     "                case .savedMusic:\n                    current = info.savedMusic\n                case .plumaListening: // pluma\n                    current = info.plumaListeningSettings\n", 1),
    (LINKS,
     "            case .savedMusic:\n                current = info.savedMusic\n",
     "            case .savedMusic:\n                current = info.savedMusic\n            case .plumaListening: // pluma\n                current = info.plumaListening ?? .enableEveryone(disableFor: [:])\n", 1),
)

# The music kept on this Mac in Data and Storage, apart from the cache (task 153).
STORAGE_EDITS = (
    (DATA_DOCUMENT, "import dataStorage\n", "import dataStorage\nimport plumaMusicApp\n", 1),
    (DATA_DOCUMENT,
     "state focus = \"\"\n",
     "state plumaMusic = [\"shown\": false, \"size\": \"\"] from plumaMusicApp.kept()\nstate focus = \"\"\n", 1),
    (DATA_DOCUMENT,
     ".onTap { dataStorage.open(\"network\") }\n        }\n",
     ".onTap { dataStorage.open(\"network\") }\n"
     "            if plumaMusic.shown {\n"
     "                RowSeparator()\n"
     "                Row(id: \"plumaMusic\") {\n"
     "                    RowTitle(text: l10n(\"Pluma.Music.DownloadedMusic\"))\n"
     "                    Spacer()\n"
     "                    if plumaMusic.size != \"\" { RowValue(text: plumaMusic.size).lineLimit(1).padding(leading: 16) }\n"
     "                    RowNext()\n"
     "                }.onTap { plumaMusicApp.openKept() }\n"
     "            }\n"
     "        }\n"
     "        if plumaMusic.shown { TableFooter(text: l10n(\"Pluma.Music.DownloadedMusicText\")) }\n", 1),
)

# The app's bar over the chats: a track of the section is sent from it, and its
# name opens the section's player (tasks 149 and 152).
BAR = "packages/AudioPlayerUI/Sources/AudioPlayerUI/InlineAudioPlayerView.swift"
BAR_DOCUMENT = "packages/AudioPlayerUI/Sources/AudioPlayerUI/Loom/audio.playerbar.loom"
BAR_TEST = "packages/AudioPlayerUI/Sources/AudioPlayerUI/Loom/audio.playerbar.test.loom"
FORWARD_EDITS = (
    (BAR,
     "        loomImages.replace([\"previous\": previousIcon, \"next\": nextIcon, \"close\": closeIcon, \"mode\": mode.image, \"volume\": volumeIcon, \"rate\": rateIcon])\n",
     "        let forwardIcon = plumaTrack == nil ? nil : images.image(.iconMessageActionPanelForward).precomposed(dim) // pluma\n"
     "        let forwardWidth = forwardIcon?.backingSize.width ?? 0\n"
     "        var barImages = [\"previous\": previousIcon, \"next\": nextIcon, \"close\": closeIcon, \"mode\": mode.image, \"volume\": volumeIcon, \"rate\": rateIcon]\n"
     "        barImages[\"forward\"] = forwardIcon\n"
     "        loomImages.replace(barImages)\n", 1),
    (BAR,
     "        controls.append(loomIcon(\"volume\", image: volumeIcon,",
     "        if let forwardIcon { // pluma\n"
     "            controls.append(loomIcon(\"forward\", image: forwardIcon, x: 0, label: localizedString(\"Pluma.Music.SendToChat\")))\n"
     "        }\n"
     "        controls.append(loomIcon(\"volume\", image: volumeIcon,", 1),
    (BAR,
     "            \"mode\": .double(modeWidth),\n",
     "            \"mode\": .double(modeWidth),\n            \"forward\": .double(forwardWidth), // pluma\n", 1),
    (BAR,
     "        case \"volume\": toggleMute()\n",
     "        case \"volume\": toggleMute()\n"
     "        case \"forward\": // pluma\n"
     "            if let plumaTrack, let context {\n"
     "                AppActions.perform(.plumaMusicSend, context, plumaTrack)\n"
     "            }\n", 1),
    (BAR,
     "    private func performLoomControl(_ control: String) {\n",
     "    // pluma: the section's track that plays, in this account's bar.\n"
     "    private var plumaTrack: PlumaMusicTrack? {\n"
     "        guard let controller = controller as? PlumaMusicTrackPlayer, context?.peerId == controller.context.peerId else { return nil }\n"
     "        return controller.currentTrack\n"
     "    }\n"
     "\n"
     "    private func performLoomControl(_ control: String) {\n", 1),
    # A track of the section: its cover before the name, the line in the colour of the app, no button of the speed.
    (BAR,
     "        controls.append(loomIcon(\"rate\", image: rateIcon, x: 0, label: L.voiceOver.commonPlaybackSpeed, menu: true))\n",
     "        let hasOneSpeed = controller.plumaHasOneSpeed // pluma\n"
     "        if !hasOneSpeed {\n"
     "            controls.append(loomIcon(\"rate\", image: rateIcon, x: 0, label: L.voiceOver.commonPlaybackSpeed, menu: true))\n"
     "        }\n", 1),
    (BAR,
     "            \"rate\": .double(rateIcon.backingSize.width),\n",
     "            \"rate\": .double(hasOneSpeed ? 0 : rateIcon.backingSize.width), // pluma\n"
     "            \"track\": .bool(hasOneSpeed),\n"
     "            \"cover\": .string(loomImages.plumaCoverName((controller as? PlumaMusicTrackPlayer)?.currentTrack?.cover, context: controller.context)),\n", 1),
    (BAR,
     "    private var images: [String: CGImage] = [:]\n",
     "    private var images: [String: CGImage] = [:]\n"
     "    // pluma: the cover of the section's track that plays.\n"
     "    private static let plumaCoverPrefix = \"playercover:\"\n"
     "    private let plumaCovers = LoomImagePipeline()\n"
     "    private var plumaCover: (name: String, image: TelegramMediaImage, postbox: Postbox)?\n"
     "\n"
     "    init() {\n"
     "        LoomMessageImages.register(plumaCovers, prefix: Self.plumaCoverPrefix) { [weak self] name, scale in\n"
     "            guard let cover = self?.plumaCover, cover.name == name else {\n"
     "                return .single(nil)\n"
     "            }\n"
     "            return .single(LoomMessageImages.photo(postbox: cover.postbox, reference: .standalone(media: cover.image), scale: scale))\n"
     "        }\n"
     "    }\n"
     "\n"
     "    func plumaCoverName(_ image: TelegramMediaImage?, context: any AccountContextProtocol) -> String {\n"
     "        guard let image = image.flatMap({ plumaMusicCover($0, pixels: 80) }) else {\n"
     "            return \"\"\n"
     "        }\n"
     "        let name = Self.plumaCoverPrefix + String(image.imageId.id)\n"
     "        plumaCover = (name, image, context.account.postbox)\n"
     "        return name\n"
     "    }\n", 1),
    (BAR,
     "    func handles(_ name: String) -> Bool { name.hasPrefix(\"playerbar:\") }\n",
     "    func handles(_ name: String) -> Bool { name.hasPrefix(\"playerbar:\") || plumaCovers.handles(name) } // pluma\n", 1),
    (BAR,
     "        update(name.split(separator: \":\").last.flatMap { images[String($0)] }, false)\n",
     "        if plumaCovers.handles(name) { // pluma\n"
     "            return plumaCovers.loadImage(name, size: size, scale: scale, update: update)\n"
     "        }\n"
     "        update(name.split(separator: \":\").last.flatMap { images[String($0)] }, false)\n", 1),
    (BAR_DOCUMENT,
     "    let textX = 74 + bar.previous + bar.next\n    let textWidth = max(0, w - (124 + bar.previous + bar.next + bar.dismiss + bar.rate + 10 + bar.volume + bar.mode))\n",
     "    let track = bar.track == true\n"
     "    let coverWidth = track ? 38 : 0\n"
     "    let textX = 74 + bar.previous + bar.next + coverWidth\n"
     "    let forward = bar.forward ?? 0\n"
     "    let textWidth = max(0, w - (124 + bar.previous + bar.next + coverWidth + bar.dismiss + bar.rate + 10 + bar.volume + bar.mode + (forward > 0 ? forward + 10 : 0)))\n", 1),
    (BAR_TEST,
     "test \"voice or video source can omit playlist and disable unavailable skip controls\" {\n",
     "test \"a track of the Music section has its cover and one speed\" {\n"
     "    handle(\"size\", args: [[\"width\": 600, \"height\": 40, \"lineY\": 38, \"lineHeight\": 2, \"thickness\": 2, \"expansion\": 0]])\n"
     "    handle(\"chrome\", args: [[\n"
     "        \"title\": \"Night Train\", \"artist\": \"The North Line\", \"artistColor\": \"#3d3d3d\", \"canOpen\": true, \"track\": true, \"cover\": \"\",\n"
     "        \"previous\": 16, \"next\": 16, \"dismiss\": 16, \"rate\": 0, \"volume\": 18, \"mode\": 18, \"forward\": 18, \"playLabel\": \"Pause\",\n"
     "        \"controls\": [\n"
     "            [\"id\": \"forward\", \"image\": \"\", \"w\": 18, \"h\": 18, \"label\": \"Send\", \"value\": \"\", \"enabled\": true, \"hover\": false, \"menu\": false],\n"
     "            [\"id\": \"volume\", \"image\": \"\", \"w\": 18, \"h\": 18, \"label\": \"Volume\", \"value\": \"\", \"enabled\": true, \"hover\": true, \"menu\": false],\n"
     "        ],\n"
     "    ]])\n"
     "    expect(element(\"cover\").exists && !element(\"rate\").exists)\n"
     "    expect(element(\"cover\").frame.x + element(\"cover\").frame.width <= element(\"track\").frame.x)\n"
     "    tap(\"cover\")\n"
     "    expectEvent(\"message\")\n"
     "}\n"
     "\n"
     "test \"voice or video source can omit playlist and disable unavailable skip controls\" {\n", 1),
    (BAR_DOCUMENT,
     "    let rateX = volumeX - 10 - bar.rate\n",
     "    let rateX = track ? volumeX : volumeX - 10 - bar.rate\n", 1),
    (BAR_DOCUMENT,
     "        if textWidth > 0 {\n            if artistFade.text",
     "        if track {\n"
     "            ZStack {\n"
     "                Rect().fill(\"text@0.08\").cornerRadius(6).frame(width: 30, height: 30)\n"
     "                if bar.cover != \"\" {\n"
     "                    Image(bar.cover).contentMode(\"fill\").frame(width: 30, height: 30).cornerRadius(6)\n"
     "                } else {\n"
     "                    Svg(\"\"\"<svg viewBox=\"0 0 24 24\"><path d=\"M9.200 18.100V6.700c0-.8.5-1.400 1.300-1.600l7.200-1.700c.9-.2 1.700.4 1.700 1.300v10.800c0 1.900-1.500 3.200-3.300 3.200-1.500 0-2.600-.9-2.600-2.300 0-1.500 1.200-2.400 2.700-2.700l1.500-.3V8.300l-6.700 1.600v9.200c0 1.900-1.500 3.200-3.300 3.200-1.500 0-2.600-.9-2.600-2.300 0-1.500 1.200-2.400 2.600-2.600z\" fill=\"currentColor\"/></svg>\"\"\").color(.grayIcon).frame(width: 16, height: 16)\n"
     "                }\n"
     "            }.frame(width: 30, height: 30).pressOpacity(0.8).accessibility(\"\", role: \"none\").onTap { emit(\"message\") }.margin(leading: textX - coverWidth, top: 5).id(\"cover\")\n"
     "        }\n"
     "        if textWidth > 0 {\n            if artistFade.text", 1),
    (BAR_DOCUMENT,
     "            .tint(fetching ? bar.fetchTint : .text)\n",
     "            .tint(fetching ? bar.fetchTint : (bar.track == true ? .accent : .text))\n", 1),
    (BAR_DOCUMENT,
     "(control.id == \"mode\" ? rateX - 10 - control.w :",
     "(control.id == \"mode\" ? rateX - 10 - control.w : control.id == \"forward\" ? rateX - (bar.mode > 0 ? 20 + bar.mode : 10) - control.w :", 1),
)

EDITS = (BUBBLE_EDITS + CARD_EDITS + TEXT_EDITS + ATTACH_EDITS + SHARE_EDITS + LISTENING_EDITS + PRIVACY_EDITS
         + STORAGE_EDITS + FORWARD_EDITS)

"""Pluma's edits of the app: features (task 122 of the server repository,
docs/tasks/122-macos-port/macos-features.md and its check).

What Pluma's server and decisions change in what the app offers: Premium and
its features for everybody while nothing is sold (ADR 0041), Telegram Business
(task 105), no Stars, gifts or ads, no AI message editor (task 079), on-device
speech by default, video quality (task 052), the login code screens of a server
that sends no SMS (task 076), the service account (task 080), "@all" in groups
(task 119), and neither Dictator nor Loom plugins in version 1 (the owner's
decision of 2026-12-09).

Where the app already gates a feature by the account's Premium flag, nothing is
edited: the server gives every user Premium and sends premium_purchase_blocked
(ADR 0041). Where it hides a Premium *feature* behind premium_purchase_blocked
(context.premiumIsBlocked, AccountContext.swift 368-370), the gate becomes
"blocked and not Premium", so a Pluma user gets what a Premium user of Telegram
gets; where it hides a purchase, it stays hidden.

Strings: the English catalog Telegram-Mac/en.lproj/Localizable.strings is
UTF-16 with a BOM and is the bundled text for every language; the other bundled
catalogs hold only Plugins.* keys, read for that prefix alone
(LocalizableExtension.swift 553-561), so Pluma's keys go into the English one
and their translations come with the server's language pack macos. Swift reads
strings through the generated Strings+<Target>.swift and Loom documents through
generatedLoomLocalizationKeys: after the edits the patch runs upstream's own
generator (python3 -B tools/l10n gen, AGENTS.md "Strings"), offline, which also
refuses a key or an accessor that does not exist. It runs once, after every
area's edits (ci/patch.py), as the call screens add a key too.
"""
import re

from plumatree import PatchError


def note(old, comment, new=None, after=False):
    """An edit with a `// pluma:` line above the anchor's first line, at its
    indentation; `new` replaces the anchor (default: the anchor itself)."""
    indent = old[:len(old) - len(old.lstrip(" "))]
    line = f"{indent}// pluma: {comment}\n"
    new = old if new is None else new
    return new + line if after else line + new


# --- Strings ----------------------------------------------------------------------

STRINGS = "Telegram-Mac/en.lproj/Localizable.strings"
STRINGS_ENTRY = re.compile(r'^"((?:[^"\\]|\\.)*)" = "((?:[^"\\]|\\.)*)";$', re.M)


def read_strings(tree, rel):
    data = tree.path(rel).read_bytes()
    if not data.startswith(b"\xff\xfe"):
        raise PatchError(f"{rel}: not UTF-16 LE with a BOM; upstream changed it")
    return data[2:].decode("utf-16-le")


def write_strings(tree, rel, text):
    # Through a link, as Tree.write: the build reads the file it names.
    tree.path(rel).resolve().write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))


def strings_values(tree):
    return {m.group(1): m.group(2) for m in STRINGS_ENTRY.finditer(read_strings(tree, STRINGS))}


# The service account (task 080, ADR 0048; Pluma iOS I-120, Desktop D-094):
# "support" under its name reads as Telegram's support; Pluma's is the server's
# own account. Shown by PeerStatusText.swift 101-102 and, below, the contacts.
STRINGS_REPLACED = (
    ('"Presence.Support" = "support";\n', '"Presence.Support" = "service account";\n'),
)


# Pluma's own keys: English here, other languages from the server's pack
# (server work). {name} is the app's name. Telegram here is the Telegram app:
# a login code reaches the person through it (task 076). The values follow the
# app's neighbouring texts: a code screen's text ends with " · [Edit]()", the
# link that changes the number (Login.New.Code.SmsInfo); a countdown is
# "%d:%@" as Login.willSendSms.
def pluma_strings(c):
    return (
        ("Pluma.Login.CheckTelegramTitle", "Check Telegram"),
        ("Pluma.Login.CheckTelegramText",
         f"We’ve sent the code for **%@** to your Telegram,\\nin a message from the {c.app_name} account · [Edit]()"),
        ("Pluma.Login.OpenTelegram", "Open Telegram"),
        ("Pluma.Login.NotDeliveredTitle", "Code didn’t reach Telegram"),
        ("Pluma.Login.NotDeliveredText",
         "The code for **%@** didn’t reach your Telegram. Let Telegram find you by your number: "
         "**Settings → Privacy and Security → Phone Number → Who can find me by my number? → Everybody**."
         "\\n\\nNo Telegram? Ask the administrator for the code and enter it here · [Edit]()"),
        ("Pluma.Login.OpenTelegramSettings", "Open Telegram settings"),
        ("Pluma.Login.SendAgainIn", "Send again in %d:%@"),
        ("Pluma.Login.SendAgain", "Send again"),
        ("Pluma.Login.AskAdministratorTitle", "Ask the administrator"),
        ("Pluma.Login.AskAdministratorText", f"Ask the {c.app_name} administrator for your code and enter it here."),
        ("Pluma.MentionAll.Title", "Mention everyone"),
        ("Pluma.MentionAll.Right", "Mention Everyone (@all)"),
        ("Pluma.MentionAll.Forbidden", "Only admins can mention everyone in this group."),
    )


PLUMA_STRINGS_HEAD = ("\n// pluma: Pluma's own texts (the login code screens of task 076, \"@all\" of task 119);\n"
                      "// other languages come with the server's language pack macos.\n")


def patch_strings(tree, c):
    text = read_strings(tree, STRINGS)
    for old, new in STRINGS_REPLACED:
        if text.count(old) != 1:
            raise PatchError(f"{STRINGS}: {text.count(old)} occurrences of {old.strip()!r}, expected 1; upstream changed it")
        text = text.replace(old, new)
    block = PLUMA_STRINGS_HEAD
    for key, value in pluma_strings(c):
        if f'"{key}" = ' in text:
            raise PatchError(f"{STRINGS}: {key} is already there; upstream took Pluma's key")
        block += f'"{key}" = "{value}";\n'
    if not text.endswith("\n"):
        raise PatchError(f"{STRINGS}: does not end with a line; upstream changed it")
    write_strings(tree, STRINGS, text + block)


def verify_strings(tree, c):
    values = strings_values(tree)
    for old, new in STRINGS_REPLACED:
        key, value = STRINGS_ENTRY.match(new.strip()).groups()
        if values.get(key) != value:
            raise PatchError(f"{STRINGS}: {key} is not Pluma's text")
    for key, value in pluma_strings(c):
        if values.get(key) != value:
            raise PatchError(f"{STRINGS}: {key} is missing or not Pluma's text")


# Accessors the edits use, by target: generated by tools/l10n gen (ci/patch.py).
GENERATED = (
    ("packages/ChatUI/Sources/ChatUI/Strings+ChatUI.swift",
     ("Pluma.MentionAll.Title", "Pluma.MentionAll.Forbidden")),
    ("packages/TelegramUtils/Sources/TelegramUtils/Strings+TelegramUtils.swift", ("Pluma.MentionAll.Right",)),
    ("packages/PeerModerationUI/Sources/PeerModerationUI/Strings+PeerModerationUI.swift", ("Pluma.MentionAll.Right",)),
    ("packages/ChatListUI/Sources/ChatListUI/Strings+ChatListUI.swift",
     ("Presence.Support", "Chat.Context.Peer.SendMessage")),
)


def verify_generated(tree):
    for rel, keys in GENERATED:
        text = tree.read(rel)
        for key in keys:
            if f'key: "{key}"' not in text:
                raise PatchError(f"{rel}: no accessor of {key} (tools/l10n gen not run?)")
    # The Loom documents' keys, listed by the generator per target.
    loom_keys = {"Pluma.Login.CheckTelegramTitle", "Pluma.Login.CheckTelegramText", "Pluma.Login.OpenTelegram",
                 "Pluma.Login.NotDeliveredTitle", "Pluma.Login.NotDeliveredText", "Pluma.Login.OpenTelegramSettings",
                 "Pluma.Login.SendAgainIn", "Pluma.Login.SendAgain", "Pluma.Login.AskAdministratorTitle",
                 "Pluma.Login.AskAdministratorText"}
    listed = tree.read("packages/AuthUI/Sources/AuthUI/Strings+AuthUI.swift")
    for key in sorted(loom_keys):
        if f'"{key}"' not in listed:
            raise PatchError(f"Strings+AuthUI.swift: {key} is not listed for the login screens")


# --- Premium for everyone ------------------------------------------------------------
# ADR 0041; Pluma iOS I-109, I-137; Desktop D-084.

PREMIUM_STATUS = "packages/PremiumStatusUI/Sources/PremiumStatusUI/PremiumStatusControl.swift"
SHARE_MODAL = "packages/ShareUI/Sources/ShareUI/ShareModalLoomLibrary.swift"
SEARCH_RESULTS = "packages/ChatListUI/Sources/ChatListUI/ChatListSearchLoomResults.swift"
NEWS_ROW = "packages/NewsUI/Sources/NewsUI/NewsPostCompactRecord.swift"
SETTINGS_DATA = "packages/SettingsUI/Sources/SettingsUI/SettingsRootData.swift"
QUICK_SWITCHER = "packages/QuickSwitcher/Sources/QuickSwitcher/QuickSwitcherLoomLibrary.swift"
STICKERS_PANEL = "packages/EntertainmentUI/Sources/EntertainmentUI/StickersPanelLoomLibrary.swift"
STICKER_VIEW = "packages/ChatUI/Sources/ChatUI/StickerMediaContentView.swift"
COMPACT_STICKER = "packages/ChatUI/Sources/ChatUI/ChatCompactStickerItem.swift"
CHAT_CONTROLLER = "packages/ChatUI/Sources/ChatUI/ChatController.swift"
READ_MENU = "packages/ChatUI/Sources/ChatUI/MessageReadMenuItem.swift"
SHOW_STATUS = "packages/PremiumUI/Sources/PremiumUI/PremiumShowStatusController.swift"
PRIVACY_UPSELL = "packages/PremiumUI/Sources/PremiumUI/Loom/premium.privacy_upsell.loom"
STICKER_PREVIEW = "packages/EntertainmentUI/Sources/EntertainmentUI/StickerPackPreviewLoomLibrary.swift"

STICKER_NOTE = "as a Premium user of Telegram (ADR 0041, task 058)."

PREMIUM_EDITS = (
    # The Premium star after every name: everybody has Premium and nobody can
    # buy it, as the other Pluma clients show none (iOS I-109, Desktop D-084).
    # PremiumStatusControl draws it from peer.isPremium alone (207, 226, 488,
    # 529, 538), and every caller that asks hasControl/controlSize/control
    # (WebappBrowserLoomLibrary, SelectPeersLoomLibrary, ChatListRowsLoomLibrary,
    # PollResultLoomLibrary, LoomUIInstall, ChatCompactChrome,
    # PeerInfoProfileHeader, ChatHeaderBubblesView, MessageReadMenuItem,
    # SettingsRootLoomLibrary) follows it.
    (PREMIUM_STATUS, "public final class StarsEffectLayer: SimpleLayer {\n",
     "// pluma: everybody has Premium and nobody can buy it (ADR 0041): no Premium star after a\n"
     "// name, as the other Pluma clients show none while Premium is not sold. Emoji statuses and\n"
     "// the verified, scam and fake marks are upstream's.\n"
     "private extension Peer {\n"
     "    var showsPremiumMark: Bool {\n"
     "        return false\n"
     "    }\n"
     "}\n"
     "\n"
     "public final class StarsEffectLayer: SimpleLayer {\n", 1),
    (PREMIUM_STATUS, "peer.isPremium", "peer.showsPremiumMark", 7),
    # The same star where it is drawn without PremiumStatusControl.
    (SHARE_MODAL,
     "            } else if peer.isPremium {\n"
     "                badge = \"icon.peerPremium\"\n"
     "            }\n"
     "            if peer.verificationIconFileId != nil {\n",
     "            }\n"
     "            // pluma: no Premium star (ADR 0041), as PremiumStatusControl.showsPremiumMark.\n"
     "            if peer.verificationIconFileId != nil {\n", 1),
    (SEARCH_RESULTS, "        if peer.isPremium { return .string(\"icon.peerPremium\") }\n",
     "        // pluma: no Premium star (ADR 0041), as PremiumStatusControl.showsPremiumMark.\n", 1),
    (NEWS_ROW, "        if peer.isPremium { return (\"\", \"icon.peerPremium\" + suffix, size) }\n",
     "        // pluma: no Premium star (ADR 0041), as PremiumStatusControl.showsPremiumMark.\n", 1),
    # Premium's limit of accounts (ADR 0041 §1: the limits are Premium's): with
    # premium_purchase_blocked upstream stops "Add account" and the quick
    # switcher at 3, though a Premium account may add a 4th
    # (SettingsRootActions.swift 222-225). The quick switcher reads the flags
    # before its signal, on the main queue (isPremium is a main-thread value,
    # AccountContext.swift 361).
    (SETTINGS_DATA, "    let effectiveLimit = context.premiumIsBlocked ? normalAccountsLimit : normalAccountsLimit + 1\n",
     note("    let effectiveLimit = context.premiumIsBlocked ? normalAccountsLimit : normalAccountsLimit + 1\n",
          "Premium's limit of accounts for everybody with Premium (ADR 0041).",
          "    let effectiveLimit = context.premiumIsBlocked && !context.isPremium ? normalAccountsLimit : normalAccountsLimit + 1\n"), 1),
    (QUICK_SWITCHER,
     "        let premiumIsBlocked = context.premiumIsBlocked\n        return context.sharedContext.activeAccountsWithInfo",
     "        // pluma: Premium's limit of accounts for everybody with Premium (ADR 0041).\n"
     "        let premiumIsBlocked = context.premiumIsBlocked && !context.isPremium\n"
     "        return context.sharedContext.activeAccountsWithInfo", 1),
    # Premium stickers (iOS I-108, Desktop D-083): upstream drops them from the
    # panel and turns their full-screen effect off for everybody under
    # premium_purchase_blocked (StickersPanelLoomLibrary.swift 477-498, 566-645;
    # StickerMediaContentView.swift 190, 197; ChatCompactStickerItem.swift 257;
    # ChatController.swift 9698). The recipient's noPremium stays upstream's.
    (STICKERS_PANEL, "            let premiumIsBlocked = context.premiumIsBlocked\n",
     note("            let premiumIsBlocked = context.premiumIsBlocked\n",
          "premium stickers in the panel for everybody with Premium (ADR 0041, task 058).",
          "            let premiumIsBlocked = context.premiumIsBlocked && !context.isPremium\n"), 1),
    (STICKER_VIEW, "                if media.isPremiumSticker, !context.premiumIsBlocked {\n",
     note("                if media.isPremiumSticker, !context.premiumIsBlocked {\n", STICKER_NOTE,
          "                if media.isPremiumSticker, !context.premiumIsBlocked || context.isPremium {\n"), 1),
    (STICKER_VIEW, "            if media.isPremiumSticker, !media.noPremium, !context.premiumIsBlocked, let parent = parent {\n",
     note("            if media.isPremiumSticker, !media.noPremium, !context.premiumIsBlocked, let parent = parent {\n", STICKER_NOTE,
          "            if media.isPremiumSticker, !media.noPremium, !context.premiumIsBlocked || context.isPremium, let parent = parent {\n"), 1),
    (COMPACT_STICKER, "        if file.isPremiumSticker, !context.premiumIsBlocked {\n",
     note("        if file.isPremiumSticker, !context.premiumIsBlocked {\n", STICKER_NOTE,
          "        if file.isPremiumSticker, !context.premiumIsBlocked || context.isPremium {\n"), 1),
    (CHAT_CONTROLLER, "                        if !file.noPremium, !context.premiumIsBlocked, file.isPremiumSticker {\n",
     note("                        if !file.noPremium, !context.premiumIsBlocked, file.isPremiumSticker {\n", STICKER_NOTE,
          "                        if !file.noPremium, !context.premiumIsBlocked || context.isPremium, file.isPremiumSticker {\n"), 1),
    # The read date without the Premium upsell (task 033, iOS I-059): with
    # empty read stats of a private chat, "Read" opens the screen that ends with
    # "Upgrade to Premium" (MessageReadMenuItem.swift 514-519); then the item is
    # plain text. The same screen is the profile's "show" of a hidden last seen
    # (PeerInfoProfileHeader.swift 1099-1104, 1763-1769): it keeps "Show my read
    # time / last seen", a privacy change the server serves, without the
    # purchase.
    (READ_MENU,
     "            if readState.isEmpty, !readState.isLoading(message, context: context), message.id.peerId.namespace == Namespaces.Peer.CloudUser, let peer = message.peers[message.id.peerId] {\n",
     "            // pluma: \"Read\" without the Premium upsell while Premium is not sold (task 033, iOS I-059).\n"
     "            if !context.premiumIsBlocked, readState.isEmpty, !readState.isLoading(message, context: context), message.id.peerId.namespace == Namespaces.Peer.CloudUser, let peer = message.peers[message.id.peerId] {\n", 1),
    (SHOW_STATUS,
     "        state: [\"readTime\": .bool(source == .read), \"peerName\": .string(peer._asPeer().compactDisplayTitle)],\n",
     "        // pluma: whether Premium is sold, for the screen's purchase part (ADR 0041).\n"
     "        state: [\"readTime\": .bool(source == .read), \"peerName\": .string(peer._asPeer().compactDisplayTitle), \"premiumBlocked\": .bool(context.premiumIsBlocked)],\n", 1),
    (PRIVACY_UPSELL, "state successNotice = \"\"\n", "state successNotice = \"\"\nstate premiumBlocked = false\n", 1),
    (PRIVACY_UPSELL,
     "        HStack(spacing: 10) {\n            Rect().background(.separator).frame(width: 60, height: 1)\n",
     "        // pluma: no \"Upgrade to Premium\" while Premium is not sold (ADR 0041).\n"
     "        if !premiumBlocked {\n"
     "        HStack(spacing: 10) {\n            Rect().background(.separator).frame(width: 60, height: 1)\n", 1),
    (PRIVACY_UPSELL,
     "            .pressScale(1.03).pressOpacity(1).margin(h: 20).onTap { emit(\"subscribe\") }.id(\"premium\")\n",
     "            .pressScale(1.03).pressOpacity(1).margin(h: 20).onTap { emit(\"subscribe\") }.id(\"premium\")\n        }\n", 1),
)

# Gates that need no edit: they follow the account's Premium flag, which the
# server sets for everybody.
PREMIUM_PINS = (
    # Premium sticker sending.
    (STICKER_PREVIEW, "!file.isPremiumSticker || context.isPremium,", 1),
    # The read date: no Premium gate, only the server's chat_read_mark_* and the
    # peer's privacy (canViewReadStats, MessageReadMenuItem.swift 540-618).
    (READ_MENU, "canViewReadStats", None),
)


# --- Telegram Business ----------------------------------------------------------------
# Task 105 (ADR 0067; iOS I-132, Desktop D-103): Business for everybody with
# Premium, and everybody has it. The row lives in the purchase block of
# Settings, hidden with it (settings.root.loom 313-324; SettingsRootActions.swift
# 115 resolves "business" only when showsPremium); it gets a block of its own.
# The Business page's "Do Not Hide Ads" (premium.boarding.loom 173-180) sends
# account.toggleSponsoredMessages, which Pluma does not serve: Pluma shows no
# ads. tg://settings/business/do-not-hide-ads then opens the page without that
# row (InAppLinks.swift 2132-2135).
SETTINGS_LOOM = "packages/SettingsUI/Sources/SettingsUI/Loom/settings.root.loom"
SETTINGS_ACTIONS = "packages/SettingsUI/Sources/SettingsUI/SettingsRootActions.swift"
BOARDING_LOOM = "packages/PremiumUI/Sources/PremiumUI/Loom/premium.boarding.loom"

BUSINESS_EDITS = (
    (SETTINGS_LOOM,
     "            SectionRow(id: \"gift\", title: l10n(\"AccountSettings.SendGift\"), image: \"settingsGiftPremium\", active: \"settingsGiftPremium\")\n"
     "            Gap(height: 20)\n"
     "        }\n",
     "            SectionRow(id: \"gift\", title: l10n(\"AccountSettings.SendGift\"), image: \"settingsGiftPremium\", active: \"settingsGiftPremium\")\n"
     "            Gap(height: 20)\n"
     "        } else if data.premium {\n"
     "            // pluma: Telegram Business for everybody with Premium, and everybody has it (ADR 0041,\n"
     "            // task 105); the rows that buy Premium, Stars and TON stay hidden while it is not sold.\n"
     "            SectionRow(id: \"business\", title: l10n(\"AccountSettings.TelegramBusiness\"), image: \"settingsBusiness\", active: \"settingsBusinessActive\")\n"
     "            Gap(height: 20)\n"
     "        }\n", 1),
    (SETTINGS_ACTIONS, "        case \"business\": return source.showsPremium ? .business : nil\n",
     "        // pluma: Business for everybody with Premium (task 105).\n"
     "        case \"business\": return source.showsPremium || source.isPremium ? .business : nil\n", 1),
    (BOARDING_LOOM,
     "    } else {\n"
     "        SectionGap()\n"
     "        Header(text: l10n(\"Business.SwitchAd.Title\"))\n"
     "        Card {\n"
     "            SwitchRow(title: l10n(\"Business.SwitchAd\"), on: data.adsEnabled, id: \"toggle_ads\")\n"
     "        }\n"
     "        Footer(text: l10n(\"Business.SwitchAd.Info\"))\n"
     "    }\n",
     "    }\n"
     "    // pluma: no \"Do Not Hide Ads\": Pluma shows no ads and the server does not serve\n"
     "    // account.toggleSponsoredMessages (ADR 0067 p. 7, task 105); its link opens the page alone.\n", 1),
)


# --- Boosts ----------------------------------------------------------------------------
# ADR 0041 §2 (iOS I-110, Desktop D-085): no channel or group needs boosts; the
# server answers premium.getBoostsStatus with level 0. Upstream's body stays as
# an unused private function, so no "will never be executed" warning.
BOOST_SUBJECT = "packages/BoostUI/Sources/BoostUI/BoostSubject.swift"
BOOST_EDITS = (
    (BOOST_SUBJECT,
     "public func requiredBoostSubjectLevel(subject: BoostSubject, group: Bool, context: any AccountContextProtocol, configuration: any BoostPremiumConfiguration) -> Int32 {\n",
     "// pluma: no channel or group needs boosts (ADR 0041, task 071): every level is 0.\n"
     "public func requiredBoostSubjectLevel(subject: BoostSubject, group: Bool, context: any AccountContextProtocol, configuration: any BoostPremiumConfiguration) -> Int32 {\n"
     "    return 0\n"
     "}\n"
     "\n"
     "private func telegramRequiredBoostSubjectLevel(subject: BoostSubject, group: Bool, context: any AccountContextProtocol, configuration: any BoostPremiumConfiguration) -> Int32 {\n", 1),
)


# --- Stars, TON, gifts, ads -------------------------------------------------------------
# Pluma sells no Premium, gifts or Stars (ADR 0041 §3); the server serves none
# of them. The shop and balance screens are closed where they are made, which
# covers every way to them (26 GiftingController and multigift calls, 31
# Star_ListScreen calls), and the visible ways are hidden.
GIFTING = "packages/StarsUI/Sources/StarsUI/GiftingController.swift"
PREMIUM_GIFTING = "packages/StarsUI/Sources/StarsUI/PremiumGiftingController.swift"
MULTIGIFT = "packages/StarsUI/Sources/StarsUI/MultiGiftPremium.swift"
STAR_LIST = "packages/StarsUI/Sources/StarsUI/Star_ListScreen.swift"
INPUT_ACTIONS = "packages/ChatUI/Sources/ChatUI/ChatInputActionsView.swift"
QR_LOOK = "packages/QrStudioUI/Sources/QrStudioUI/QrStudioLook.swift"
PROFILE_HEADER = "packages/PeerInfoUI/Sources/PeerInfoUI/PeerInfoProfileHeader.swift"
ATTACH_VIEW = "packages/ChatUI/Sources/ChatUI/ChatInputAttachView.swift"
MESSAGE_MENU = "packages/ChatUI/Sources/ChatUI/ChatMessageMenuItems.swift"
INTERFACE_STATE = "packages/ChatUI/Sources/ChatUI/ChatPresentationInterfaceState.swift"
IN_APP_LINKS = "Telegram-Mac/utils/InAppLinks.swift"

SHOP_GUARD = "    guard let environment = (context as? LoomUIContextProviding)?.loomUI else { return nil }\n"
GIFT_EDITS = (
    (GIFTING, SHOP_GUARD,
     "    // pluma: no gift shop: Pluma sells no gifts or Stars (ADR 0041 §3).\n"
     "    guard !context.premiumIsBlocked, let environment = (context as? LoomUIContextProviding)?.loomUI else { return nil }\n", 1),
    (PREMIUM_GIFTING, SHOP_GUARD,
     "    // pluma: no gifts of Premium: Pluma sells no Premium (ADR 0041 §3).\n"
     "    guard !context.premiumIsBlocked, let environment = (context as? LoomUIContextProviding)?.loomUI else { return nil }\n", 1),
    (MULTIGIFT,
     "public func multigift(context: any AccountContextProtocol, type: MultigiftType = .both, selected: [PeerId] = [], morphSource: (() -> NSView?)? = nil) {\n",
     "public func multigift(context: any AccountContextProtocol, type: MultigiftType = .both, selected: [PeerId] = [], morphSource: (() -> NSView?)? = nil) {\n"
     "    // pluma: no gifts: Pluma sells no Premium, gifts or Stars (ADR 0041 §3).\n"
     "    guard !context.premiumIsBlocked else {\n"
     "        return\n"
     "    }\n", 1),
    (STAR_LIST,
     "public func Star_ListScreen(context: any AccountContextProtocol, currency: CurrencyAmount.Currency = .stars, source: Star_ListScreenSource, analyticsContext: AnalyticsContext?, onPurchased: (() -> Void)? = nil) -> LoomModalController? {\n"
     + SHOP_GUARD,
     "public func Star_ListScreen(context: any AccountContextProtocol, currency: CurrencyAmount.Currency = .stars, source: Star_ListScreenSource, analyticsContext: AnalyticsContext?, onPurchased: (() -> Void)? = nil) -> LoomModalController? {\n"
     "    // pluma: no Stars or TON balance screens: the server serves no Stars (ADR 0041 §3).\n"
     "    guard !context.premiumIsBlocked, let environment = (context as? LoomUIContextProviding)?.loomUI else { return nil }\n", 1),
    # The gift button of the input (Saved Messages always has one,
    # ChatPresentationInterfaceState.swift 477-485), as Desktop D-049.
    (INPUT_ACTIONS, "            gift: value.hasGift && inputIsEmpty && chatInteraction.mode.customChatContents == nil,\n",
     "            // pluma: no gift button while gifts are not sold (Desktop D-049).\n"
     "            gift: value.hasGift && inputIsEmpty && chatInteraction.mode.customChatContents == nil && !chatInteraction.interactionContext.premiumIsBlocked,\n", 1),
    # The QR studio's gifts tab led to the gift shop (iOS I-110 availableKinds).
    (QR_LOOK, "        return [.color, .emoji, .gift]\n",
     "        // pluma: no gifts tab: it led to the gift shop (task 071).\n        return [.color, .emoji]\n", 1),
    # The profile's "Send Gift" (shown unless the user disallows all gifts; the
    # core sets [] when the server omits disallowed_gifts,
    # UpdateCachedPeerData.swift 449): its shop does not open.
    (PROFILE_HEADER, "                if cachedData.disallowedGifts != .All {\n",
     "                // pluma: no \"Send Gift\": Pluma sells no gifts (ADR 0041 §3), the gift shop does not open.\n"
     "                if cachedData.disallowedGifts != .All, !arguments.context.premiumIsBlocked {\n", 1),
)

# Off already, by the server's configuration (pins).
GIFT_PINS = (
    (SETTINGS_DATA, "context.appConfiguration.getBoolValue(\"wallet_available\", orElse: false)", 1),
    (ATTACH_VIEW, "context.appConfiguration.getBoolValue(\"wallet_available\", orElse: false)", 1),
    (MESSAGE_MENU, "context.appConfiguration.getBoolValue(\"wallet_available\", orElse: false)", 1),
    (SETTINGS_DATA, "        let stars_purchase_blocked = context.appConfiguration.getBoolValue(\"stars_purchase_blocked\", orElse: true)\n", 1),
    (SETTINGS_LOOM, "        if !data.premiumBlocked {\n            SectionRow(id: \"premium\",", 1),
    (ATTACH_VIEW, "                if context.premiumLimits.show_premium_gift_in_attach_menu, !peer.isPremium, peer.isUser {\n", 1),
    (INTERFACE_STATE, "                if let cachedData = cachedData as? CachedChannelData, cachedData.flags.contains(.starGiftsAvailable) {\n", 1),
    (MESSAGE_MENU, "            if !context.premiumIsBlocked {\n                items.append(ContextMenuItem(L.chat.contextHideAd, handler: {\n", 1),
)


# --- Birthdays ---------------------------------------------------------------------------
# Task 020, variant A (iOS I-054…I-057, Desktop D-048…D-050): the banner opens
# the chat, not the gift shop. One birthday opens that chat; several show the
# menu of names its right click shows (loomMenuItems, 179-191), at the banner
# (AppMenu.show, as ChatListRowItem.swift 100-102). Its text says "Send
# Message", not "Send them a Gift.". The profile's birthday row offers no gift.
BIRTHDAY_ITEM = "packages/ChatListUI/Sources/ChatListUI/ChatListBirthdayItem.swift"
USER_INFO = "packages/PeerInfoUI/Sources/PeerInfoUI/UserInfoEntries.swift"
BIRTHDAY_EDITS = (
    (BIRTHDAY_ITEM,
     "        let context = self.context\n"
     "        multigift(context: context, selected: self.birthdays.map { $0.peer.id }, morphSource: morphSource)\n",
     "        // pluma: the banner opens the chat, not gifts, which Pluma does not sell (task 020, variant A):\n"
     "        // one birthday opens that chat, several show the menu of names that the right click shows.\n"
     "        let items = self.loomMenuItems()\n"
     "        if items.count == 1 {\n"
     "            items[0].handler?()\n"
     "        } else if let view = morphSource?(), let event = NSApp.currentEvent {\n"
     "            let menu = ContextMenu()\n"
     "            for item in items {\n"
     "                menu.addItem(item)\n"
     "            }\n"
     "            AppMenu.show(menu: menu, event: event, for: view)\n"
     "        } else {\n"
     "            items.first?.handler?()\n"
     "        }\n", 1),
    (BIRTHDAY_ITEM,
     "            info: .initialize(string: L.chatList.birthdayInfoNew(birthdays.count), color: theme.colors.grayText, font: .normal(.text)),\n",
     "            // pluma: \"Send Message\" instead of \"Send them a Gift.\" (task 020).\n"
     "            info: .initialize(string: L.chat.contextPeerSendMessage, color: theme.colors.grayText, font: .normal(.text)),\n", 1),
    (USER_INFO,
     "                        infoBlock.append(.birthday(sectionId: sectionId, text: birthday.formattedYears, birthday.isEligble, viewType: .singleItem))\n",
     "                        // pluma: no gift at the birthday: Pluma sells no gifts (task 020).\n"
     "                        infoBlock.append(.birthday(sectionId: sectionId, text: birthday.formattedYears, birthday.isEligble && !arguments.context.premiumIsBlocked, viewType: .singleItem))\n", 1),
)


# --- No AI message editor ---------------------------------------------------------------------
# Task 079 (iOS I-117 and its 13.5 entry, Desktop D-091, D-115): the editor is
# TranslateModalController in input mode (TranslateLoomLibrary.swift 398-399),
# sending messages.composeMessageWithAI. Its ways in: the AI button of the
# input (ChatInputDocumentComposer.swift 837-838, 904), "Enhance" after
# dictation (ChatDictationEnhance.swift 399-409), "Translate" on typed text
# (UIInputView.swift 280-326), the AI button of the rich text editor
# (chat.rich_editor.loom 133-138). The expand button keeps upstream's
# condition. AI style links and the Premium page ai_compose stay as on iOS:
# the server answers the first with an error and does not list the second.
COMPOSER = "packages/ChatUI/Sources/ChatUI/ChatInputDocumentComposer.swift"
DICTATION = "packages/ChatUI/Sources/ChatUI/ChatDictationEnhance.swift"
INPUT_VIEW = "packages/InputTextView/Sources/InputTextView/UIInputView.swift"
RICH_EDITOR_LOOM = "packages/ChatUI/Sources/ChatUI/Loom/chat.rich_editor.loom"
RICH_SESSION = "packages/ChatUI/Sources/ChatUI/RichTextEditorSession.swift"
APP_ACTIONS = "Telegram-Mac/packages-integration/hooks/AppActionsInstall.swift"
INPUT_HOOKS = "Telegram-Mac/packages-integration/hooks/ChatInputUIHooksInstall.swift"
TRANSLATE_LOOM = "packages/TranslateUI/Sources/TranslateUI/Loom/translate.modal.loom"
AI_EDITS = (
    (COMPOSER, "        let showAi = hasExpandedText && chatInteraction.peerId.namespace != Namespaces.Peer.SecretChat\n",
     "        let showsExpand = hasExpandedText && chatInteraction.peerId.namespace != Namespaces.Peer.SecretChat\n"
     "        // pluma: no AI message editor (task 079); the expand button keeps upstream's condition.\n"
     "        let showAi = false\n", 1),
    (COMPOSER, "        let showExpand = ((showAi && presentation.state == .normal) || richDraftPreview != nil)",
     "        let showExpand = ((showsExpand && presentation.state == .normal) || richDraftPreview != nil)", 1),
    (DICTATION, "        guard presentation.state == .normal, presentation.peer?.isSecretChat != true else {\n",
     "        // pluma: no AI \"Enhance\" after dictation (task 079, iOS I-117 13.5).\n"
     "        let offersAIEditor = false\n"
     "        guard offersAIEditor, presentation.state == .normal, presentation.peer?.isSecretChat != true else {\n", 1),
    (INPUT_VIEW,
     "    public func inputTextCanTranslate() -> Bool {\n        guard let context = self.context, !isSecretChat else { return false }\n",
     "    public func inputTextCanTranslate() -> Bool {\n"
     "        // pluma: translating typed text opens the AI message editor (task 079).\n"
     "        let offersAIEditor = false\n"
     "        guard offersAIEditor, let context = self.context, !isSecretChat else { return false }\n", 1),
    (RICH_EDITOR_LOOM,
     "        if !isSecretChat {\n"
     "            Spacer().frame(width: 8)\n"
     "            HStack(spacing: 0) {\n"
     "                ToolButton(id: \"ai\", icon: \"richEditorIcon:ai\", label: l10n(\"VoiceOver.RichEditor.AICompose\"), starred: !isPremium).onTap { emit(\"tapAI\") }\n"
     "            }.padding(h: 4, v: 4).frame(width: 38, height: 38).glass(radius: 19)\n"
     "        }\n",
     "        // pluma: no AI button in the rich text editor (task 079), as upstream in secret chats.\n", 1),
)
# Every way into the editor's input mode, counted: a new one stops the build
# (as Desktop's AI_OPENERS).
AI_PINS = (
    (ATTACH_VIEW, "ChatInputAppActions.makeTranslateModalObserved(", 1),
    (RICH_SESSION, "ChatInputAppActions.makeRichTranslateModalObserved(", 1),
    (INPUT_VIEW, "InputTextViewAppActions.showTranslateObserved(", 1),
    (DICTATION, "context.engine.messages.composeMessageWithAI(", 1),
    (RICH_SESSION, "        guard !isSecretChat, let context, context.isPremium else { return }\n", 1),
    # Translation without "emojify" (task 101, iOS I-130): the control is in
    # the editor's input mode alone; message translation uses
    # messages.translateText.
    (TRANSLATE_LOOM, "let showEmojify = data.isInputMode && data.mode != \"fix\" && !data.limitExceeded", 1),
)
AI_OPENER = re.compile(r"TranslateModalController\([^\n]*\bonUse(Rich)?:")
AI_OPENER_FILES = {APP_ACTIONS: 1, INPUT_HOOKS: 4}


# --- News behind news_feed -------------------------------------------------------------------
# Android A-137, iOS I-113 (13.5): upstream already hides News without the key
# (newsFeedAvailability: .unavailable for .disabled and nil,
# NewsFeedConfiguration.swift 35-47), and every way in asks it. Pins only.
NEWS_CONFIG = "packages/NewsUI/Sources/NewsUI/NewsFeedConfiguration.swift"
MAIN_VIEW = "Telegram-Mac/app/MainViewController.swift"
CORE_FEED = "submodules/telegram-ios/submodules/TelegramCore/Sources/TelegramEngine/Feed/TelegramEngineFeed.swift"
NEWS_PINS = (
    (NEWS_CONFIG, "    case .disabled, nil:\n        return .unavailable\n", 1),
    (NEWS_CONFIG, "public let newsFeedAppConfigurationKey = \"news_feed\"\n", 1),
    (MAIN_VIEW, "        tabSlots.install(showsNews: isNewsFeedEnabled(context: context), showsContactsSlot: showsContactsSlot)\n", 1),
)


# --- On-device speech by default ----------------------------------------------------------------
# iOS I-139: recognition on the device until the user chooses the server, as
# upstream does without Premium (SpeechModels.swift 182; the switch in Data and
# Storage, SpeechSettingsLoomLibrary.swift 89). Without models the server
# transcribes (ChatController.swift 6471-6475).
SPEECH_MODELS = "packages/OnDeviceSpeech/Sources/OnDeviceSpeech/SpeechModels.swift"
SPEECH_SETTINGS = "packages/DataUsageUI/Sources/DataUsageUI/SpeechSettingsLoomLibrary.swift"
SPEECH_ROUTING = "packages/OnDeviceSpeech/Sources/OnDeviceSpeech/SpeechRouting.swift"
LOCAL_TRANSCRIPTION = "packages/ChatUI/Sources/ChatUI/ChatLocalVoiceTranscription.swift"
SPEECH_EDITS = (
    (SPEECH_MODELS, "            return key.flatMap { preferences.voiceOverrides[$0] } ?? !isPremium\n",
     "            // pluma: on the device until the user chooses the server, as without Premium (I-139).\n"
     "            return key.flatMap { preferences.voiceOverrides[$0] } ?? true\n", 1),
    (SPEECH_SETTINGS, "            \"voice\": .bool(snapshot.voiceOverride ?? !premium),\n",
     "            // pluma: on the device by default, as SpeechModels (I-139).\n"
     "            \"voice\": .bool(snapshot.voiceOverride ?? true),\n", 1),
    # The language of a recorded message (task 127, ADR 0077): the
    # person's languages, Russian first; another only on a verdict as sure as a
    # live dictation's, never under 60 %; the Russian model downloaded ahead.
    (SPEECH_MODELS, "        guard isAvailable else { return nil }\n"
     "        if !autoDetect {\n",
     "        guard isAvailable else { return nil }\n"
     "        // pluma: a recorded message starts in the first of the person's languages, alone.\n"
     "        if allowFallback {\n"
     "            let keyboards: [String] = await withCheckedContinuation { continuation in\n"
     "                let keyboardLanguages = queue.sync { self.keyboardLanguages }\n"
     "                DispatchQueue.main.async { continuation.resume(returning: keyboardLanguages()) }\n"
     "            }\n"
     "            return queue.sync { () -> SpeechRoute? in\n"
     "                guard available else { return nil }\n"
     "                var own: [String] = [SpeechModels.homeLanguage, appCurrentLanguage.primaryLanguage.languageCode]\n"
     "                own += Locale.preferredLanguages\n"
     "                own += keyboards\n"
     "                own += preferences.languages\n"
     "                return routing.starting(candidates: own, fallback: true).map {\n"
     "                    SpeechRoute(key: $0.key, candidates: $0.candidates, languages: Array($0.languages.prefix(1)))\n"
     "                }\n"
     "            }\n"
     "        }\n"
     "        if !autoDetect {\n", 1),
    (SPEECH_MODELS, "        for group in groups { enqueue(group, explicit: false) }\n",
     "        for group in groups { enqueue(group, explicit: false) }\n"
     "        // pluma: Russian before anyone asks for it, on Wi-Fi.\n"
     "        if wifi, let key = routing.starting(candidates: [SpeechModels.homeLanguage], fallback: false)?.key {\n"
     "            enqueue(SpeechModelKeys.lid, explicit: false)\n"
     "            enqueue(key, explicit: false)\n"
     "        }\n", 1),
    (SPEECH_MODELS, "    static func storageDirectory(profile: String?) -> URL {\n",
     "    /// pluma: the language of Pluma's people.\n"
     "    static let homeLanguage = \"ru\"\n"
     "\n"
     "    static func storageDirectory(profile: String?) -> URL {\n", 1),
    (SPEECH_ROUTING, "    public var modelKey: String { key }\n",
     "    public var modelKey: String { key }\n"
     "\n"
     "    /// pluma: whether `language` is one of the person's, for a recorded message.\n"
     "    public func isOwn(_ language: String) -> Bool {\n"
     "        return candidates.contains(language)\n"
     "    }\n", 1),
    (LOCAL_TRANSCRIPTION,
     "                    if let language = verdict.language(minimum: 0.60) {\n"
     "                        route = models.route(for: language, current: route) ?? route\n"
     "                    } else {\n"
     "                        route = models.route(among: verdict.probabilities, current: route) ?? route\n"
     "                    }\n",
     "                    // pluma: a language that isn't the person's needs a surer verdict; else theirs are compared.\n"
     "                    if let language = verdict.language(minimum: 0.60), route.isOwn(language) || verdict.language() == language {\n"
     "                        route = models.route(for: language, current: route) ?? route\n"
     "                    } else {\n"
     "                        let start = route\n"
     "                        route = models.route(among: verdict.probabilities.filter { start.isOwn($0.key) }, current: start) ?? start\n"
     "                    }\n", 1),
)


# --- Video quality -------------------------------------------------------------------------------
# Task 052 (iOS I-090…I-095). Gallery videos go as files, not re-encoded
# (FetchVideoMediaResource.swift 75-91, pinned); what is re-encoded gets
# Pluma's bitrates: edited videos (EditVideoQuality, maxSide 480…1920), round
# videos (the server sends no round_video_encoding) and GIFs.
VIDEO_EXPORT = "packages/ImageCanvasUI/Sources/ImageCanvasUI/EditVideoExport.swift"
VIDEO_MESSAGE = "packages/MediaRecorderUI/Sources/MediaRecorderUI/VideoMessageConfig.swift"
GIF_CONVERTER = "packages/TGGifConverter/Sources/TGGifConverter/TGGifConverter.m"
FETCH_VIDEO = "packages/TelegramMediaUtils/Sources/TelegramMediaUtils/FetchVideoMediaResource.swift"
# A round video is not cut at 60 seconds (owner, 2026-12-26, task 169): it is
# recorded up to 100 minutes, as a voice message of Telegram Desktop
# (history_view_voice_record_bar.cpp, kAudioVoiceMaxLength).
# The living contour (owner, 2026-12-27, task 170) in place of the ring that
# counted the minute: two soft waves around the circle grow with the voice, a
# thin ring stays; on a pause the waves lie down. One formula in the five
# clients, in units of 1/166 of the circle's radius; the waves are a little
# lower here, to fit the 300 points of the screen.
VIDEO_RECORDER = "packages/MediaRecorderUI/Sources/MediaRecorderUI/VideoRecorderPipeline.swift"
VIDEO_RECORDER_SCREEN = "packages/MediaRecorderUI/Sources/MediaRecorderUI/Loom/recorder.video.loom"
VIDEO_RECORDER_LIBRARY = "packages/MediaRecorderUI/Sources/MediaRecorderUI/VideoRecorderLoomLibrary.swift"
VIDEO_EDITS = (
    (VIDEO_RECORDER, "    public static let videoMessageMaxDuration: Double = 60\n",
     "    public static let videoMessageMaxDuration: Double = 6000 // pluma: 60 in Telegram (task 169)\n", 1),
    (VIDEO_RECORDER_SCREEN,
     '    Media("videoRecorder:preview").frame(width: 264, height: 264).id("preview")\n'
     '    if phase != "finished" {\n'
     '        RadialProgress(elapsed == nil ? "none" : "impossible", progress: min(1, (elapsed ?? 0) / limit), lineWidth: 4, twist: false, animated: false, force: true)\n'
     '            .frame(width: 281, height: 281)\n'
     '            .color(.accent)\n'
     '            .transition(.fade)\n'
     '            .id("progress")\n'
     '    }\n',
     '    if phase != "finished" {\n'
     '        Media("videoRecorder:contour").frame(width: 300, height: 300).transition(.fade).id("contour")\n'
     '    }\n'
     '    Media("videoRecorder:preview").frame(width: 264, height: 264).id("preview")\n', 1),
    (VIDEO_RECORDER_LIBRARY,
     '                element.style.image == "videoRecorder:preview" ? preview : nil\n',
     '                switch element.style.image {\n'
     '                case "videoRecorder:preview": return preview\n'
     '                case "videoRecorder:contour": return preview.contour // pluma\n'
     '                default: return nil\n'
     '                }\n', 1),
    (VIDEO_RECORDER_LIBRARY,
     "            { [preview] element, _ in\n",
     "            { [preview] element, _ -> (any LoomNativeControl)? in\n", 1),
    (VIDEO_RECORDER_LIBRARY,
     '                capture.status = status\n',
     '                capture.status = status\n'
     '                if case .recording = status { preview.contour.isRecording = true } else { preview.contour.isRecording = false } // pluma\n', 1),
    (VIDEO_RECORDER_LIBRARY,
     "            let disposable = (pipeline.powerAndDuration.get() |> deliverOnMainQueue).start(next: { _, duration in\n",
     "            let disposable = (pipeline.powerAndDuration.get() |> deliverOnMainQueue).start(next: { power, duration in\n"
     "                preview.contour.setPower(power) // pluma\n", 1),
    (VIDEO_RECORDER_LIBRARY,
     "final class VideoRecorderLoomPreview: NSView, LoomNativeControl {\n",
     """// pluma: the living contour around the round video being recorded: two soft
// waves grow with the voice, a thin ring stays; on a pause the waves lie down.
final class VideoRecorderContour: NSView, LoomNativeControl {
    private static let circle: CGFloat = 264
    private let bigWave = CAShapeLayer()
    private let smallWave = CAShapeLayer()
    private let ring = CAShapeLayer()
    private var timer: Foundation.Timer?
    private var target: CGFloat = 0
    private var level: CGFloat = 0
    private var live: CGFloat = 0
    private var time: CGFloat = 0
    private var lastTimestamp: Double = 0

    var view: NSView { self }

    var isRecording = false {
        didSet {
            guard isRecording != oldValue else { return }
            if !isRecording { target = 0 }
            start()
        }
    }

    init() {
        super.init(frame: .zero)
        wantsLayer = true
        layer?.masksToBounds = false
        ring.fillColor = nil
        setColors(dark: false)
        ring.opacity = 0.45
        for wave in [bigWave, smallWave, ring] {
            layer?.addSublayer(wave)
        }
    }

    required init?(coder: NSCoder) {
        return nil
    }

    deinit {
        timer?.invalidate()
    }

    func update(_ element: Element, theme: LoomTheme, animated: Bool) {
        setColors(dark: theme.isDark)
    }

    private func setColors(dark: Bool) {
        func color(_ red: CGFloat, _ green: CGFloat, _ blue: CGFloat, _ alpha: CGFloat) -> CGColor {
            NSColor(srgbRed: red / 255, green: green / 255, blue: blue / 255, alpha: alpha).cgColor
        }
        bigWave.fillColor = dark ? color(0x9d, 0xbb, 0x9f, 0.3) : color(0x5b, 0x7a, 0x5e, 0.3)
        smallWave.fillColor = dark ? color(0x9d, 0xbb, 0x9f, 0.45) : color(0x5b, 0x7a, 0x5e, 0.45)
        ring.strokeColor = dark ? color(0xb2, 0xce, 0xb4, 1) : color(0x6f, 0x8f, 0x72, 1)
    }

    override func setFrameSize(_ newSize: NSSize) {
        super.setFrameSize(newSize)
        updateShapes()
    }

    // The power is 0 at -60 dB and 1 at 0 dB; the contour, 0 at -45 and 1 at -12.
    func setPower(_ power: Float) {
        target = isRecording ? max(0, min(1, (CGFloat(power) - 0.25) / 0.55)) : 0
    }

    private func start() {
        guard timer == nil else { return }
        lastTimestamp = CACurrentMediaTime()
        let timer = Foundation.Timer(timeInterval: 1 / 60, repeats: true) { [weak self] _ in
            self?.tick()
        }
        RunLoop.main.add(timer, forMode: .common)
        self.timer = timer
    }

    private func tick() {
        let now = CACurrentMediaTime()
        let dt = CGFloat(min(0.05, now - lastTimestamp))
        lastTimestamp = now
        level += (target - level) * min(1, dt * (target > level ? 14 : 5))
        live += ((isRecording ? 1 : 0) - live) * min(1, dt * 6)
        time += dt * live
        if !isRecording && live < 0.01 {
            live = 0
            timer?.invalidate()
            timer = nil
        }
        updateShapes()
    }

    private func updateShapes() {
        let unit = Self.circle / 332
        let radius = Self.circle / 2 + unit
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        if live == 0 || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
            bigWave.path = nil
            smallWave.path = nil
        } else {
            bigWave.path = wave(radius, amplitude: (3.7 + 7.3 * sqrt(level)) * live * unit, phase: time * 1.1)
            smallWave.path = wave(radius, amplitude: (2.3 + 4.2 * sqrt(level)) * live * unit, phase: 2 - time * 1.5)
        }
        ring.lineWidth = 3 * unit
        ring.path = CGPath(ellipseIn: CGRect(x: bounds.midX - radius, y: bounds.midY - radius, width: radius * 2, height: radius * 2), transform: nil)
        ring.opacity = Float(0.45 + 0.55 * live)
        CATransaction.commit()
    }

    private func wave(_ radius: CGFloat, amplitude: CGFloat, phase: CGFloat) -> CGPath {
        let points = 120
        let path = CGMutablePath()
        for i in 0 ..< points {
            let angle = CGFloat(i) / CGFloat(points) * .pi * 2
            var wave = sin(angle * 3 + phase)
            wave += 0.7 * sin(angle * 5 - phase * 1.3)
            wave += 0.5 * sin(angle * 2 + phase * 0.7)
            let r = radius + amplitude * (1 + wave * 0.42)
            let point = CGPoint(x: bounds.midX + cos(angle) * r, y: bounds.midY + sin(angle) * r)
            if i == 0 { path.move(to: point) } else { path.addLine(to: point) }
        }
        path.closeSubpath()
        return path
    }
}

final class VideoRecorderLoomPreview: NSView, LoomNativeControl {
    let contour = VideoRecorderContour() // pluma
""", 1),
    (VIDEO_EXPORT,
     "        case .veryLow:\n            return 400_000\n"
     "        case .low:\n            return 700_000\n"
     "        case .medium:\n            return 1_600_000\n"
     "        case .high:\n            return 3_000_000\n"
     "        case .veryHigh:\n            return 6_600_000\n",
     "        case .veryLow:\n            return 800_000 // pluma: 400_000 in Telegram (task 052)\n"
     "        case .low:\n            return 1_500_000 // pluma: 700_000 in Telegram (task 052)\n"
     "        case .medium:\n            return 2_500_000 // pluma: 1_600_000 in Telegram (task 052)\n"
     "        case .high:\n            return 5_000_000 // pluma: 3_000_000 in Telegram (task 052)\n"
     "        case .veryHigh:\n            return 12_000_000 // pluma: 6_600_000 in Telegram (task 052)\n", 1),
    (VIDEO_EXPORT,
     "    public var audioBitrate: Int {\n"
     "        switch self {\n"
     "        case .veryLow, .low:\n"
     "            return 32_000\n"
     "        default:\n"
     "            return 64_000\n"
     "        }\n"
     "    }\n",
     "    public var audioBitrate: Int {\n"
     "        switch self {\n"
     "        case .veryLow, .low:\n"
     "            return 64_000 // pluma: 32_000 in Telegram (task 052)\n"
     "        default:\n"
     "            return 128_000 // pluma: 64_000 in Telegram (task 052)\n"
     "        }\n"
     "    }\n", 1),
    (VIDEO_EXPORT,
     "    public var audioChannels: Int {\n"
     "        switch self {\n"
     "        case .veryLow, .low:\n"
     "            return 1\n"
     "        default:\n"
     "            return 2\n"
     "        }\n"
     "    }\n",
     "    public var audioChannels: Int {\n"
     "        // pluma: stereo at every quality (task 052).\n"
     "        return 2\n"
     "    }\n", 1),
    (VIDEO_MESSAGE,
     "        return VideoMessageConfig(videoBitrate: 1000, audioBitrate: 64, diameter: 384, fileSizeLimit: 12 * 1024 * 1024)\n",
     "        // pluma: 1000 and 64 in Telegram (task 052).\n"
     "        return VideoMessageConfig(videoBitrate: 2000, audioBitrate: 96, diameter: 384, fileSizeLimit: 12 * 1024 * 1024)\n", 1),
    (GIF_CONVERTER, "            AVVideoAverageBitRateKey: @512000,\n",
     "            AVVideoAverageBitRateKey: @1000000, // pluma: 512000 in Telegram (task 052)\n", 1),
)
VIDEO_PINS = (
    (FETCH_VIDEO, "copyItem", 1),
)


# --- Login code screens ---------------------------------------------------------------------------
# Task 076 (ADR 0044 of the server). Pluma sends no SMS: a login code goes to
# the person's other Pluma sessions (auth.sentCodeTypeApp, "otherSession"), or
# to the person's own Telegram account, written by an account of Pluma's there
# (auth.sentCodeTypeFragmentSms, "fragment", its url
# tg://resolve?domain=<that account>), or nowhere, and the administrator issues
# it (auth.sentCodeTypeSms, "sms": the screen of a code that did not reach
# Telegram). next_type is codeTypeSms whenever auth.resendCode can move on. As
# Pluma iOS ("login code screens"):
#   - the Telegram screen keeps Fragment's layout with the sticker of the other
#     code screens: "Check Telegram", the text naming the phone, and "Open
#     Telegram", which opens the chat with the account in the Telegram app;
#   - the not-delivered screen: "Code didn't reach Telegram", the way to let
#     Telegram find the person by number, "Open Telegram settings"
#     (tg://settings/phone_privacy), and "Send again in m:ss", then "Send again";
#   - the app and Telegram screens: "Didn't get the code?", which asks for the
#     code anew (upstream shows Telegram's help about SMS, smsAppError,
#     AuthLoomLibrary.swift 952-953, 1059-1060); while the server's timeout
#     runs it waits;
#   - with no next type, "Didn't get the code?" says to ask the administrator.
# Each button shows only when the Telegram app is there to open its link; the
# app hands tg:// links to the system (LinkHooks.openExternalLink →
# InAppLinks.swift 1130-1200, NSWorkspace.open), and Pluma registers plm://
# alone (identity area), so they reach Telegram. Otherwise the button is
# upstream's "Next".
AUTH_LIBRARY = "packages/AuthUI/Sources/AuthUI/AuthLoomLibrary.swift"
CODE_LIBRARY = "packages/AuthUI/Sources/AuthUI/AuthCodeEntryLoomLibrary.swift"
AUTH_ROOT_LOOM = "packages/AuthUI/Sources/AuthUI/Loom/auth.root.loom"
AUTH_CODE_LOOM = "packages/AuthUI/Sources/AuthUI/Loom/auth.code.loom"

LOGIN_EDITS = (
    # The link asks the server for the code anew, one request at a time.
    (AUTH_LIBRARY,
     "                    }, takeResend: { [weak self] in\n"
     "                        self?.publishPrompt(\"smsAppError\")\n",
     "                    }, takeResend: { [weak self] in\n"
     "                        // pluma: the code anew from the server, not Telegram's help about SMS (task 076).\n"
     "                        self?.plumaResendCode(hasNextType: nextType != nil)\n", 2),
    (AUTH_LIBRARY,
     "    private func publishPrompt(_ kind: String, value: String = \"\", secondary: String = \"\") {\n",
     "    // pluma: \"Didn't get the code?\" and \"Send again\" ask the server for the code anew\n"
     "    // (task 076, ADR 0044 of the server): Pluma sends no SMS. One request at a time.\n"
     "    // auth.resendCode is sent only with a next type (Authorization.swift 546-548); without one\n"
     "    // the code comes from nowhere but the administrator. The answers:\n"
     "    //   - a new code type: the state changes and the code screen follows it;\n"
     "    //   - PHONE_CODE_EXPIRED: back to the phone number, as an expired code at sign-in goes;\n"
     "    //   - SEND_CODE_UNAVAILABLE: nothing more can be sent, ask the administrator;\n"
     "    //   - FLOOD_WAIT: \"Attempts exceeded\", and no new request for 60 s, the default of\n"
     "    //     Telegram's Android app (LoginActivity.java 1903-1905); the core keeps no seconds\n"
     "    //     of FLOOD_WAIT (Authorization.swift 550-551).\n"
     "    private let plumaResendDisposable = MetaDisposable()\n"
     "    private var plumaResendInFlight = false\n"
     "    private var plumaResendBlockedUntil: CFAbsoluteTime = 0\n"
     "\n"
     "    private func plumaResendCode(hasNextType: Bool) {\n"
     "        guard hasNextType else {\n"
     "            publishPrompt(\"askAdministrator\")\n"
     "            return\n"
     "        }\n"
     "        guard !plumaResendInFlight, CFAbsoluteTimeGetCurrent() >= plumaResendBlockedUntil else {\n"
     "            return\n"
     "        }\n"
     "        plumaResendInFlight = true\n"
     "        let account = self.account\n"
     "        let signal = resendAuthorizationCode(accountManager: sharedContext.accountManager, account: account, apiId: ApiEnvironment.apiId, apiHash: ApiEnvironment.apiHash, firebaseSecretStream: .single([:])) |> deliverOnMainQueue\n"
     "        plumaResendDisposable.set(signal.start(error: { [weak self] error in\n"
     "            guard let self else { return }\n"
     "            self.plumaResendInFlight = false\n"
     "            switch error {\n"
     "            case .limitExceeded:\n"
     "                self.plumaResendBlockedUntil = CFAbsoluteTimeGetCurrent() + 60\n"
     "                self.modifyState { current in\n"
     "                    var current = current\n"
     "                    current.codeError = .limitExceeded\n"
     "                    return current\n"
     "                }\n"
     "            case let .generic(info) where info?.1 == \"PHONE_CODE_EXPIRED\":\n"
     "                self.modifyState { current in\n"
     "                    var current = current\n"
     "                    current.codeError = nil\n"
     "                    current.error = .timeout\n"
     "                    return current\n"
     "                }\n"
     "                _ = (account.postbox.transaction { transaction in\n"
     "                    transaction.setState(UnauthorizedAccountState(isTestingEnvironment: account.testingEnvironment, masterDatacenterId: account.masterDatacenterId, contents: .empty))\n"
     "                }).start()\n"
     "            case let .generic(info) where info?.1 == \"SEND_CODE_UNAVAILABLE\":\n"
     "                self.publishPrompt(\"askAdministrator\")\n"
     "            default:\n"
     "                self.publishPrompt(\"unknownError\")\n"
     "            }\n"
     "        }, completed: { [weak self] in\n"
     "            self?.plumaResendInFlight = false\n"
     "        }))\n"
     "    }\n"
     "\n"
     "    private func publishPrompt(_ kind: String, value: String = \"\", secondary: String = \"\") {\n", 1),
    (AUTH_LIBRARY, "        stepRequestDisposable.dispose()\n    }\n",
     "        stepRequestDisposable.dispose()\n        plumaResendDisposable.dispose()\n    }\n", 1),
    (AUTH_ROOT_LOOM, "            } else if data.prompt.kind == \"smsFee\" {\n",
     "            } else if data.prompt.kind == \"askAdministrator\" {\n"
     "                // pluma: no code can be sent anew; the administrator issues it (task 076).\n"
     "                auth.showAlert(l10n(\"Pluma.Login.AskAdministratorTitle\"), l10n(\"Pluma.Login.AskAdministratorText\"))\n"
     "            } else if data.prompt.kind == \"smsFee\" {\n", 1),
    # Whether the Telegram app is installed: the macOS counterpart of iOS's
    # canOpenURL with tg in LSApplicationQueriesSchemes. Checked at each update
    # of the screen.
    (CODE_LIBRARY, "public final class Auth_CodeEntrySession {\n",
     "// pluma: whether another app, the Telegram app, opens tg:// links here: Pluma registers its own\n"
     "// scheme alone (task 076).\n"
     "private func plumaTelegramInstalled() -> Bool {\n"
     "    guard let url = URL(string: \"tg://resolve\"), let app = NSWorkspace.shared.urlForApplication(toOpen: url) else {\n"
     "        return false\n"
     "    }\n"
     "    return app.standardizedFileURL != Bundle.main.bundleURL.standardizedFileURL\n"
     "}\n"
     "\n"
     "public final class Auth_CodeEntrySession {\n", 1),
    (CODE_LIBRARY, "            \"fragmentUrl\": .string(fragmentUrl),\n",
     "            \"fragmentUrl\": .string(fragmentUrl),\n"
     "            // pluma: the buttons that open the Telegram app show only with it (task 076).\n"
     "            \"telegramInstalled\": .bool(plumaTelegramInstalled()),\n", 1),
    # The screen.
    (AUTH_CODE_LOOM,
     "\"fragmentUrl\": \"\", \"nextType\": \"\",", "\"fragmentUrl\": \"\", \"telegramInstalled\": false, \"nextType\": \"\",", 1),
    (AUTH_CODE_LOOM,
     "func header() = data.kind == \"otherSession\" ? l10n(\"Login.New.Code.EnterCode\") : l10n(\"Login.New.Code.EnterSms\")\n",
     "// pluma: a code in the person's Telegram (fragment) and one that did not reach it (sms) (task 076).\n"
     "func header() = data.kind == \"otherSession\" ? l10n(\"Login.New.Code.EnterCode\") : data.kind == \"fragment\" ? l10n(\"Pluma.Login.CheckTelegramTitle\") : data.kind == \"sms\" ? l10n(\"Pluma.Login.NotDeliveredTitle\") : l10n(\"Login.New.Code.EnterSms\")\n", 1),
    (AUTH_CODE_LOOM,
     "data.kind == \"fragment\" ? l10n(\"Login.New.Code.FragmentInfo\", data.number) : data.kind == \"email\" ? l10n(\"Login.New.Code.Email\", data.pattern) : l10n(\"Login.New.Code.SmsInfo\", data.number)\n",
     "data.kind == \"fragment\" ? l10n(\"Pluma.Login.CheckTelegramText\", data.number) : data.kind == \"email\" ? l10n(\"Login.New.Code.Email\", data.pattern) : l10n(\"Pluma.Login.NotDeliveredText\", data.number)\n", 1),
    (AUTH_CODE_LOOM,
     "func nextText() = ",
     "// pluma: the link of the app, Telegram and not-delivered screens asks for the code anew (task 076):\n"
     "// \"Didn't get the code?\", waiting while the server's timeout runs; on the not-delivered screen\n"
     "// \"Send again in m:ss\", then \"Send again\". Without a next type it says to ask the administrator.\n"
     "func plumaResends() = data.kind == \"otherSession\" || data.kind == \"fragment\" || data.kind == \"sms\"\n"
     "func plumaResendActive() = data.nextType == \"\" || remaining() <= 0\n"
     "func plumaResendText() = data.kind == \"sms\" && data.nextType != \"\" ? (remaining() > 0 ? l10n(\"Pluma.Login.SendAgainIn\", floor(remaining() / 60), seconds(remaining())) : l10n(\"Pluma.Login.SendAgain\")) : l10n(\"Login.SendSmsIfNotReceivedAppCode\")\n"
     "// pluma: the button opens the chat of the code in the Telegram app, or Telegram's setting that\n"
     "// lets it find the person by number; without the Telegram app it is upstream's \"Next\" (task 076).\n"
     "func plumaTelegramUrl() = data.telegramInstalled ? (data.kind == \"fragment\" ? data.fragmentUrl : data.kind == \"sms\" ? \"tg://settings/phone_privacy\" : \"\") : \"\"\n"
     "func plumaButtonTitle() = plumaTelegramUrl() == \"\" ? l10n(\"Login.Next\") : data.kind == \"fragment\" ? l10n(\"Pluma.Login.OpenTelegram\") : l10n(\"Pluma.Login.OpenTelegramSettings\")\n"
     "func nextText() = ", 1),
    (AUTH_CODE_LOOM,
     "        if data.kind == \"fragment\" {\n"
     "            Media(\"lottie:pirate_flag\").frame(width: 140, height: 140).accessibility(role: \"none\")\n"
     "        } else {\n"
     "            Media(\"lottie:code_note:once\").frame(width: 140, height: 140).accessibility(role: \"none\")\n"
     "        }\n",
     "        // pluma: the code arrives in the person's Telegram, not on Fragment (task 076).\n"
     "        Media(\"lottie:code_note:once\").frame(width: 140, height: 140).accessibility(role: \"none\")\n", 1),
    (AUTH_CODE_LOOM,
     "            Text(l10n(data.kind == \"fragment\" ? \"Login.Next.Fragment\" : \"Login.Next\")).font(size: 14, weight: .medium)",
     "            Text(plumaButtonTitle()).font(size: 14, weight: .medium)", 1),
    (AUTH_CODE_LOOM,
     "                    if data.kind == \"fragment\" { authCode.openLink(data.fragmentUrl) } else { authCode.submit() }\n",
     "                    if plumaTelegramUrl() != \"\" { authCode.openLink(plumaTelegramUrl()) } else { authCode.submit() }\n", 1),
    (AUTH_CODE_LOOM,
     "            if nextText() != \"\" {\n                if data.kind == \"otherSession\" {\n",
     "            if plumaResends() {\n"
     "                Text {\n"
     "                    Span(plumaResendText()).link(\"resend\").color(plumaResendActive() ? .link : .secondary)\n"
     "                }.font(size: 14).id(\"resend\").transition(\"|fade\").animation(duration: 0.2, curve: \"easeOut\")\n"
     "                    .onLink { if plumaResendActive() { authCode.resend() } }\n"
     "            } else if nextText() != \"\" {\n"
     "                if data.kind == \"otherSession\" {\n", 1),
)
LOGIN_PINS = (
    # The form the word screen already uses for its next type.
    (AUTH_LIBRARY, "resendAuthorizationCode(accountManager: sharedContext.accountManager, account: account, apiId: ApiEnvironment.apiId, apiHash: ApiEnvironment.apiHash, firebaseSecretStream: .single([:]))", 1),
    (CODE_LIBRARY, "            LinkHooks.shared.openExternalLink(args.first?.text ?? \"\", false)\n", 1),
)


# --- Service account ------------------------------------------------------------------------------
# Task 080 (ADR 0048; iOS I-120, Desktop D-094): the contacts list says
# "last seen recently" for a peer without presence (ContactsListLoomLibrary.swift
# 141-143); the support account has none.
CONTACTS = "packages/ChatListUI/Sources/ChatListUI/ContactsListLoomLibrary.swift"
PEER_STATUS = "packages/TelegramUtils/Sources/TelegramUtils/PeerStatusText.swift"
SERVICE_EDITS = (
    (CONTACTS, "            let (text, color) = status(contact.presence, timeDifference: timeDifference, now: now)\n",
     "            // pluma: \"service account\" for the support account, which has no status (task 080).\n"
     "            let (text, color) = (contact.peer as? TelegramUser)?.flags.contains(.isSupport) == true ? (L.presence.support, theme.colors.grayText) : status(contact.presence, timeDifference: timeDifference, now: now)\n", 1),
)
SERVICE_PINS = (
    (PEER_STATUS, "L.presence.support", 1),
)


# --- "@all" in groups -----------------------------------------------------------------------------
# Task 119 (ADR 0076 of the server; iOS I-138, Desktop D-114). The core is
# patched by pluma-ios (banMentionAll bit 31, mentionAllKnown bit 30,
# PendingMessageFailureReason.mentionAllForbidden,
# RequestEditMessageError.mentionAllForbidden); the app shows the right, its
# refusal, the suggestion and the tap.
SEND_FAILURE = "packages/ChatUI/Sources/ChatUI/ChatSendFailure.swift"
GROUP_PERMISSIONS = "packages/TelegramUtils/Sources/TelegramUtils/GroupPermissions.swift"
CHANNEL_PERMISSIONS = "packages/PeerModerationUI/Sources/PeerModerationUI/ChannelPermissionsController.swift"
EVENT_LOG_ITEM = "packages/ChannelAdminUI/Sources/ChannelAdminUI/ChannelEventLogItem.swift"
RIGHTS_EXTENSIONS = "packages/TelegramUtils/Sources/TelegramUtils/ChatRightsExtensions.swift"
CONTEXT_QUERIES = "packages/ChatUI/Sources/ChatUI/ChatInterfaceStateContextQueries.swift"
CONTEXT_HELPER = "packages/ChatUI/Sources/ChatUI/InputContextHelper.swift"
CONTEXT_LOOM = "packages/ChatUI/Sources/ChatUI/InputContextLoomLibrary.swift"
RICH_EDITOR = "packages/ChatUI/Sources/ChatUI/RichTextEditorLoomLibrary.swift"
CORE_RIGHTS = "submodules/telegram-ios/submodules/TelegramCore/Sources/SyncCore/SyncCore_TelegramChatBannedRights.swift"
CORE_PENDING = "submodules/telegram-ios/submodules/TelegramCore/Sources/State/PendingMessageManager.swift"
CORE_EDIT = "submodules/telegram-ios/submodules/TelegramCore/Sources/PendingMessages/RequestEditMessage.swift"

MENTION_ALL_EDITS = (
    # The one exhaustive switch over PendingMessageFailureReason?: the build
    # breaks without it.
    (SEND_FAILURE,
     "        case .starsBalanceTooLow:\n            return (L.star.listSpendTopupUnavailable, true)\n",
     "        case .starsBalanceTooLow:\n            return (L.star.listSpendTopupUnavailable, true)\n"
     "        // pluma: only admins may mention everyone in the group (task 119).\n"
     "        case .mentionAllForbidden:\n            return (L.pluma.mentionAllForbidden, false)\n", 1),
    # The right among the group's permissions, forum and not; it also lists the
    # member's exceptions and the delete-and-ban sheet (RestrictedLoomLibrary,
    # DeleteGroupMessagesLoomLibrary), which take the title below. The
    # internal list (internal_allPossibleGroupPermissionList) stays without
    # it, as on iOS. TelegramUtilsShare compiles the same file through a link.
    (GROUP_PERMISSIONS, "            (.banPinMessages, .pinMessages),\n",
     "            (.banPinMessages, .pinMessages),\n            (.banMentionAll, .banMembers), // pluma: \"@all\" (task 119)\n", 2),
    (CHANNEL_PERMISSIONS,
     "    } else if right.contains(.banPinMessages) {\n        return L.channel.editAdminPermissionPinMessages\n",
     "    } else if right.contains(.banPinMessages) {\n        return L.channel.editAdminPermissionPinMessages\n"
     "    } else if right.contains(.banMentionAll) {\n        // pluma: \"@all\" (task 119).\n        return L.pluma.mentionAllRight\n", 1),
    # The admin log of a change of the right.
    (EVENT_LOG_ITEM, "    order.append(.banPinMessages)\n",
     "    order.append(.banPinMessages)\n    order.append(.banMentionAll) // pluma: \"@all\" (task 119)\n", 1),
    (RIGHTS_EXTENSIONS,
     "        case TelegramChatBannedRightsFlags.banPinMessages:\n            return L.eventLog.serviceDemotePinMessages\n",
     "        case TelegramChatBannedRightsFlags.banPinMessages:\n            return L.eventLog.serviceDemotePinMessages\n"
     "        case TelegramChatBannedRightsFlags.banMentionAll:\n            // pluma: \"@all\" (task 119).\n            return L.pluma.mentionAllRight\n", 1),
    # The suggestion: the group itself is the first row of the mentions while
    # the query is the start of "all".
    (CONTEXT_QUERIES, "                    return { _ in return .mentions(mentions) }\n",
     "                    // pluma: \"@all\" first (task 119).\n"
     "                    let mentionAll = plumaMentionAllRow(global, query: normalizedQuery, state: chatPresentationInterfaceState, context: context)\n"
     "                    return { _ in return .mentions(mentionAll + mentions) }\n", 1),
    (CONTEXT_QUERIES, "private func firstDetectedUrl(_ text: String) -> String? {\n",
     "// pluma: \"@all\" in groups (task 119, ADR 0076 of the server). The group itself is the first\n"
     "// row of the mentions while the query is the start of \"all\", in a basic group or a supergroup,\n"
     "// not in a channel, a monoforum, the comments of a channel's post or custom contents; for a\n"
     "// member the group lets (its creator and admins always: hasBannedPermission); in a supergroup\n"
     "// of at most pluma_mention_all_max_members members (10000 without the key). As Pluma iOS (I-138).\n"
     "private func plumaMentionAllRow(_ peer: Peer, query: String, state: ChatPresentationInterfaceState, context: any AccountContextProtocol) -> [Peer] {\n"
     "    if !query.isEmpty && !\"all\".hasPrefix(query) {\n"
     "        return []\n"
     "    }\n"
     "    if state.chatMode.customChatContents != nil {\n"
     "        return []\n"
     "    }\n"
     "    if case .thread(mode: .comments) = state.chatMode {\n"
     "        return []\n"
     "    }\n"
     "    if let group = peer as? TelegramGroup {\n"
     "        return group.hasBannedPermission(.banMentionAll) ? [] : [group]\n"
     "    }\n"
     "    guard let channel = peer as? TelegramChannel, case .group = channel.info, !channel.flags.contains(.isMonoforum), channel.hasBannedPermission(.banMentionAll) == nil else {\n"
     "        return []\n"
     "    }\n"
     "    let maxMembers = Int(context.appConfiguration.getGeneralValue(\"pluma_mention_all_max_members\", orElse: 10000))\n"
     "    if let count = (state.cachedData as? CachedChannelData)?.participantsSummary.memberCount, Int(count) > maxMembers {\n"
     "        return []\n"
     "    }\n"
     "    return [channel]\n"
     "}\n"
     "\n"
     "private func firstDetectedUrl(_ text: String) -> String? {\n", 1),
    (CONTEXT_HELPER,
     "                            entries.append(.peer(peers[i],entries.count, Int64(arc4random())))\n",
     "                            // pluma: the chat itself among the mentions is the row of \"@all\" (task 119).\n"
     "                            let isMentionAll = peers[i].id == chatInteraction.peerId && !(peers[i] is TelegramUser)\n"
     "                            entries.append(.peer(peers[i],entries.count, isMentionAll ? plumaMentionAllStableId : Int64(arc4random())))\n", 1),
    (CONTEXT_HELPER, "public class InputContextHelper: NSObject {\n",
     "// pluma: the stable id of the \"@all\" row (task 119); upstream's fixed ids are -1…-3, -1000, -2000.\n"
     "let plumaMentionAllStableId: Int64 = -119\n"
     "\n"
     "public class InputContextHelper: NSObject {\n", 1),
    (CONTEXT_LOOM,
     "        case let .peer(peer, _, _):\n"
     "            rowKind = \"peer\"\n"
     "            height = 42\n"
     "            title = peer.displayTitle\n"
     "            detail = (peer as? TelegramUser)?.addressName.map { \"@\" + $0 } ?? \"\"\n",
     "        case let .peer(peer, _, stableId):\n"
     "            rowKind = \"peer\"\n"
     "            height = 42\n"
     "            if stableId == plumaMentionAllStableId {\n"
     "                // pluma: \"Mention everyone\" and \"@all\" with the group's avatar (task 119).\n"
     "                title = L.pluma.mentionAllTitle\n"
     "                detail = \"@all\"\n"
     "            } else {\n"
     "                title = peer.displayTitle\n"
     "                detail = (peer as? TelegramUser)?.addressName.map { \"@\" + $0 } ?? \"\"\n"
     "            }\n", 1),
    # The choice: "@all " as typed, no mention of a peer (upstream keeps the
    # "@" of a username, atLength 0).
    (CHAT_CONTROLLER, "                    let name:String = peer.addressName ?? peer.compactDisplayTitle\n",
     "                    // pluma: the group itself is the row of \"@all\" (task 119): \"@all \" as typed, no\n"
     "                    // mention of a peer.\n"
     "                    if peer.id == strongSelf.chatInteraction.peerId, !(peer is TelegramUser) {\n"
     "                        let distance = inputText.distance(from: range.lowerBound, to: range.upperBound)\n"
     "                        _ = strongSelf.chatInteraction.appendText(\"all \", selectedRange: textInputState.selectionRange.lowerBound - distance ..< textInputState.selectionRange.upperBound)\n"
     "                        return\n"
     "                    }\n"
     "                    let name:String = peer.addressName ?? peer.compactDisplayTitle\n", 1),
    # An edit refused for "@all" says why (iOS MENTION_ALL_EDIT_ALERT). The
    # pending edit's completion runs on the manager's queue
    # (PendingUpdateMessageManager.swift 33-35).
    (CHAT_CONTROLLER, "                    pendingEditPresentation.end()\n",
     "                    if case .failed(.mentionAllForbidden) = result {\n"
     "                        // pluma: only admins may mention everyone in the group (task 119).\n"
     "                        Queue.mainQueue().async {\n"
     "                            alert(for: context.window, info: L.pluma.mentionAllForbidden)\n"
     "                        }\n"
     "                    }\n"
     "                    pendingEditPresentation.end()\n", 1),
    (CHAT_CONTROLLER,
     "                            if case .restricted = error { return .failed(.permission) }\n"
     "                            return .failed(.requestFailed)\n"
     "                        }\n"
     "                        self.chatInteraction.update({ $0.updatedInterfaceState({ $0.updatedEditState({ $0?.withUpdatedLoadingState(.none) }) }) })\n"
     "                        alert(for: context.window, info: L.unscoped.unknownError)\n",
     "                            if case .restricted = error { return .failed(.permission) }\n"
     "                            return .failed(.requestFailed)\n"
     "                        }\n"
     "                        self.chatInteraction.update({ $0.updatedInterfaceState({ $0.updatedEditState({ $0?.withUpdatedLoadingState(.none) }) }) })\n"
     "                        if case .mentionAllForbidden = error {\n"
     "                            // pluma: only admins may mention everyone in the group (task 119).\n"
     "                            alert(for: context.window, info: L.pluma.mentionAllForbidden)\n"
     "                        } else {\n"
     "                            alert(for: context.window, info: L.unscoped.unknownError)\n"
     "                        }\n", 1),
    (RICH_EDITOR,
     ".start(error: { _ in\n            showModalText(for: context.window, text: L.unscoped.unknownError)\n        })\n",
     ".start(error: { error in\n"
     "            if case .mentionAllForbidden = error {\n"
     "                // pluma: only admins may mention everyone in the group (task 119).\n"
     "                showModalText(for: context.window, text: L.pluma.mentionAllForbidden)\n"
     "            } else {\n"
     "                showModalText(for: context.window, text: L.unscoped.unknownError)\n"
     "            }\n"
     "        })\n", 1),
    # A tap on "@all": a mention entity goes straight to followResolvedName
    # (ChatMessageEntities.swift 155-160 → InAppLinks.swift 1384), which would
    # resolve "all" and fail. A Telegram username cannot be 3 letters, so no
    # real name is lost (iOS MENTION_ALL_TAP).
    (IN_APP_LINKS, "    case let .followResolvedName(_, username, postId, forceProfile, context, action, callback):\n",
     "    case let .followResolvedName(_, username, postId, forceProfile, context, action, callback):\n"
     "        // pluma: \"@all\" mentions every member of the group; there is no one to open (task 119).\n"
     "        if username.lowercased() == \"@all\" || username.lowercased() == \"all\" {\n"
     "            afterComplete(false)\n"
     "            return\n"
     "        }\n", 1),
)
MENTION_ALL_PINS = (
    (GROUP_PERMISSIONS, "    (.banPinMessages, .pinMessages),\n    (.banEditRank, .banMembers),\n", 1),
    (CORE_RIGHTS, "banMentionAll", None),
    (CORE_PENDING, "case mentionAllForbidden", 1),
    (CORE_EDIT, "case mentionAllForbidden", 1),
)


# --- Dictator and Loom plugins: left out of version 1 -----------------------------------------------
# The owner's decision of 2026-12-09. Dictator, Telegram's separate assistant
# app, is installed and updated through the account (dictator_release,
# DictatorInstaller.swift 319-344), and the app talks to it at every login:
# the local agent socket and the harness poller (AppDelegate.swift 1547-1548;
# LocalAgentActionService.swift 288-311, AIAssistantService.swift 185-200),
# which would pair Pluma with a Telegram Dictator on the same Mac. None of it
# starts; the Settings row (settingsDictatorStatus is "Install" when Dictator
# is absent) and the dictator link are gone. Loom plugins are loaded for the
# current account (AppDelegate.swift 249 → LoomPluginsInstall.swift 38-50);
# with no account for them nothing loads, no plugin link opens
# (LoomPluginsInstall.swift 68-73), no studio is made (126-135) and no plugin
# contributes menus, tabs or panels (refreshHooks, 229-).
APP_DELEGATE = "Telegram-Mac/app/AppDelegate.swift"
DICTATOR_PINS = (
    (SETTINGS_ACTIONS, '        case "dictator": return source.dictatorStatus != nil ? .dictator : nil\n', 1),
)
DICTATOR_EDITS = (
    (SETTINGS_DATA, "AppActions.perform(.settingsDictatorStatus, context) ?? .single(nil)",
     "Signal<String?, NoError>.single(nil)", 1),
    (SETTINGS_DATA, "        let apply = combineLatest(queue: prepareQueue,",
     "        // pluma: no Dictator row: Dictator is left out of version 1.\n        let apply = combineLatest(queue: prepareQueue,", 1),
    (IN_APP_LINKS,
     "    case let .dictator(_, context):\n        AppActions.perform(.settingsDictatorOpen, context)\n        afterComplete(true)\n",
     "    case .dictator:\n        // pluma: no Dictator (left out of version 1).\n        afterComplete(true)\n", 1),
    (APP_DELEGATE,
     "                            LocalAgentActionService.shared.start(context: context.context)\n"
     "                            activateAIAssistant(context: context.context)\n",
     "                            // pluma: no Dictator in version 1: no local agent socket, no polling of the harness.\n", 1),
    (APP_DELEGATE, "                TelegramLoomPlugins.activate(contextValue, passcode: isPasscodeLocked)\n",
     "                // pluma: no Loom plugins in version 1: no account loads them.\n"
     "                TelegramLoomPlugins.activate(nil, passcode: isPasscodeLocked)\n", 1),
)


# --- The core: account directories ---------------------------------------------------------------
# I-116: a fresh install keeps its account directories; the upstream fix is in
# this core (AccountManager.swift removeUnusedAccountDirectories, which matches
# the directories with the records in one transaction), called from
# SharedAccountContext.swift 563. Pinned with pluma-ios's ACCOUNT_CLEANUP_GUARDS
# (its patch.py 5645-5651), which its core mode does not run.
SHARED_CONTEXT = "Telegram-Mac/account/SharedAccountContext.swift"
CORE_ACCOUNT_MANAGER = "submodules/telegram-ios/submodules/TelegramCore/Sources/Account/AccountManager.swift"
CORE_PINS = (
    (SHARED_CONTEXT, "managedCleanupAccounts(", 1),
    (CORE_ACCOUNT_MANAGER, "removeUnusedAccountDirectories(accountManager: accountManager, rootPath: rootPath, "
     "currentTemporarySessionId: currentTemporarySessionId)", 1),
    (CORE_ACCOUNT_MANAGER, "    return accountManager.transaction { transaction -> [URL] in\n        var validPaths = Set<String>()\n"
     "        for record in transaction.getRecords() {\n", 1),
    (CORE_ACCOUNT_MANAGER, "        if let record = transaction.getCurrentAuth() {\n", 1),
    (CORE_FEED, "public let newsFeedApiIsAvailable = true\n", 1),
)


def edits(c):
    return (PREMIUM_EDITS + BUSINESS_EDITS + BOOST_EDITS + GIFT_EDITS + BIRTHDAY_EDITS + AI_EDITS + SPEECH_EDITS
            + VIDEO_EDITS + LOGIN_EDITS + SERVICE_EDITS + MENTION_ALL_EDITS + DICTATOR_EDITS)


PINS = (DICTATOR_PINS + PREMIUM_PINS + GIFT_PINS + AI_PINS + NEWS_PINS + VIDEO_PINS + LOGIN_PINS + SERVICE_PINS + MENTION_ALL_PINS
        + CORE_PINS)


def check_pins(tree, c=None):
    """The pins before the patch, or after it (with c): then counting what the
    edits themselves add."""
    for rel, s, count in PINS:
        found = tree.count(rel, s)
        if c is not None and count is not None:
            count += sum((new.count(s) - old.count(s)) * n for r, old, new, n in edits(c) if r == rel)
        if (found == 0) if count is None else (found != count):
            raise PatchError(f"{rel}: {found} occurrences of {s.strip()[:80]!r}, expected {count or 'some'}; upstream changed it")
    for rel, count in AI_OPENER_FILES.items():
        found = len(AI_OPENER.findall(tree.read(rel)))
        if found != count:
            raise PatchError(f"{rel}: {found} ways into the AI editor's input mode, expected {count}; upstream changed them")


def patch(tree, c):
    check_pins(tree)
    for rel, old, new, count in edits(c):
        tree.replace(rel, old, new, count)
    patch_strings(tree, c)


# --- verify -----------------------------------------------------------------------------------------

def swift_sources(tree, dirs=("Telegram-Mac", "packages"), suffixes=(".swift",)):
    for d in dirs:
        for p in sorted(tree.path(d).rglob("*")):
            rel = p.relative_to(tree.root).as_posix()
            if (p.suffix in suffixes and not p.is_symlink() and p.is_file()
                    and not any(part.endswith("Tests") for part in rel.split("/")[:-1])):
                yield rel


def verify_edits(tree, c):
    check_pins(tree, c)
    for rel, old, new, count in edits(c):
        if tree.count(rel, new) < count:
            raise PatchError(f"{rel}: Pluma's edit is not in place: {new.strip()[:80]!r}")
        if old not in new and tree.count(rel, old) != 0:
            raise PatchError(f"{rel}: upstream's text is still there: {old.strip()[:80]!r}")


def verify_ways_in(tree):
    """No way into a removed feature is left, whatever text upstream used."""
    # The Premium star is drawn nowhere in the app's UI code.
    for rel in swift_sources(tree, ("packages",)):
        if rel.startswith("packages/PremiumStatusUI/") or "/Labs/" in rel:
            continue
        text = tree.read(rel)
        if '"icon.peerPremium' in text and "isPremium" in text:
            for line in text.splitlines():
                if "icon.peerPremium" in line and "isPremium" in line:
                    raise PatchError(f"{rel}: the Premium star is still drawn after a name: {line.strip()[:100]}")
    if "peer.isPremium" in tree.read(PREMIUM_STATUS):
        raise PatchError(f"{PREMIUM_STATUS}: the Premium star still follows peer.isPremium")
    # The AI editor: every opener of the input mode is gated off, and no other
    # file opens it.
    for rel in swift_sources(tree):
        if rel in AI_OPENER_FILES or rel.startswith("packages/TranslateUI/"):
            continue
        if AI_OPENER.search(tree.read(rel)):
            raise PatchError(f"{rel}: opens the AI message editor")
    if 'ToolButton(id: "ai"' in tree.read(RICH_EDITOR_LOOM):
        raise PatchError(f"{RICH_EDITOR_LOOM}: the rich text editor still has the AI button")
    # Dictator and Loom plugins start nowhere.
    for rel in swift_sources(tree, ("Telegram-Mac",)):
        text = tree.read(rel)
        if rel.endswith("hooks/LocalAgentHooksInstall.swift"):
            continue
        for call in ("LocalAgentActionService.shared.start(", "activateAIAssistant(", ".settingsDictatorOpen", ".settingsDictatorStatus"):
            if call in text:
                raise PatchError(f"{rel}: Dictator is still reachable ({call})")
        if "TelegramLoomPlugins.activate(" in text and "TelegramLoomPlugins.activate(nil," not in text:
            raise PatchError(f"{rel}: Loom plugins are still loaded for an account")
    # The Settings row's action stays upstream's: it is resolved only with a
    # Dictator status (pinned), which nothing gives any more.
    for rel in swift_sources(tree, ("packages",)):
        text = tree.read(rel)
        allowed = 1 if rel == SETTINGS_ACTIONS else 0
        if text.count("AppActions.perform(.settingsDictatorOpen") != allowed or "AppActions.perform(.settingsDictatorStatus" in text:
            raise PatchError(f"{rel}: Dictator is still reachable from the UI")
    if tree.read(APP_DELEGATE).count("TelegramLoomPlugins.activate(") != 1:
        raise PatchError(f"{APP_DELEGATE}: Loom plugins are activated somewhere else")
    # Gifts and Stars: the shop and balance screens are closed where they are made.
    for rel in (GIFTING, PREMIUM_GIFTING, STAR_LIST):
        if tree.read(rel).count("guard !context.premiumIsBlocked, let environment") != 1:
            raise PatchError(f"{rel}: the shop opens while nothing is sold")
    # Login: Telegram's help about SMS is reached from no code screen.
    if '"smsAppError"' in tree.read(AUTH_LIBRARY):
        raise PatchError(f"{AUTH_LIBRARY}: a code screen still leads to Telegram's help about SMS")
    code = tree.read(AUTH_CODE_LOOM)
    if "pirate_flag" in code or "Login.Next.Fragment" in code or "Login.New.Code.FragmentInfo" in code:
        raise PatchError(f"{AUTH_CODE_LOOM}: the code screen still sends the person to Fragment")


def verify(tree, c):
    verify_edits(tree, c)
    verify_strings(tree, c)
    verify_generated(tree)
    verify_ways_in(tree)

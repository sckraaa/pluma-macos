"""Pluma's edits of the app: brand (task 122 of the server repository,
docs/tasks/122-macos-port/macos-brand.md and its check).

The name Pluma in what the user reads (bundles, code, the bundled strings), the
links of Pluma's site in place of t.me and Telegram's sites, no way into
Telegram's FAQ and support, server error codes shown as texts, upstream's
English literals as string keys, and Pluma's images in place of Telegram's.

The bundled .strings files are UTF-16 with a byte order mark (some MainMenu
files are UTF-8): they are read and written here in their own encoding, so an
untouched entry keeps its bytes. New keys (Pluma's own) are appended to the
English catalog; the app resolves a key it has no generated accessor for by
name (packages/Localization/Sources/Localization/LocalizableExtension.swift:130,
translate(key:_:); Loom's l10n("key") the same), so nothing is regenerated.
"""
import hashlib
import pathlib
import re

from plumatree import PatchError

# --- Files -------------------------------------------------------------------

STRINGS = "Telegram-Mac/en.lproj/Localizable.strings"
PLUGIN_STRINGS = "Telegram-Mac/{}.lproj/Localizable.strings"
SHARE_STRINGS = "TelegramShare/{}.lproj/Localizable.strings"

LINK_PARSING = "packages/TelegramLinks/Sources/TelegramLinks/LinkParsing.swift"
IN_APP_LINKS = "Telegram-Mac/utils/InAppLinks.swift"
EXPORT_MANAGER = "packages/ChatExportUI/Sources/ChatExportUI/ChatExportManager.swift"
EXPORT_VIEWER = "packages/ChatExportUI/Sources/ExportArchive/ExportViewerPage.swift"
EXPORT_HTML = "packages/ChatExportUI/Sources/ChatExportUI/ChatExportHtmlWriter.swift"
QR_STUDIO = "packages/QrStudioUI/Sources/QrStudioUI/QrStudioLoomLibrary.swift"
LOCALIZATION = "packages/Localization/Sources/Localization/LocalizableExtension.swift"
STARS_HOOKS = "Telegram-Mac/packages-integration/hooks/StarsHooksInstall.swift"
LOOM_UI = "Telegram-Mac/packages-integration/hooks/LoomUIInstall.swift"
SETTINGS = "packages/SettingsUI/Sources/SettingsUI/"
SETTINGS_ROOT = SETTINGS + "Loom/settings.root.loom"
SETTINGS_LOGOUT = SETTINGS + "Loom/settings.logout.loom"
SETTINGS_SEARCHABLE = SETTINGS + "SettingsSearchableItems.swift"
SETTINGS_SEARCH = SETTINGS + "SettingsSearchLoomLibrary.swift"
SETTINGS_SECTION = "packages/TelegramLinks/Sources/TelegramLinks/InAppSettingsSection.swift"
PASSPORT = "packages/PassportUI/Sources/PassportUI/PassportLoomLibrary.swift"
ACCOUNT_SETUP = "Telegram-Mac/account/AccountManagerSetup.swift"
REMOTE_ANIMATIONS ="packages/LocalAnimations/Sources/LocalAnimations/Resources/remote_animations.json"

# --- The bundled strings -----------------------------------------------------

# An entry of a .strings file, "key" = "value";, where the value may span
# lines: the key with what precedes the value, the value, the end (as Pluma
# iOS's rename_strings).
STRINGS_ENTRY = re.compile(r'^("(?:[^"\\]|\\.)*"\s*=\s*")((?:[^"\\]|\\.)*)(";)', re.M)
# The name as a word, also right after an escaped line break (\nTelegram), and
# before a hyphen ("Telegram-Konto" is a compound of the name). Keys never
# change; URLs (telegram.org) and longer tokens are not words of the name.
TELEGRAM_WORD = re.compile(r"(?:(?<![0-9A-Za-z_])|(?<=\\n))(Telegram|TELEGRAM)(?![0-9A-Za-z_])")
# The entries of the English catalog that name Telegram, and how many times
# they do, in the pinned commit. Nothing keeps the name: the texts that say
# "signed by Telegram" belong to Loom plugins and the Dictator, which this
# build leaves out (owner, 2026-12-09), and no text says who made a model.
STRINGS_RENAMED = (832, 907)
# The bundled translations of the Loom plugin texts (the app reads them before
# the server's pack, LocalizableExtension.swift:553-561) and of the share
# extension's one text naming the app: (entries, occurrences) per language.
PLUGIN_RENAMED = {"de": (15, 15), "es": (15, 15), "it": (15, 15), "nl": (15, 15), "pt-BR": (15, 15),
                  "ru": (13, 13), "uk": (13, 13)}
SHARE_RENAMED = {"de": (1, 1), "es": (1, 1), "it": (1, 1), "nl": (1, 2), "pt-BR": (1, 2)}

# A link of Telegram's link host in a value: t.me as a host, not inside
# another word (ft.me, rt.mention).
STRINGS_TME = re.compile(r"(?<![0-9A-Za-z_.])t\.me(?![0-9A-Za-z_])")
# The entries that keep a t.me link: Telegram's own bots and the scripting
# help of mini apps, the services of Telegram they name (iOS I-088, Desktop
# D-082).
STRINGS_TME_KEPT = ("Bot.Grossing.Disclaimer.Alert.Text", "AboutCocoon.Footer", "MiniAppActions.NoneOpen")
# Pluma's own login texts that name the Telegram app on purpose: a login code
# reaches the person through it (task 076). area_features adds them after this
# module; iOS keeps the same keys as they are (pluma-ios verify_names).
STRINGS_TELEGRAM_APP_KEYS = ("Pluma.Login.CheckTelegramTitle", "Pluma.Login.CheckTelegramText",
                             "Pluma.Login.OpenTelegram", "Pluma.Login.NotDeliveredTitle",
                             "Pluma.Login.NotDeliveredText", "Pluma.Login.OpenTelegramSettings")


def read_strings(tree, rel):
    """The text of a .strings file and whether it is UTF-16 (with its BOM)."""
    data = tree.path(rel).read_bytes()
    if data.startswith(b"\xff\xfe"):
        return data[2:].decode("utf-16-le"), True
    return data.decode("utf-8"), False


def write_strings(tree, rel, text, utf16):
    # Through a symbolic link, as plumatree's Tree.write.
    data = b"\xff\xfe" + text.encode("utf-16-le") if utf16 else text.encode("utf-8")
    tree.path(rel).resolve().write_bytes(data)


def rename_strings(text, name):
    """The values of a .strings file with the word Telegram (TELEGRAM) as
    name; returns the text, the entries changed and the occurrences."""
    entries = occurrences = 0

    def entry(m):
        nonlocal entries, occurrences
        value, n = TELEGRAM_WORD.subn(lambda w: name if w.group(1) == "Telegram" else name.upper(), m.group(2))
        if n:
            entries += 1
            occurrences += n
        return m.group(1) + value + m.group(3)

    return STRINGS_ENTRY.sub(entry, text), entries, occurrences


def strings_edits(c):
    """Entries of the English catalog, after the rename, whose links lead to
    Telegram: (old entry, new entry). Each occurs once."""
    host, name = c.site_host, c.app_name
    return (
        # Public links of a group (iOS I-105, Desktop lng_group_about3).
        ('"EmptyGroupInfo.Line3" = "• Public links such as t.me/title";',
         f'"EmptyGroupInfo.Line3" = "• Public links such as {host}/title";'),
        # Premium's public links (Desktop D-110, Web K PublicLinksLimitSubtitle).
        ('"Premium.Boarding.Double.PublicLinks.Info" = "Reserve up to %@ t.me/username links";',
         f'"Premium.Boarding.Double.PublicLinks.Info" = "Reserve up to %@ {host}/username links";'),
        # The proxy link the parser takes (iOS I-105 SocksProxySetup.QrCode.TMeLink).
        ('"ProxySettings.ExportDescription" = "If your clipboard contains socks5-link '
         '(**t.me/socks?server=127.0.0.1&port=80**) it will apply immediately";',
         '"ProxySettings.ExportDescription" = "If your clipboard contains socks5-link '
         f'(**{host}/socks?server=127.0.0.1&port=80**) it will apply immediately";'),
        # A username's link (iOS I-104).
        ('"TranslateModal.StyleByAuthor" = "Style by [@%1$@](https://t.me/%1$@)";',
         f'"TranslateModal.StyleByAuthor" = "Style by [@%1$@](https://{host}/%1$@)";'),
        # Telegram's site for the Mac app: Pluma's site (Web K appLinks,
        # identity E-4.4); the wording stays upstream's.
        (f'"Chat.Message.Unsupported" = "This message is not supported by your version of {name}. Please update '
         'to the latest version from the AppStore or install it from https://macos.telegram.org";',
         f'"Chat.Message.Unsupported" = "This message is not supported by your version of {name}. Please update '
         f'to the latest version from the AppStore or install it from {c.site}";'),
        # The crash recovery window, whose button opens Pluma's site (identity E-4.4).
        ('"CrashRecovery.FailedDetail" = "Try again, or download the latest version from macos.telegram.org.";',
         f'"CrashRecovery.FailedDetail" = "Try again, or download the latest version from {host}.";'),
        ('"CrashRecovery.OpenWebsite" = "Open macos.telegram.org";',
         f'"CrashRecovery.OpenWebsite" = "Open {host}";'),
        (f'"CrashRecovery.WebsiteDetail" = "The newest {name} is always at macos.telegram.org.";',
         f'"CrashRecovery.WebsiteDetail" = "The newest {name} is always at {host}.";'),
        ('"CrashRecovery.WebsiteLink" = "Download from macos.telegram.org";',
         f'"CrashRecovery.WebsiteLink" = "Download from {host}";'),
    )


def new_keys(c):
    """Pluma's own keys, appended to the English catalog; the server's macos
    pack carries their translations."""
    return (
        ("Pluma.Gift.ShownOnProfile", f"You started displaying **%1$@ #%2$@** on your {c.app_name} profile page."),
        ("Pluma.Emoji.FocusFilterSet", "This emoji will be used for system Focus Mode"),
        ("Pluma.ChatExport.Unverified", "Could not check this chat"),
        ("Pluma.ChatExport.FolderFailed", "Could not create export folder"),
        ("Pluma.ChatExport.HistoryFailed", "Could not load message history"),
        ("Pluma.ChatExport.WriteFailed", "Could not write export files: %@"),
        ("Pluma.ChatExport.PaginationFailed", "Could not load the next part of the message history"),
    )


def patch_strings(tree, c):
    text, utf16 = read_strings(tree, STRINGS)
    text, entries, occurrences = rename_strings(text, c.app_name)
    if (entries, occurrences) != STRINGS_RENAMED:
        raise PatchError(f"{STRINGS}: Telegram in {entries} entries ({occurrences} times), expected "
                         f"{STRINGS_RENAMED[0]} ({STRINGS_RENAMED[1]} times); upstream changed the strings")
    for old, new in strings_edits(c):
        if text.count(old) != 1:
            raise PatchError(f"{STRINGS}: {text.count(old)} occurrences of {old[:80]!r}, expected 1; upstream changed it")
        text = text.replace(old, new)
    keys = {m.group(1).split('"')[1] for m in STRINGS_ENTRY.finditer(text)}
    if not text.endswith("\n"):
        raise PatchError(f"{STRINGS}: does not end with a line break; upstream changed it")
    text += "\n/* Pluma */\n"
    for key, value in new_keys(c):
        if key in keys:
            raise PatchError(f"{STRINGS}: already has {key}; upstream changed it")
        text += f'"{key}" = "{value}";\n'
    write_strings(tree, STRINGS, text, utf16)

    for renamed, pattern in ((PLUGIN_RENAMED, PLUGIN_STRINGS), (SHARE_RENAMED, SHARE_STRINGS)):
        for lang, expected in renamed.items():
            rel = pattern.format(lang)
            text, utf16 = read_strings(tree, rel)
            text, entries, occurrences = rename_strings(text, c.app_name)
            if (entries, occurrences) != expected:
                raise PatchError(f"{rel}: Telegram in {entries} entries ({occurrences} times), expected "
                                 f"{expected[0]} ({expected[1]} times); upstream changed the strings")
            write_strings(tree, rel, text, utf16)


def verify_strings(tree, c):
    text, _ = read_strings(tree, STRINGS)
    values = {}
    for m in STRINGS_ENTRY.finditer(text):
        key = m.group(1).split('"')[1]
        values[key] = m.group(2)
        if TELEGRAM_WORD.search(m.group(2)) and key not in STRINGS_TELEGRAM_APP_KEYS:
            raise PatchError(f"{STRINGS}: {m.group(0)[:80]!r} still names Telegram")
        if (STRINGS_TME.search(m.group(2)) and key not in STRINGS_TME_KEPT) or "macos.telegram.org" in m.group(2):
            raise PatchError(f"{STRINGS}: {m.group(0)[:80]!r} links to Telegram's link host or Mac site")
    for _, new in strings_edits(c):
        if text.count(new) != 1:
            raise PatchError(f"{STRINGS}: {new[:80]!r} is not there")
    for key, value in new_keys(c):
        if values.get(key) != value:
            raise PatchError(f"{STRINGS}: Pluma's key {key} is not there")
    for renamed, pattern in ((PLUGIN_RENAMED, PLUGIN_STRINGS), (SHARE_RENAMED, SHARE_STRINGS)):
        for lang in renamed:
            rel = pattern.format(lang)
            for m in STRINGS_ENTRY.finditer(read_strings(tree, rel)[0]):
                if TELEGRAM_WORD.search(m.group(2)):
                    raise PatchError(f"{rel}: {m.group(0)[:80]!r} still names Telegram")


# --- Code and plists -----------------------------------------------------------

# The XPC services' display names (Activity Monitor, crash dialogs and privacy
# prompts name them): service folder, upstream's line, Pluma's.
XPC_NAMES = (
    ("AudioDecodeService", "\t<string>Telegram Audio Decoder</string>\n", "\t<string>{} Audio Decoder</string>\n"),
    ("CodeHighlightService", "\t<string>Telegram Code Highlighting</string>\n",
     "\t<string>{} Code Highlighting</string>\n"),
    ("DocumentService", "\t<string>Telegram Documents</string>\n", "\t<string>{} Documents</string>\n"),
    ("ImageDecodeService", "<key>CFBundleDisplayName</key><string>Telegram Images</string>",
     "<key>CFBundleDisplayName</key><string>{} Images</string>"),
    ("LiveCaptionsService", "\t<string>Telegram Live Captions</string>\n", "\t<string>{} Live Captions</string>\n"),
    ("LoomAssetService", "\t<string>Telegram Loom Assets</string>\n", "\t<string>{} Loom Assets</string>\n"),
    ("LoomCMSVerifier", "\t<string>Telegram Loom Assets</string>\n", "\t<string>{} Loom Assets</string>\n"),
    ("LoomCompileService", "\t<string>Telegram Interface Compiler</string>\n",
     "\t<string>{} Interface Compiler</string>\n"),
    ("LottieRenderService", "\t<string>Telegram Animations</string>\n", "\t<string>{} Animations</string>\n"),
    ("MediaDecodeService", "\t<string>Telegram Media Decode</string>\n", "\t<string>{} Media Decode</string>\n"),
    ("ModelPreviewService", "\t<string>Telegram 3D Preview</string>\n", "\t<string>{} 3D Preview</string>\n"),
    ("WidgetService", "\t<string>Telegram Widgets</string>\n", "\t<string>{} Widgets</string>\n"),
)

# The function that turns a server answer that is an error code into a text
# (Desktop D-113, Lang::ErrorText): the code goes to the log, the user reads
# upstream's generic texts, which Telegram's packs translate. Logger is
# TelegramCore's, which the file imports.
ERROR_TEXT_FUNC = (
    "// pluma: the text for a server answer that is an error code (A-Z, 0-9, _), never the\n"
    "// code itself; the code goes to the log.\n"
    "public func plumaErrorText(_ text: String) -> String {\n"
    '    guard !text.isEmpty, text.unicodeScalars.allSatisfy({ ("A"..."Z").contains($0) || '
    '("0"..."9").contains($0) || $0 == "_" }) else {\n'
    "        return text\n"
    "    }\n"
    '    Logger.shared.log("ServerError", "\\(text), shown as a text")\n'
    '    if text.hasPrefix("FLOOD_WAIT_") || text.hasPrefix("FLOOD_PREMIUM_WAIT_") {\n'
    '        return _NSLocalizedString("TwoStepAuth.FloodError")\n'
    "    }\n"
    '    return _NSLocalizedString("Error.AnError")\n'
    "}\n"
    "\n"
)

# Where the app shows the text of a 406 answer (.serverProvided carries the
# server's error description: TelegramCore ChannelCreation.swift:43-44,
# CallSessionManager.swift:1726-1727, Stars.swift:1701-1702,
# StarGifts.swift:4329-4330, Communities.swift:340, 439), and the passport
# form's error (RequestSecureIdForm.swift:259-263; Pluma's server blocks
# account.getAuthorizationForm): file, upstream's text, the text it shows that
# goes through plumaErrorText, and whether the file must import Localization.
SERVER_TEXTS = (
    ("packages/ComposeUI/Sources/ComposeUI/ComposeActions.swift",
     "                case let .serverProvided(error):\n                    text = error\n",
     "text = error\n", False),
    ("packages/ComposeUI/Sources/ComposeUI/CreateChannelLoomLibrary.swift",
     "                case let .serverProvided(text):\n                    reply(nil, text, false)\n",
     "reply(nil, text,", False),
    ("packages/CallsUI/Sources/CallsUI/CallScreenController.swift",
     "    case let .serverProvided(text):\n        return text\n", "return text\n", False),
    ("packages/CommunityUI/Sources/CommunityUI/CommunityAddLoomLibrary.swift",
     '                        call.send("addChatResult", [.string("serverProvided"), .string(text)])\n',
     ".string(text)", True),
    (STARS_HOOKS, "        case let .serverProvided(text):\n            return .custom(text)\n", ".custom(text)", True),
    (STARS_HOOKS, "                case let .serverProvided(text):\n"
                  "                    showGiftTransferError(window: window, info: text, analyticsContext: analyticsContext)\n",
     "info: text,", False),
    (STARS_HOOKS, "    case let .serverProvided(text):\n        alert(for: window, info: text, onDeinit: { presentation.end() })\n",
     "info: text,", False),
    ("packages/SelectColorUI/Sources/SelectColorUI/SelectColorLoomLibrary.swift",
     "                    case let .serverProvided(value): text = value\n", "text = value\n", False),
    ("packages/StarsUI/Sources/StarsUI/StarGiftNftLoomLibrary.swift",
     "                            case let .serverProvided(value):\n                                errorText = value\n",
     "errorText = value\n", False),
    ("packages/StarsUI/Sources/StarsUI/StarPurchaseLoomLibrary.swift",
     '                case let .serverProvided(message): fail("", message)\n', 'fail("", message)', True),
    ("packages/StarsUI/Sources/StarsUI/Star_AuctionBidLoomLibrary.swift",
     "        case let .serverProvided(text): return [.null, .string(text)]\n", ".string(text)", False),
    ("packages/StarsUI/Sources/StarsUI/PreviewStarGiftLoomLibrary.swift",
     '                        call.send(event, [.string("serverProvided"), .string(value)])\n', ".string(value)", False),
    ("packages/PaymentsUI/Sources/PaymentsUI/PaymentsCheckoutLoomLibrary.swift",
     "            case let .serverProvided(text): return [.null, .string(text)]\n", ".string(text)", True),
    ("Telegram-Mac/packages-integration/bridges/WalletUIIntegration.swift",
     "    case let .serverProvided(text): return text\n", "return text\n", False),
    (IN_APP_LINKS, "            case .serverError(let text):\n                alert(for: getWindow(context), info: text)\n",
     "info: text)", False),
)


def server_text_edit(old, shown):
    """old with the shown value (the last identifier of shown) wrapped."""
    if old.count(shown) != 1:
        raise PatchError(f"{shown!r} is not once in {old!r}")
    m = list(re.finditer(r"[A-Za-z]+", shown))[-1]
    return old.replace(shown, shown[:m.start()] + f"plumaErrorText({m.group(0)})" + shown[m.end():])


def edits(c):
    """(file, upstream's text, Pluma's, how many times)."""
    name, site, host, scheme = c.app_name, c.site, c.site_host, c.scheme
    result = []
    for service, old, new in XPC_NAMES:
        result.append((f"Telegram-Mac/{service}/Info.plist", old, new.format(name), 1))
    result += [
        # The usage text of system audio capture names the app (iOS I-035).
        ("Telegram-Mac/Info.plist", "\t<string>Telegram records the sound of your calls",
         f"\t<string>{name} records the sound of your calls", 1),
        # The name in code: alert headers, the window title, notifications,
        # About, logout, passcode, export, web apps (iOS CODE_NAMES, Desktop
        # D-013). The menu bar's comes from CFBundleName (identity E-1.4). The
        # share extension's copy, TelegramUtilsShare/System.swift, is a
        # symbolic link to this file.
        ("packages/TelegramUtils/Sources/TelegramUtils/System.swift",
         'public let appName = "Telegram"\n', f'public let appName = "{name}"\n', 1),
        # The default header of most alerts; its neighbours (Alerts.swift:33,
        # 38) already default to appName.
        ("packages/AlertsUI/Sources/AlertsUI/Alerts.swift",
         'public func alert(for window:Window, header:String? = "Telegram", info:String?,',
         "public func alert(for window:Window, header:String? = appName, info:String?,", 1),
        # The same in the wallet's alerts; appName is TelegramUtils', a
        # dependency of WalletUI (WalletSendLoomLibrary.swift imports it).
        ("packages/WalletUI/Sources/WalletUI/WalletUIEnvironment.swift",
         "import Localization\n", "import Localization\nimport TelegramUtils\n", 1),
        ("packages/WalletUI/Sources/WalletUI/WalletUIEnvironment.swift",
         'header: String? = "Telegram", info: String?', "header: String? = appName, info: String?", 2),
        # Spotlight's results.
        ("Telegram-Mac/utils/Spotlight.swift", '    attributeSet.contentDescription = "Popular contact in telegram"\n',
         f'    attributeSet.contentDescription = "Popular contact in {name}"\n', 1),
        ("Telegram-Mac/utils/Spotlight.swift", '    attributeSet.creator = "Telegram"\n',
         f'    attributeSet.creator = "{name}"\n', 1),
        # Gatekeeper's "downloaded by" of the files the app saves.
        ("packages/TelegramMediaUtils/Sources/TelegramMediaUtils/FileQuarantine.swift",
         'kLSQuarantineAgentNameKey as String: "Telegram",', f'kLSQuarantineAgentNameKey as String: "{name}",', 1),
        # The description of the keychain access object (Keychain Access and
        # its prompt show it) is identity's edit of the same line
        # (area_identity, ACCOUNT_SETUP); verify() checks the name is there.
        # The zip of a folder sent as a file.
        ("packages/ChatHistoryModel/Sources/ChatHistoryModel/SenderController.swift",
         'result = "Telegram Archive"', f'result = "{name} Archive"', 1),
        # The chat export's texts (Desktop D-013); the export stays English as
        # upstream's (Desktop D-110). The export folder's name stays upstream's,
        # as Desktop keeps its own.
        (EXPORT_MANAGER, '"Machine-readable JSON export of your Telegram data."',
         f'"Machine-readable JSON export of your {name} data."', 1),
        (EXPORT_MANAGER, '"If you allow access, contacts are continuously synced with Telegram."',
         f'"If you allow access, contacts are continuously synced with {name}."', 1),
        (EXPORT_MANAGER, '"Websites and bots you have logged into with Telegram."',
         f'"Websites and bots you have logged into with {name}."', 1),
        (EXPORT_MANAGER, 'title: "Telegram Data Export"', f'title: "{name} Data Export"', 1),
        ("packages/ChatExportUI/Sources/ExportArchive/EncryptedWebExport.swift",
         'public static let viewerFileName = "Telegram Export.html"',
         f'public static let viewerFileName = "{name} Export.html"', 1),
        ("packages/ChatExportUI/Sources/ExportArchive/EncryptedWebExport.swift",
         'public static let namePrefix = "Telegram Export"', f'public static let namePrefix = "{name} Export"', 1),
        (EXPORT_VIEWER, 'page.title || "Telegram Export"', f'page.title || "{name} Export"', 1),
        (EXPORT_VIEWER, "<title>Telegram Export</title>", f"<title>{name} Export</title>", 1),
        (EXPORT_VIEWER, "<h1>Telegram Export</h1>", f"<h1>{name} Export</h1>", 1),
        (EXPORT_VIEWER, "Enter the password Telegram showed when it was created.",
         f"Enter the password {name} showed when it was created.", 1),

        # Upstream's English literals shown to the user: string keys (iOS
        # I-136, Desktop D-110; new_keys).
        ("packages/ChatUI/Sources/ChatUI/ChatServiceContent+Gifts.swift",
         'text = "You started displaying **\\(gift.title) #\\(number)** on your Telegram profile page."',
         'text = translate(key: "Pluma.Gift.ShownOnProfile", [gift.title, number])', 1),
        ("packages/EntertainmentUI/Sources/EntertainmentUI/Loom/entertainment.emojies.loom",
         'ui.toast("This emoji will be used for system Focus Mode")',
         'ui.toast(l10n("Pluma.Emoji.FocusFilterSet"))', 1),
        # A bot's passport request without a nonce: a developer's text; the
        # same switch shows L.error.anError for its other failures.
        (IN_APP_LINKS,
         '            alert(for: getWindow(context), info: value.isModern ? "nonce is empty" : "payload is empty")\n',
         '            Logger.shared.log("SecureId", value.isModern ? "nonce is empty" : "payload is empty")\n'
         "            alert(for: getWindow(context), info: L.error.anError)\n", 1),
        # The chat export's failures, shown by showModalText
        # (ChatExportController.swift:180-181) and its progress screen
        # (export.account.progress.loom:74, 98).
        (EXPORT_MANAGER, 'private let chatExportUnverifiedText = "Could not check this chat"\n',
         "private var chatExportUnverifiedText: String {\n"
         '    return translate(key: "Pluma.ChatExport.Unverified", [])\n'
         "}\n", 1),
        (EXPORT_MANAGER, 'emit(.failed("Could not create export folder"))',
         'emit(.failed(translate(key: "Pluma.ChatExport.FolderFailed", [])))', 3),
        (EXPORT_MANAGER, 'emit(.failed("Could not load message history"))',
         'emit(.failed(translate(key: "Pluma.ChatExport.HistoryFailed", [])))', 2),
        (EXPORT_MANAGER, 'emit(.failed("Could not write export files: \\(error.localizedDescription)"))',
         'emit(.failed(translate(key: "Pluma.ChatExport.WriteFailed", [error.localizedDescription])))', 3),
        (EXPORT_MANAGER, 'emit(.failed("Message history pagination did not advance"))',
         'emit(.failed(translate(key: "Pluma.ChatExport.PaginationFailed", [])))', 1),

        # Links: Pluma's link host is recognised as t.me is (iOS I-103,
        # Desktop D-079). The prefix before the app config arrives, or if the
        # server omits me_url_prefix (Desktop D-080 internalLinksDomain).
        ("Telegram-Mac/account/AccountContext.swift",
         'getStringValue("me_url_prefix", orElse: "https://t.me/")',
         f'getStringValue("me_url_prefix", orElse: "{site}/")', 1),
        # The parser's hosts, and the site's own pages, which are not the app's
        # links (iOS isPlumaSiteLink, PLUMA_SITE_PATHS; Desktop SITE_PATHS).
        # The parser takes a host at the start or right after "/" within the
        # first 8 characters (LinkParsing.swift:268-270), so subdomains of the
        # site stay sites.
        (LINK_PARSING, 'public let telegram_me:[String] = ["telegram.me/","telegram.dog/","t.me/"]\n',
         f'public let telegram_me:[String] = ["telegram.me/","telegram.dog/","t.me/","{host}/"]\n'
         "\n"
         f"// pluma: the pages of the site {host} itself, its root and the first segments of its\n"
         "// paths, are a site's, not the app's links (the same list in every client).\n"
         "private let plumaSitePaths: Set<String> = [\n"
         '    "iphone", "ipad", "android", "mac", "windows", "linux", "web", "pero",\n'
         '    "app", "en", "dl", "ios", "collect", "assets", "_l", ".well-known",\n'
         '    "favicon.svg", "og.png", "apple-touch-icon.png", "404.html", "progress.json"\n'
         "]\n"
         "\n"
         "func isPlumaSiteLink(_ link: String) -> Bool {\n"
         '    let value = link.contains("://") ? link : "https://" + link\n'
         "    guard let components = URLComponents(string: value), let scheme = components.scheme?.lowercased(),\n"
         f'          scheme == "http" || scheme == "https", components.host?.lowercased() == "{host}" else {{\n'
         "        return false\n"
         "    }\n"
         '    guard let first = components.path.split(separator: "/").first else {\n'
         "        return true\n"
         "    }\n"
         "    return plumaSitePaths.contains(first.lowercased())\n"
         "}\n", 1),
        # Without it the host loop is skipped for the site (LinkParsing.swift:263-267).
        (LINK_PARSING, '        value.range(of: "telegram.").location != NSNotFound\n',
         '        value.range(of: "telegram.").location != NSNotFound ||\n'
         f'        value.range(of: "{host}").location != NSNotFound\n', 1),
        # A page of the site falls through to .external (LinkParsing.swift:1121)
        # and opens in the browser (iOS I-106, Desktop D-079).
        (LINK_PARSING, "    for domain in telegram_me {\n",
         f'    for domain in telegram_me where domain != "{host}/" || !isPlumaSiteLink(urlString) {{\n', 1),
        # plm:// is the app's own scheme: links in messages (Pluma Desktop and
        # iOS send plm://, D-014, I-039) open as tg:// does (iOS I-040).
        # normalizeURLScheme is the first step of parseInAppLink and returns
        # early for a lower-case scheme, so the check stands before that.
        (LINK_PARSING, "    let lowered = scheme.lowercased()\n    guard lowered != scheme else {\n",
         "    let lowered = scheme.lowercased()\n"
         f"    // pluma: {scheme}:// is the app's own scheme and reads as Telegram's tg://.\n"
         f'    if lowered == "{scheme}" {{\n'
         '        return ("tg" + String(string[colon...])) as NSString\n'
         "    }\n"
         "    guard lowered != scheme else {\n", 1),
        # Bot invite and contact token links are parsed before the host loop
        # (LinkParsing.swift:203-212).
        ("packages/TelegramLinks/Sources/TelegramLinks/BotInviteLink.swift",
         '["t.me", "telegram.me", "telegram.dog"].contains(host)',
         f'["t.me", "telegram.me", "telegram.dog", "{host}"].contains(host)', 1),
        ("packages/TelegramLinks/Sources/TelegramLinks/ContactTokenLink.swift",
         '["t.me", "telegram.me", "telegram.dog"].contains(host)',
         f'["t.me", "telegram.me", "telegram.dog", "{host}"].contains(host)', 1),
        # Lockdown Mode asks before a scheme-less link of the link host
        # (InAppLinks.swift:1100-1106).
        (IN_APP_LINKS, 'link.lowercased().hasPrefix("t.me/") || link.hasPrefix("@")',
         f'link.lowercased().hasPrefix("t.me/") || link.lowercased().hasPrefix("{host}/") || link.hasPrefix("@")', 1),
        # Texts with in-app links only keep the links of these hosts
        # (AttributedStringLinks.swift:23-37); Desktop keeps the site in its
        # DefaultWhitelistedDomains.
        ("Telegram-Mac/utils/AttributedStringLinks.swift",
         'let allowed = ["telegram.org", "telegram.dog", "telegram.me", "telegra.ph", "telesco.pe"]',
         f'let allowed = ["telegram.org", "telegram.dog", "telegram.me", "telegra.ph", "telesco.pe", "{host}"]', 1),
        # Links the app builds itself: a message's link in direct messages
        # (iOS SHARE_LINKS ChatMessageCopyLink.swift), mentions of the HTML
        # export (Desktop D-080), the QR codes of QR Studio (iOS
        # QrStudioScreen.swift). The random placeholder of QR Studio before
        # its token arrives ("https://t.me/contact/" + ...) is never opened.
        ("packages/ChatUI/Sources/ChatUI/ChatMessageCopyLink.swift",
         'return "https://t.me/c/\\(messageId.peerId.id._internalGetInt64Value())/\\(messageId.id)"',
         f'return "{site}/c/\\(messageId.peerId.id._internalGetInt64Value())/\\(messageId.id)"', 1),
        (EXPORT_HTML, 'wrap("<a href=\\"https://t.me/\\(escapeAttribute(username))\\">", "</a>")',
         f'wrap("<a href=\\"{site}/\\(escapeAttribute(username))\\">", "</a>")', 1),
        (QR_STUDIO, 'return "https://t.me/\\(addressName)?free=\\(token.token)"',
         f'return "{site}/\\(addressName)?free=\\(token.token)"', 1),
        (QR_STUDIO, 'return "https://t.me/+\\(phone)?free=\\(token.token)"',
         f'return "{site}/+\\(phone)?free=\\(token.token)"', 1),
        (QR_STUDIO, 'return "https://t.me/\\(addressName)"\n', f'return "{site}/\\(addressName)"\n', 1),
        (QR_STUDIO, 'return "https://t.me/+\\(user.phone ?? "")"', f'return "{site}/+\\(user.phone ?? "")"', 1),
        (QR_STUDIO, 'return "https://t.me/c/\\(self.peer.id.id._internalGetInt64Value())"',
         f'return "{site}/c/\\(self.peer.id.id._internalGetInt64Value())"', 1),
        # plm is a link scheme wherever tg is: the detector of typed links
        # (ObjcUtils.m:171-181, Desktop D-017/D-018), text and QR codes
        # recognised in pictures (Pluma's QR codes are plm://, identity
        # E-1.12), the export's allowed hrefs (Desktop D-014 SCHEME_LISTS) and
        # links inside opened documents.
        ("packages/ObjcUtils/Sources/ObjcUtils/ObjcUtils.m",
         '[scheme isEqualToString:@"ftp"] || [scheme isEqualToString:@"tg"] ||',
         f'[scheme isEqualToString:@"ftp"] || [scheme isEqualToString:@"tg"] || '
         f'[scheme isEqualToString:@"{scheme}"] ||', 1),
        ("packages/TextRecognizing/Sources/TextRecognizing/TextRecognizing.swift",
         '["http", "https", "tg", "ton", "mailto"].contains(scheme)',
         f'["http", "https", "{scheme}", "tg", "ton", "mailto"].contains(scheme)', 1),
        (EXPORT_HTML, '["http", "https", "tg", "ton", "tonsite", "mailto", "tel"]',
         f'["http", "https", "{scheme}", "tg", "ton", "tonsite", "mailto", "tel"]', 1),
        ("packages/DocumentXPC/Sources/DocumentXPC/DocumentSanitizedText.swift",
         '              ["http", "https", "tg"].contains(scheme) else { return nil }\n'
         '        if scheme != "tg", url.host?.isEmpty != false { return nil }\n',
         f'              ["http", "https", "{scheme}", "tg"].contains(scheme) else {{ return nil }}\n'
         f'        if scheme != "tg", scheme != "{scheme}", url.host?.isEmpty != false {{ return nil }}\n', 1),
        # Telegram's store page and site: Pluma's site (iOS I-111, identity
        # E-4.4). The update buttons of unsupported messages and update
        # prompts (APP_STORE builds), the "sign up on your phone first" alert.
        ("packages/TelegramUtils/Sources/TelegramUtils/AppConstants.swift",
         'public let itunesAppLink = "https://apps.apple.com/us/app/telegram/id747648890"',
         f'public let itunesAppLink = "{site}/"', 1),
        ("packages/AuthUI/Sources/AuthUI/Loom/auth.root.loom",
         '    auth.openExternal("https://telegram.org")\n', f'    auth.openExternal("{site}/")\n', 1),

        # No FAQ or support: Pluma's server does not serve help.getSupport,
        # and the FAQ is Telegram's (telegram.org/faq). iOS I-052, Desktop
        # D-030..D-032 (and the logout window's "Contact Support", desktop.md
        # 7.5 rebase). The section before ends with its own gap.
        (SETTINGS_ROOT,
         '        SectionRow(id: "faq", title: l10n("AccountSettings.FAQ"), image: "settingsFaq", '
         'active: "settingsFaqActive")\n'
         '        SectionRow(id: "ask", title: l10n("AccountSettings.AskQuestion"), image: "settingsAskQuestion", '
         'active: "settingsAskQuestionActive")\n'
         "        Gap(height: 20)\n",
         "        // pluma: no FAQ or support rows; they lead to Telegram's FAQ and support.\n", 1),
        # Settings search: no articles of Telegram's FAQ among the results.
        (SETTINGS_SEARCH,
         "                return combineLatest(searchableItems.get(), faqSearchableItems(context: context))\n"
         "                    |> mapToSignal { searchableItems, faqSearchableItems -> "
         "Signal<([SettingsSearchableItem<Context>], Bool), NoError> in\n"
         "                        let results = searchSettingsItems(items: searchableItems, query: state.request)\n"
         "                        let faqResults = searchSettingsItems(items: faqSearchableItems, query: state.request)\n"
         "                        let finalResults: [SettingsSearchableItem<Context>]\n"
         "                        if faqResults.first?.id == .faq(1) {\n"
         "                            finalResults = faqResults + results\n"
         "                        } else {\n"
         "                            finalResults = results + faqResults\n"
         "                        }\n"
         "                        return .single((finalResults, false))\n"
         "                    }\n",
         "                // pluma: no results from Telegram's FAQ (telegram.org/faq).\n"
         "                return searchableItems.get()\n"
         "                    |> map { searchableItems -> ([SettingsSearchableItem<Context>], Bool) in\n"
         "                        return (searchSettingsItems(items: searchableItems, query: state.request), false)\n"
         "                    }\n", 1),
        # The links tg://settings/ask-question and tg://settings/faq: an
        # unknown section is nil (InAppSettingsSection.swift default), as
        # Desktop's HELP_ROUTES.
        (SETTINGS_SECTION,
         '        case "ask-question":\n            self = .ask_question\n        case "faq":\n            self = .faq\n',
         "        // pluma: no routes to Telegram's support or FAQ.\n", 1),
        # The logout window's "Contact Support"; the row before it becomes the
        # last of the card, which has no separator (SeparatedLogoutOption).
        (SETTINGS_LOGOUT,
         "        SeparatedLogoutOption {\n"
         '            LogoutOption(id: "changePhoneNumber", icon: "icon.logoutOptionChangePhoneNumber", '
         'title: l10n("LogoutOptions.ChangePhoneNumberTitle"), description: l10n("LogoutOptions.ChangePhoneNumberText"))'
         ".onTap { ui.closeModals(); navigate.changePhone() }\n"
         "        }\n"
         '        LogoutOption(id: "contactSupport", icon: "icon.logoutOptionContactSupport", '
         'title: l10n("LogoutOptions.ContactSupportTitle"), description: l10n("LogoutOptions.ContactSupportText"))'
         ".onTap(exclusive: true) {\n"
         '            let choice = await ui.choose(l10n("Account.Confirm.AskQuestion"), l10n("Account.Confirm.GoToFaq"))\n'
         "            if choice != nil {\n"
         "                ui.closeModals()\n"
         "                if choice == 1 { navigate.faq() } else { navigate.support() }\n"
         "            }\n"
         "        }\n",
         "        // pluma: no \"Contact Support\"; it leads to Telegram's support and FAQ.\n"
         '        LogoutOption(id: "changePhoneNumber", icon: "icon.logoutOptionChangePhoneNumber", '
         'title: l10n("LogoutOptions.ChangePhoneNumberTitle"), description: l10n("LogoutOptions.ChangePhoneNumberText"))'
         ".onTap { ui.closeModals(); navigate.changePhone() }\n", 1),
        # The Loom actions stay registered, so a screen that names them (the
        # passport's "More Info", passport.main.loom:42) gets no unknown
        # action; they open nothing (Desktop removed every opener, D-030).
        (LOOM_UI,
         '    libraries.implementAction("navigate.faq") { _, call in\n'
         "        guard let context = account(call) else { return }\n"
         "        openFaq(context: context)\n"
         "    }\n",
         "    // pluma: no Telegram FAQ (telegram.org/faq).\n"
         '    libraries.implementAction("navigate.faq") { _, _ in }\n', 1),
        (LOOM_UI,
         '    libraries.implementAction("navigate.support") { _, call in\n'
         "        guard let context = account(call) else { return }\n"
         "        _ = showModalProgress(signal: context.engine.peers.supportPeerId(), for: context.window)"
         ".start(next: { peerId in\n"
         "            guard let peerId = peerId else { return }\n"
         "            confirmLockdownChatNavigation(context: context, peerId: peerId) {\n"
         "                context.bindings.rootNavigation().push(ChatController(context: context, "
         "chatLocation: .peer(peerId)))\n"
         "            }\n"
         "        })\n"
         "    }\n",
         "    // pluma: no Telegram support (help.getSupport is Telegram's).\n"
         '    libraries.implementAction("navigate.support") { _, _ in }\n', 1),

        # Server error codes are never shown as they are (Desktop D-113).
        (LOCALIZATION, "public func _NSLocalizedString(_ key: String) -> String {\n",
         ERROR_TEXT_FUNC + "public func _NSLocalizedString(_ key: String) -> String {\n", 1),
        # The passport's save, delete and phone-check failures showed Swift
        # enum case names.
        (PASSPORT, '            alert(for: window, info: "\\(error)")\n',
         '            Logger.shared.log("SecureId", "\\(error)")\n'
         '            alert(for: window, info: translate(key: "Error.AnError", []))\n', 2),
        (PASSPORT, '                    alert(for: w, info: "\\(error)")\n',
         '                    Logger.shared.log("SecureId", "\\(error)")\n'
         '                    alert(for: w, info: translate(key: "Error.AnError", []))\n', 1),

        # The animations of the remote channel @macostgs (Telegram's): with no
        # channel the build keeps every animation in the bundle
        # (tools/remote-animations/manifest.py strip returns before its hash
        # check, :236-238), the app resolves no username and fetches nothing
        # (RemoteAnimations.swift channelPeerId nil), and Pluma's images
        # replace bundled ones (BRAND_REPLACED). About 2.5 MB more.
        (REMOTE_ANIMATIONS, ' "channelId": 4377936605,\n', ' "channelId": 0,\n', 1),
        (REMOTE_ANIMATIONS, ' "username": "macostgs",\n', ' "username": "",\n', 1),
    ]
    imported = set()
    for rel, old, shown, needs_import in SERVER_TEXTS:
        if needs_import and rel not in imported:
            imported.add(rel)
            result.append((rel, "import TelegramCore\n", "import TelegramCore\nimport Localization\n", 1))
        result.append((rel, old, server_text_edit(old, shown), 1))
    return tuple(result)


# The block of the settings search items of support and FAQ
# (SettingsSearchableItems.swift:649-674), from its first line through its
# last, both included.
SUPPORT_SEARCH_HEAD = ("            let support = SettingsSearchableItem<Context>(id: .support(0), "
                       "title: L.accountSettings.askQuestion,")
SUPPORT_SEARCH_TAIL = "            allItems.append(faq)\n"
SUPPORT_SEARCH_NEW = "            // pluma: no support or FAQ items (see settings.root.loom).\n"


def patch_support_search(tree):
    text = tree.read(SETTINGS_SEARCHABLE)
    if text.count(SUPPORT_SEARCH_HEAD) != 1 or text.count(SUPPORT_SEARCH_TAIL) != 1:
        raise PatchError(f"{SETTINGS_SEARCHABLE}: the support and FAQ items are not one block; upstream changed it")
    start = text.index(SUPPORT_SEARCH_HEAD)
    end = text.index(SUPPORT_SEARCH_TAIL) + len(SUPPORT_SEARCH_TAIL)
    block = text[start:end]
    if (end <= start or block.count("supportPeerId()") != 1 or block.count("cachedFaqInstantPage(") != 2
            or block.count("allItems.append(") != 2):
        raise PatchError(f"{SETTINGS_SEARCHABLE}: the support and FAQ items changed; upstream changed it")
    tree.write(SETTINGS_SEARCHABLE, text[:start] + SUPPORT_SEARCH_NEW + text[end:])


# --- Links scan --------------------------------------------------------------

# Telegram's link hosts in the code (iOS KEPT_TG_LINKS, Desktop LINKS_KEPT):
# after the patch only these files hold them, at most this many times each.
# Each is Telegram's own service (t.me/spambot and t.me/premiumbot fallbacks of
# server keys, t.me/nft of the wallet, t.me/sendgrams), the format of theme
# files (t.me/bg), a link parser that also knows Pluma's host, the QR Studio
# placeholder, the scripting surface's help and tools (left out with the
# Dictator), developer tools, or a lab, bench, mock or DEBUG preview. Lines that
# are comments and Tests folders are not counted; a file that is a symbolic
# link counts as its own (upstream: 208 in 62 files; after the patch 200 in
# 59). A new one stops the patch with its file.
LINK_SCAN_ROOTS = ("Telegram-Mac", "packages", "TelegramShare")
LINK_SCAN_SUFFIXES = (".swift", ".loom", ".m", ".json")
LINK_HOST = re.compile(r"(?<![A-Za-z0-9_.@-])(t\\?\.me|telegram\\?\.me|telegram\\?\.dog)(?=[/\"\\\s)?]|$)")
LINKS_KEPT = {
    "Telegram-Mac/packages-integration/hooks/DevInspectorInstall.swift": 2,
    "Telegram-Mac/packages-integration/hooks/LocalAgentHooksInstall.swift": 2,
    "Telegram-Mac/utils/AttributedStringLinks.swift": 2,
    "Telegram-Mac/utils/InAppLinks.swift": 1,
    "packages/AssistantStudio/Sources/AssistantStudio/StudioToolGuard.swift": 1,
    "packages/ChatListUI/Sources/ChatListUI/ChatListController.swift": 1,
    "packages/ChatUI/Sources/ChatUI/ChatBubbleLoomBench.swift": 1,
    "packages/ChatUI/Sources/ChatUI/ChatCompactAdCorpus.swift": 1,
    "packages/ChatUI/Sources/ChatUI/ChatCompactUnsupportedDump.swift": 1,
    "packages/ChatUI/Sources/ChatUI/ChatController.swift": 1,
    "packages/ChatUI/Sources/ChatUI/ChatHeaderLoomBench.swift": 1,
    "packages/ChatUI/Sources/ChatUI/ChatLoomDrawnWebpage.swift": 8,
    "packages/ChatUI/Sources/ChatUI/ChatUnsupportedMock.swift": 2,
    "packages/ColorPalette/Sources/ColorPalette/ColorPalette.swift": 4,
    "packages/GalleryUI/Sources/GalleryUI/SVideoController.swift": 1,
    "packages/InstantPageUI/Sources/InstantPageUI/InstantPageLoomLibrary.swift": 1,
    "packages/InstantPageUI/Sources/InstantPageUI/InstantPageTextItem.swift": 1,
    "packages/InviteLinksUI/Sources/InviteLinksUI/InvitePrivacyLimitedLoomLibrary.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/AIAssistantMarkdown.swift": 2,
    "packages/LocalAgent/Sources/LocalAgent/Areas/AppearanceActions.swift": 9,
    "packages/LocalAgent/Sources/LocalAgent/Areas/BotsActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/ChatsActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/CustomEmojiSendActions.swift": 4,
    "packages/LocalAgent/Sources/LocalAgent/Areas/FeaturedAndReceiptActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/FolderLinkAndStickersActions.swift": 2,
    "packages/LocalAgent/Sources/LocalAgent/Areas/GiftsActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/InsightsActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/LookupActions.swift": 6,
    "packages/LocalAgent/Sources/LocalAgent/Areas/MiniAppActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/QRCodeActions.swift": 3,
    "packages/LocalAgent/Sources/LocalAgent/Areas/StickerOrderActions.swift": 2,
    "packages/LocalAgent/Sources/LocalAgent/Areas/StickerSetActions.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/Areas/StoriesAndStickersActions.swift": 8,
    "packages/LocalAgent/Sources/LocalAgent/DictatorInstaller.swift": 2,
    "packages/LocalAgent/Sources/LocalAgent/LocalAgentActionDispatcher+Params.swift": 1,
    "packages/LocalAgent/Sources/LocalAgent/LocalAgentEngineActions.swift": 17,
    "packages/LocalAgent/Sources/LocalAgent/Resources/telegram-tools.json": 47,
    "packages/LoomTelegram/Sources/LoomTelegram/TelegramLibraries.swift": 9,
    "packages/LoomTelegramAPI/Sources/LoomTelegramAPI/TelegramAPICatalog.swift": 1,
    "packages/LoomTelegramAPI/Sources/LoomTelegramAPI/TelegramAPIReference.swift": 1,
    "packages/LoomTelegramAPI/Sources/LoomTelegramAPI/TelegramMockEngine.swift": 3,
    "packages/LoomTelegramAPI/Sources/LoomTelegramAPI/TelegramReadArguments.swift": 2,
    "packages/LoomTelegramAPI/Sources/LoomTelegramAPI/TelegramReadLibrary.swift": 1,
    "packages/LoomTelegramAPI/Sources/LoomTelegramAPI/TelegramReadMockBackend.swift": 2,
    "packages/LoomTelegramAPI/Sources/LoomTelegramLab/Gallery/Pages/telegram.link-resolver.loom": 8,
    "packages/LoomTelegramAPI/Sources/LoomTelegramLab/Gallery/demo.telegram.libraries.json": 1,
    "packages/LoomTelegramAPI/Sources/LoomTelegramLab/TelegramReadGallery.swift": 1,
    "packages/PasskeysUI/Sources/PasskeysUI/FrozenAccountLoomLibrary.swift": 1,
    "packages/PaymentsUI/Sources/PaymentsUI/PaymentWebLoomLibrary.swift": 1,
    "packages/PeerInfoUI/Sources/PeerInfoUI/BotProfileWidgetRowItem.swift": 1,
    "packages/PeerInfoUI/Sources/PeerInfoUI/Loom/peer.info.page.mock.json": 8,
    "packages/PremiumUI/Sources/PremiumUI/PremiumBoardingLoomLibrary.swift": 1,
    "packages/QrStudioUI/Sources/QrStudioUI/QrStudioLoomLibrary.swift": 1,
    "packages/SettingsUI/Sources/SettingsUI/SettingsAgentAppearance.swift": 4,
    "packages/TelegramLinks/Sources/TelegramLinks/BotInviteLink.swift": 3,
    "packages/TelegramLinks/Sources/TelegramLinks/ContactTokenLink.swift": 3,
    "packages/TelegramLinks/Sources/TelegramLinks/LinkParsing.swift": 4,
    "packages/ThemeSettings/Sources/ThemeSettings/ThemeSettings.swift": 1,
    "packages/WalletUI/Sources/WalletUI/WalletCollectibleDetailsLoomLibrary.swift": 1,
}


def scan_links(tree):
    found = {}
    for top in LINK_SCAN_ROOTS:
        for p in sorted((tree.root / top).rglob("*")):
            if p.suffix not in LINK_SCAN_SUFFIXES or not p.is_file() or "Tests" in p.relative_to(tree.root).parts:
                continue
            n = 0
            for line in p.read_text(encoding="utf-8", errors="replace").split("\n"):
                if line.lstrip().startswith("//"):
                    continue
                n += len(LINK_HOST.findall(line))
            if n:
                found[str(p.relative_to(tree.root))] = n
    return found


# --- No way into Telegram's FAQ or support ----------------------------------

# What still names the FAQ or the support chat after the patch, and why none
# of it is reachable: the deep link cases whose routes are gone (InAppLinks
# .ask_question/.faq), the rows' handlers whose rows are gone
# (SettingsRootActions .faq/.ask), the app action they perform and its
# definition, the scripting surface's documentation of the two Loom actions
# (which open nothing), the passport's "More Info" (navigate.faq, which opens
# nothing), and the scripting surface's read of the support account's id (a
# read; nothing opens).
HELP_CALLS_KEPT = {
    "openFaq(": {"packages/SettingsUI/Sources/SettingsUI/OpenFaq.swift": 1,
                 "Telegram-Mac/packages-integration/hooks/AppActionsInstall.swift": 1,
                 IN_APP_LINKS: 1},
    "supportPeerId()": {IN_APP_LINKS: 1,
                        "packages/SettingsUI/Sources/SettingsUI/SettingsRootActions.swift": 1,
                        "Telegram-Mac/packages-integration/hooks/LoomTelegramReadBackend.generated.swift": 1},
    "faqSearchableItems(context": {},
    "cachedFaqInstantPage(context": {"packages/SettingsUI/Sources/SettingsUI/OpenFaq.swift": 1,
                                     "packages/SettingsUI/Sources/SettingsUI/CachedFaqInstantPage.swift": 2},
    "AppActions.perform(.settingsOpenFaq": {"packages/SettingsUI/Sources/SettingsUI/SettingsRootActions.swift": 2},
    "navigate.faq()": {"packages/PassportUI/Sources/PassportUI/Loom/passport.main.loom": 1,
                       "packages/LoomTelegram/Sources/LoomTelegram/TelegramLibraries.swift": 1},
    "navigate.support()": {"packages/LoomTelegram/Sources/LoomTelegram/TelegramLibraries.swift": 1},
}


def scan_help_calls(tree):
    found = {s: {} for s in HELP_CALLS_KEPT}
    for top in LINK_SCAN_ROOTS:
        for p in (tree.root / top).rglob("*"):
            if p.suffix not in (".swift", ".loom", ".m") or not p.is_file() or "Tests" in p.relative_to(tree.root).parts:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            for s in HELP_CALLS_KEPT:
                if s in text:
                    found[s][str(p.relative_to(tree.root))] = text.count(s)
    return found


def verify_help(tree):
    found = scan_help_calls(tree)
    for s, kept in HELP_CALLS_KEPT.items():
        added = {rel: n for rel, n in found[s].items() if n > kept.get(rel, 0)}
        if added:
            raise PatchError(f"{s} is in {added}, beyond {kept}: a way into Telegram's FAQ or support")
    root = tree.read(SETTINGS_ROOT)
    if 'id: "faq"' in root or 'id: "ask"' in root:
        raise PatchError(f"{SETTINGS_ROOT}: the FAQ or support row is still there")
    searchable = tree.read(SETTINGS_SEARCHABLE)
    if "supportPeerId()" in searchable or "cachedFaqInstantPage(" in searchable or SUPPORT_SEARCH_NEW not in searchable:
        raise PatchError(f"{SETTINGS_SEARCHABLE}: the support or FAQ search item is still there")
    if "contactSupport" in tree.read(SETTINGS_LOGOUT):
        raise PatchError(f"{SETTINGS_LOGOUT}: Contact Support is still there")
    section = tree.read(SETTINGS_SECTION)
    if 'case "ask-question":' in section or 'case "faq":' in section:
        raise PatchError(f"{SETTINGS_SECTION}: the support or FAQ route is still there")


# --- Images ------------------------------------------------------------------

# Pluma's images, rendered by brand/render.sh under the upstream paths of the
# files they replace, and the SHA-256 of each of those files in the pinned
# commit: Pluma Desktop's Mac icon (this app replaces it on the Mac), the mark
# in the menu bar, the login QR code, unsupported messages and the feature
# list, and the mark as still animations (Pluma iOS's PlaneLogoPlain.tgs and
# PlaneLogo.tgs).
BRAND = pathlib.Path(__file__).resolve().parent.parent / "brand" / "macos"
APP_ICON = "Telegram-Mac/AppIcon.icon"
APP_ICONSET = "Telegram-Mac/Assets.xcassets/AppIcon.appiconset"
ASSETS = "Telegram-Mac/Assets.xcassets"
SHARE_ASSETS = "TelegramShare/Assets.xcassets"
BRAND_REPLACED = {
    # The icon of macOS 26 (Icon Composer) and of older systems.
    f"{APP_ICON}/icon.json": "cf7c84b1ceef48a16c9ea2c193428417f99b80258752d7fcc14914f6b0ca4c89",
    f"{APP_ICONSET}/Logo_16.png": "580785ac0d5599d5e0de9fa3a18da37fa25b0a4faab16c87a49dfbcf27d9f4c1",
    f"{APP_ICONSET}/Logo_32.png": "fb96d76e751c04a0fe4e81f0736b91e4014a2bb1ea8e207eb536523c5b5e8e0f",
    f"{APP_ICONSET}/Logo_32-1.png": "fb96d76e751c04a0fe4e81f0736b91e4014a2bb1ea8e207eb536523c5b5e8e0f",
    f"{APP_ICONSET}/Logo_64.png": "a1f20499e0f5833879091a67690b8641aa6785f23dcb8401e27f9f55f45307b1",
    f"{APP_ICONSET}/Logo_128.png": "aade3a3cec3c143649a23b627a07fb8e92a8d7cec78f7bbfce887de8552d765b",
    f"{APP_ICONSET}/Logo_256.png": "e8deb6e7ff5803ea4cc294b8b886bcec528813d70ed64fc379ff8d444d10281f",
    f"{APP_ICONSET}/Logo_256-1.png": "e8deb6e7ff5803ea4cc294b8b886bcec528813d70ed64fc379ff8d444d10281f",
    f"{APP_ICONSET}/Logo_512.png": "57900021cc21a842ed8b1af50955f3ab7cf12883a2e6bd1d4ca80d75b5422528",
    f"{APP_ICONSET}/Logo_512-1.png": "57900021cc21a842ed8b1af50955f3ab7cf12883a2e6bd1d4ca80d75b5422528",
    f"{APP_ICONSET}/Logo_1024.png": "0dfcb4126d470dc113e679b2d388430f66fceb4dae9822715b8dcdaf57099dcb",
    # The menu bar icon (SharedAccountContext.swift:191-199, a template), in
    # both catalogs: the share extension's must equal the app's
    # (tools/share-assets/share_assets.py check, a build phase).
    f"{ASSETS}/StatusIcon.imageset/StatusIcon.png": "8afbbe6a35660fccf9bbe284e07df14ade4817b248e302aba38b589b3c3260ba",
    f"{ASSETS}/StatusIcon.imageset/StatusIcon@2x.png": "8f3b98dec795a6a74cd9cdaaf3beb019bd6d2e729ca3cf45c2a3b6dfa1f96a5d",
    f"{SHARE_ASSETS}/StatusIcon.imageset/StatusIcon.png":
        "8afbbe6a35660fccf9bbe284e07df14ade4817b248e302aba38b589b3c3260ba",
    f"{SHARE_ASSETS}/StatusIcon.imageset/StatusIcon@2x.png":
        "8f3b98dec795a6a74cd9cdaaf3beb019bd6d2e729ca3cf45c2a3b6dfa1f96a5d",
    # The centre of the login QR code (Appearance.swift:1327, tinted).
    f"{ASSETS}/Icon_loginQRCap.imageset/qrlogo.png": "78afb8da5b425ca8fa1ca6b9d5f74bf1e5bc1d9c20f1c3588c4f97bbcfbb9b98",
    f"{ASSETS}/Icon_loginQRCap.imageset/qrlogo@2x.png":
        "4031585479c135aba662007fbf663702d800da98b52e8b646735e17f14084e75",
    # The badge of an unsupported message (ChatUnsupportedPapercut.swift:253).
    f"{ASSETS}/Icon_Unsupported_Foreground.imageset/Unsupported Foreground.png":
        "7fc9e1ec14ae35ed59f3d26a3a98aa8bcf6c40f1974886b43b62bd8b92d03b84",
    f"{ASSETS}/Icon_Unsupported_Foreground.imageset/Unsupported Foreground@2x.png":
        "a4434bd2effe8acffb6cdad2639395462cca4549c5073a7aa62a736dd15737f1",
    # The app's row of a feature list (AboutFeatureModals.swift:108).
    f"{ASSETS}/Icon_Option_Telegram.imageset/telegram_30.png":
        "63293f9354129a1e26da8f408b2e288ad8fff1acf3cf53b89014199934fb5d84",
    f"{ASSETS}/Icon_Option_Telegram.imageset/telegram_30@2x.png":
        "b2dff8588bbdb9ea0ac3776d70134ba5c133feb1a86754f03c795ae2cbbfe034",
    # Round videos' decoration and QR Studio stickers
    # (VideoRecorderPipeline.swift:26-31, QrStudioExportStickers.swift:37-40);
    # the same file as iOS's upstream PlaneLogoPlain.tgs.
    f"{ASSETS}/PlaneLogoPlain.dataset/PlaneLogoPlain.tgs":
        "486cbe566d05f023f3c72ec00b55f921deb1f7aed2efb630fe717425e2d98d0a",
    # The login screen (auth.phone.loom:36), its QR screen (auth.qr.loom:69,
    # AuthLoomMedia.swift:18, not following the theme) and the invite link QR
    # screen (invite.qr.loom:13).
    "Resources/tgs/login_airplane.tgs": "ec166687d6d46254008a35d1ae6c82aaecca47c80a2078f2fe682346015397de",
}
# The layer of Pluma's macOS 26 icon, and the layers of Telegram's that go.
BRAND_ADDED = (f"{APP_ICON}/Assets/mark.png",)
BRAND_REMOVED = {
    f"{APP_ICON}/Assets/Oval.svg": "30b7245c9edef107ea7520cdd958246fcc771fa0872bb2f6cd13ab2dc11cfffd",
    f"{APP_ICON}/Assets/Plane.svg": "f4da98d58f274a9d95d491badd14afafa378f335a0bd2b496db83836e21f15e8",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def expect_file(tree, rel, digest):
    found = sha256(tree.path(rel))
    if found != digest:
        state = "missing" if found is None else f"SHA-256 {found}"
        raise PatchError(f"{rel}: {state}, expected {digest}; upstream changed it")


def brand_files():
    return sorted(str(p.relative_to(BRAND)) for p in BRAND.rglob("*") if p.is_file() and not p.name.startswith("."))


def patch_brand(tree):
    want = sorted(set(BRAND_REPLACED) | set(BRAND_ADDED))
    if brand_files() != want:
        raise PatchError(f"brand/macos holds {brand_files()}, the patch expects {want}; "
                         "re-run brand/render.sh or update BRAND_* in ci/area_brand.py")
    for rel, digest in BRAND_REPLACED.items():
        expect_file(tree, rel, digest)
        tree.path(rel).resolve().write_bytes((BRAND / rel).read_bytes())
    for rel, digest in BRAND_REMOVED.items():
        expect_file(tree, rel, digest)
        tree.remove(rel)
    for rel in BRAND_ADDED:
        if tree.exists(rel):
            raise PatchError(f"{rel}: already exists; upstream changed it")
        tree.path(rel).write_bytes((BRAND / rel).read_bytes())


def verify_brand(tree):
    for rel in sorted(set(BRAND_REPLACED) | set(BRAND_ADDED)):
        if sha256(tree.path(rel)) != sha256(BRAND / rel):
            raise PatchError(f"{rel}: not Pluma's image of brand/macos")
    for rel in BRAND_REMOVED:
        if tree.exists(rel):
            raise PatchError(f"{rel}: Telegram's image is still there")
    for name in ("StatusIcon.png", "StatusIcon@2x.png"):
        if sha256(tree.path(f"{ASSETS}/StatusIcon.imageset/{name}")) != \
                sha256(tree.path(f"{SHARE_ASSETS}/StatusIcon.imageset/{name}")):
            raise PatchError(f"{SHARE_ASSETS}/StatusIcon.imageset/{name}: differs from the app's catalog")


# --- The area ----------------------------------------------------------------

# The title of the main window, which the Window menu, Mission Control and
# VoiceOver name (MainMenu.xib:298, "QvC-M9-y7g"): every localization of the
# menu sets it, the .xib files of seven and the .strings of seven. The menu
# items stay as they are: MMMenuItem sets their titles at run time.
MAIN_MENU_XIB_LANGS = ("Base", "de", "en", "es", "it", "nl", "pt-BR")
MAIN_MENU_STRINGS_LANGS = ("de", "es", "it", "nl", "pt-BR", "ru", "uk")
MAIN_WINDOW_ID = "QvC-M9-y7g"


def main_window_edits(c):
    for lang in MAIN_MENU_XIB_LANGS:
        yield (f"Telegram-Mac/{lang}.lproj/MainMenu.xib", '<window title="Telegram" ', f'<window title="{c.app_name}" ')
    for lang in MAIN_MENU_STRINGS_LANGS:
        yield (f"Telegram-Mac/{lang}.lproj/MainMenu.strings", f'"{MAIN_WINDOW_ID}.title" = "Telegram";',
               f'"{MAIN_WINDOW_ID}.title" = "{c.app_name}";')


def patch_main_window(tree, c):
    for rel, old, new in main_window_edits(c):
        if rel.endswith(".strings"):
            text, utf16 = read_strings(tree, rel)
            if text.count(old) != 1:
                raise PatchError(f"{rel}: {text.count(old)} occurrences of {old!r}, expected 1; upstream changed it")
            write_strings(tree, rel, text.replace(old, new), utf16)
        else:
            tree.replace(rel, old, new, 1)


def verify_main_window(tree, c):
    for rel, old, new in main_window_edits(c):
        text = read_strings(tree, rel)[0] if rel.endswith(".strings") else tree.read(rel)
        if text.count(new) != 1 or old in text:
            raise PatchError(f"{rel}: the main window is not titled {c.app_name}")
    for p in sorted(tree.path("Telegram-Mac").glob("*.lproj/MainMenu.*")):
        rel = p.relative_to(tree.root).as_posix()
        text = read_strings(tree, rel)[0] if rel.endswith(".strings") else tree.read(rel)
        if '<window title="Telegram"' in text or f'"{MAIN_WINDOW_ID}.title" = "Telegram"' in text:
            raise PatchError(f"{rel}: a localization of the main window still titled Telegram")


def patch(tree, c):
    for rel, old, new, count in edits(c):
        tree.replace(rel, old, new, count)
    patch_support_search(tree)
    patch_strings(tree, c)
    patch_main_window(tree, c)
    patch_brand(tree)


def verify(tree, c):
    for rel, old, new, count in edits(c):
        text = tree.read(rel)
        if text.count(new) < count or (old not in new and old in text):
            raise PatchError(f"{rel}: Pluma's {new.strip()[:80]!r} is not in place")
    verify_strings(tree, c)
    verify_main_window(tree, c)
    verify_help(tree)
    verify_brand(tree)
    # Fewer is fine (another area may drop a file); a new one is not.
    found = scan_links(tree)
    added = {rel: (n, LINKS_KEPT.get(rel, 0)) for rel, n in found.items() if n > LINKS_KEPT.get(rel, 0)}
    if added:
        raise PatchError(f"new links of Telegram's link hosts in the code (file: found, kept): {added}")
    for literal in ('"Could not', '"Message history pagination'):
        if literal in tree.read(EXPORT_MANAGER):
            raise PatchError(f"{EXPORT_MANAGER}: the English literal {literal}...\" is still shown")
    if tree.read(LOCALIZATION).count("public func plumaErrorText(") != 1:
        raise PatchError(f"{LOCALIZATION}: plumaErrorText is not defined once")
    if tree.count(ACCOUNT_SETUP, 'SecAccessCreate("Telegram" as CFString,') != 0 or \
            tree.count(ACCOUNT_SETUP, f'SecAccessCreate("{c.app_name}" as CFString,') != 1:
        raise PatchError(f"{ACCOUNT_SETUP}: the keychain access object does not carry {c.app_name}'s name")

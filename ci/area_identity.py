"""Pluma's edits of the app: identity (task 122 of the server repository,
docs/tasks/122-macos-port/macos-identity.md and its check).

The app is another app than Telegram for macOS to the system (bundle
identifiers, App Group, keychain items, the scheme of its links), it talks to
the server as Pluma's Mac app (api_id), updates itself from Pluma's releases
service with Pluma's own key, and leaves no way to Telegram's update channels,
Telegram's crash bot or Telegram's sites. The network itself is the core's,
patched before by pluma-ios's core mode; verify() checks what the app relies on
there.

Settings, each with the reason it is read here:
  - PLUMA_SPARKLE_PUBLIC_KEY (config/app.env, plumatree.Config): the public
    half of Pluma's Sparkle EdDSA key for this app, base64 of 32 bytes. Empty
    in development builds, which then check for no updates; a server build
    needs it.
  - BUILD_NUMBER (the run number, as pluma-ios's ci/build.sh takes it): the
    part of CFBundleVersion after upstream's build. A development build takes
    1, as pluma-ios's does; a server build needs it.
  - PLUMA_TEAM_ID (the repository variable of the signing team, as pluma-ios's
    configure.sh takes it): the prefix of the App Group. A development build,
    unsigned, takes pluma-ios's development value 0000000000
    (pluma-ios config/dev/server.env); a server build needs it.
"""
import base64
import binascii
import ipaddress
import os
import pathlib
import plistlib
import re

from plumatree import PatchError

# --- Settings ------------------------------------------------------------------

TELEGRAM_TEAM_ID = "6N38VWS5BX"
TELEGRAM_BUNDLE_ID = "ru.keepcoder.Telegram"
TELEGRAM_API_HASH = "3975f648bb682ee889f35483bc618d1c"
TELEGRAM_ED_KEY = "1kFPVqhl5OcffO9FgaRP375S+5Lqr6T0mIcXla57QGA="
DEV_TEAM_ID = "0000000000"


def sparkle_public_key(c):
    """Pluma's Sparkle EdDSA public key, or "" in a development build.

    Sparkle decodes "" as an invalid key (SUSignatures.m 34-45, 161-172), so
    the updater of MainMenu.xib does not start: SPUUpdater refuses it
    (SPUUpdater.m 330-336) and SUUpdater only logs that (SUUpdater.m 83-84).
    The app's own updater is stopped before it is made (UPDATER below)."""
    key = c.sparkle_public_key
    if not key:
        if c.target == "server":
            raise PatchError("PLUMA_SPARKLE_PUBLIC_KEY is empty: a server build updates itself and needs Pluma's update key")
        return ""
    try:
        raw = base64.b64decode(key, validate=True)
    except binascii.Error:
        raw = b""
    if len(raw) != 32:
        raise PatchError("PLUMA_SPARKLE_PUBLIC_KEY is not base64 of a 32-byte EdDSA public key")
    if key == TELEGRAM_ED_KEY:
        raise PatchError("PLUMA_SPARKLE_PUBLIC_KEY is Telegram's update key")
    return key


def team_id(c):
    """The Apple Team ID that prefixes the App Group."""
    value = getattr(c, "team_id", None) or os.environ.get("PLUMA_TEAM_ID", "")
    if not value:
        if c.target == "server":
            raise PatchError("PLUMA_TEAM_ID is not set: the App Group of a server build is its signing team's")
        value = DEV_TEAM_ID
    if not re.fullmatch(r"[A-Z0-9]{10}", value):
        raise PatchError(f"PLUMA_TEAM_ID {value!r} is not an Apple Team ID (10 letters and digits)")
    if value == TELEGRAM_TEAM_ID:
        raise PatchError("PLUMA_TEAM_ID is Telegram's team")
    return value


def build_number(c):
    """Pluma's build of the upstream build, the second part of CFBundleVersion."""
    value = os.environ.get("BUILD_NUMBER", "")
    if not value:
        if c.target == "server":
            raise PatchError("BUILD_NUMBER is not set: a server build is ordered by it for the updater")
        value = "1"
    if not re.fullmatch(r"[1-9][0-9]{0,8}", value):
        raise PatchError(f"BUILD_NUMBER {value!r} is not a positive number")
    return value


def check_config(c):
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", c.bundle_id) or c.bundle_id.startswith(("ru.keepcoder.", "org.telegram.")):
        raise PatchError(f"config/app.env: PLUMA_BUNDLE_ID {c.bundle_id!r} is not Pluma's reverse-DNS identifier")
    if c.scheme in ("tg", "telegram", "ton", "tc") or not re.fullmatch(r"[a-z][a-z0-9+.-]*", c.scheme):
        raise PatchError(f"config/app.env: PLUMA_URL_SCHEME {c.scheme!r} is Telegram's or not a scheme")
    if c.api_id <= 0 or c.api_id == 9:
        raise PatchError("config/app.env: PLUMA_API_ID is Telegram for macOS's or not positive")
    if c.api_hash == TELEGRAM_API_HASH:
        raise PatchError("config/app.env: PLUMA_API_HASH is Telegram for macOS's")
    if not re.fullmatch(r"[A-Za-z0-9 ]+", c.app_name):
        raise PatchError("config/app.env: PLUMA_APP_NAME is empty or not plain letters, digits and spaces")
    # The settings a server build needs, checked before anything is written
    # (ci/patch.py runs this first).
    team_id(c)
    sparkle_public_key(c)
    build_number(c)


# --- Files -----------------------------------------------------------------------

PBXPROJ = "Telegram.xcodeproj/project.pbxproj"
API_CONFIG = "packages/ApiCredentials/Sources/ApiCredentials/Config.swift"
APP_PLIST = "Telegram-Mac/Info.plist"
SHARE_PLIST = "TelegramShare/Info.plist"
APP_ENTITLEMENTS = "Telegram-Mac/Telegram-Mac.entitlements"
SHARE_ENTITLEMENTS = "TelegramShare/TelegramShare.entitlements"
ACCOUNT_SETUP = "Telegram-Mac/account/AccountManagerSetup.swift"
LOOM_UI_INSTALL = "Telegram-Mac/packages-integration/hooks/LoomUIInstall.swift"
APP_DELEGATE = "Telegram-Mac/app/AppDelegate.swift"
AUTH_TOKEN = "packages/AuthUI/Sources/AuthUI/AuthTokenLoomLibrary.swift"
PROXY_LINKS = "packages/ProxyUtils/Sources/ProxyUtils/ProxyExtensions.swift"
RELEASE_XCCONFIG = "Telegram-Mac/Release.xcconfig"
DEBUG_XCCONFIG = "Telegram-Mac/Debug.xcconfig"
UPDATER = "Telegram-Mac/updater/AppUpdateViewController.swift"
LOOM_UPDATES = "Telegram-Mac/packages-integration/hooks/LoomUpdatesInstall.swift"
CRASH_HOOKS = "Telegram-Mac/packages-integration/hooks/ChatListUIHooksInstall.swift"
CRASH_RECOVERY = "packages/CrashRecoveryUI/Sources/CrashRecoveryUI/CrashRecovery.swift"
NETWORK_ENGINE = "submodules/telegram-ios/submodules/TelegramCore/Sources/SyncCore/SyncCore_NetworkEngineSettings.swift"
BUILD_SH = pathlib.Path(__file__).resolve().parent / "build.sh"


# --- Bundle identifiers, App Group, name -----------------------------------------
# The app must be another app than Telegram for macOS to the system: its data,
# defaults, TCC permissions, LaunchServices and Sparkle's caches are keyed by
# the bundle identifier (AppUpdateViewController.swift 1940-1941). The share
# extension is registered system-wide by PlugInKit under its own identifier,
# prefixed by its host's. The XPC services and the update helper keep
# upstream's identifiers: launchd finds them inside the app's own
# Contents/XPCServices, and code names some literally
# (PluginDeveloperVerifier.swift 7, LoomCompilerXPCProtocol.swift 17,
# WidgetEngineInstall.swift 5, XpcTransport.mm 70); buildbox/xpc-services.py
# derives their entitlements from those names.
#
# ApiEnvironment.group, teamId + "." + bundleId (Config.swift 55-57), is the
# App Group whose container holds all data (Config.swift 20-28; the share
# extension's ShareViewController.swift 38), the keychain group of the passcode
# and of the database key (AppDelegate.swift 413, AccountManagerSetup.swift
# 259-264) and part of appData sent to the server (Config.swift 59-63). The
# entitlements the app and the extension are signed with name the same group.
#
# CFBundleName is the name of the menu bar, the Dock and Finder; PRODUCT_NAME
# stays Telegram, so the executable and the built bundle keep the names
# buildbox/verify-build.sh and the updater's archives rely on
# (AppUpdateViewController.swift 1175-1185 takes the single .app of an archive
# by its bundle identifier); the bundle is renamed when packaged, as Pluma
# Desktop's (inside, the executable is still Telegram).
def bundle_edits(c, team):
    return (
        (PBXPROJ, f"PRODUCT_BUNDLE_IDENTIFIER = {TELEGRAM_BUNDLE_ID};\n",
         f"PRODUCT_BUNDLE_IDENTIFIER = {c.bundle_id};\n", 2),
        (PBXPROJ, f"PRODUCT_BUNDLE_IDENTIFIER = {TELEGRAM_BUNDLE_ID}.TelegramShare;\n",
         f"PRODUCT_BUNDLE_IDENTIFIER = {c.bundle_id}.TelegramShare;\n", 2),
        (API_CONFIG, f'        return "{TELEGRAM_BUNDLE_ID}"\n',
         "        // pluma: the App Group and appData are Pluma's (the app's bundle identifier).\n"
         f'        return "{c.bundle_id}"\n', 1),
        (API_CONFIG, f'        return "{TELEGRAM_TEAM_ID}"\n',
         "        // pluma: the team that signs Pluma, the prefix of its App Group.\n"
         f'        return "{team}"\n', 1),
        (APP_PLIST, "\t<key>CFBundleName</key>\n\t<string>$(PRODUCT_NAME)</string>\n",
         f"\t<key>CFBundleName</key>\n\t<string>{c.app_name}</string>\n"
         f"\t<key>CFBundleDisplayName</key>\n\t<string>{c.app_name}</string>\n", 1),
        # Why the app looks for devices on the local network: in the network of
        # the server it sends and takes files over it (task 173, the core's
        # PlumaEdge.swift). macOS asks once. English, as its other purposes.
        (APP_PLIST, "\t<key>NSLocationAlwaysUsageDescription</key>\n",
         "\t<key>NSLocalNetworkUsageDescription</key>\n"
         "\t<string>We need this to send and receive files faster when the server is on the same network.</string>\n"
         "\t<key>NSLocationAlwaysUsageDescription</key>\n", 1),
        (SHARE_PLIST, "\t<key>CFBundleDisplayName</key>\n\t<string>Telegram</string>\n",
         f"\t<key>CFBundleDisplayName</key>\n\t<string>{c.app_name}</string>\n", 1),
        (APP_ENTITLEMENTS,
         f"\t\t<string>{TELEGRAM_TEAM_ID}.{TELEGRAM_BUNDLE_ID}</string>\n"
         f"\t\t<string>{TELEGRAM_TEAM_ID}.{TELEGRAM_BUNDLE_ID}.TelegramShare</string>\n",
         f"\t\t<string>{team}.{c.bundle_id}</string>\n\t\t<string>{team}.{c.bundle_id}.TelegramShare</string>\n", 1),
        (SHARE_ENTITLEMENTS,
         f"\t\t<string>{TELEGRAM_TEAM_ID}.{TELEGRAM_BUNDLE_ID}.TelegramShare</string>\n"
         f"\t\t<string>{TELEGRAM_TEAM_ID}.{TELEGRAM_BUNDLE_ID}</string>\n",
         f"\t\t<string>{team}.{c.bundle_id}.TelegramShare</string>\n\t\t<string>{team}.{c.bundle_id}</string>\n", 1),
    )


# The signed entitlements, whole: a new upstream entitlement stops the build.
# The app is signed without the sandbox and without restricted entitlements
# (associated domains, maps, keychain groups need a provisioning profile; Pluma
# ships none, as Pluma Desktop), with the file upstream's Debug configuration
# uses (pbxproj 5696); Telegram-Sandbox.entitlements is not used.
def app_entitlements(c, team):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0">\n<dict>\n'
            '\t<key>com.apple.security.app-sandbox</key>\n\t<false/>\n'
            '\t<key>com.apple.security.application-groups</key>\n\t<array>\n'
            f'\t\t<string>{team}.{c.bundle_id}</string>\n\t\t<string>{team}.{c.bundle_id}.TelegramShare</string>\n'
            '\t</array>\n'
            '\t<key>com.apple.security.device.audio-input</key>\n\t<true/>\n'
            '\t<key>com.apple.security.device.camera</key>\n\t<true/>\n'
            '\t<key>com.apple.security.personal-information.location</key>\n\t<true/>\n'
            '</dict>\n</plist>\n')


def share_entitlements(c, team):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0">\n<dict>\n'
            '\t<key>com.apple.security.app-sandbox</key>\n\t<true/>\n'
            '\t<key>com.apple.security.application-groups</key>\n\t<array>\n'
            f'\t\t<string>{team}.{c.bundle_id}.TelegramShare</string>\n\t\t<string>{team}.{c.bundle_id}</string>\n'
            '\t</array>\n'
            '\t<key>com.apple.security.files.user-selected.read-only</key>\n\t<true/>\n'
            '\t<key>com.apple.security.network.client</key>\n\t<true/>\n'
            '</dict>\n</plist>\n')


# --- Keychain --------------------------------------------------------------------
# Without a provisioning profile there are no keychain access groups, so the
# database key and the Loom override key live in the login (file) keychain
# (AccountManagerSetup.swift 200-230, LoomUIInstall.swift 95). Their service
# names are Pluma's, so a Telegram build on the same Mac never owns these items
# and Pluma never meets another app's access list; the item's access
# descriptor (AccountManagerSetup.swift 84) names the app. A fresh install has
# no older item to migrate.
def keychain_edits(c):
    return (
        (ACCOUNT_SETUP, 'let databaseDeviceKeyService = "org.telegram.database.device-key.v1"\n',
         "// pluma: Pluma's own service, so Telegram for macOS on the same Mac never owns this item.\n"
         f'let databaseDeviceKeyService = "{c.bundle_id}.database.device-key.v1"\n', 1),
        (ACCOUNT_SETUP,
         '    guard SecAccessCreate("Telegram" as CFString, applications as CFArray, &access) == errSecSuccess, let access else {\n',
         "    // pluma: Keychain Access and its prompts name the app that owns the item.\n"
         f'    guard SecAccessCreate("{c.app_name}" as CFString, applications as CFArray, &access) == errSecSuccess, let access else {{\n', 1),
        (LOOM_UI_INSTALL,
         '    let key = readDatabaseDeviceKey(service: PasscodeKeychainScope.service("org.telegram.loom.override-key.v1"), '
         'account: "overrides", accessGroup: group, create: true, keychain: .system())\n',
         "    // pluma: Pluma's own service, as the database key's (AccountManagerSetup.swift).\n"
         f'    let key = readDatabaseDeviceKey(service: PasscodeKeychainScope.service("{c.bundle_id}.loom.override-key.v1"), '
         'account: "overrides", accessGroup: group, create: true, keychain: .system())\n', 1),
    )


# --- The scheme of links -----------------------------------------------------------
# Pluma's links are plm:// in every Pluma client. The app registers only that
# scheme (Info.plist 25-52 registers tg, telegram, ton and tc upstream), so
# tg://, ton:// and tc:// keep opening Telegram and wallets, and makes itself
# its default handler at launch as upstream does with tg
# (AppDelegate.swift 467-470), which would otherwise take tg:// away from an
# installed Telegram each time. External links arrive only through the Apple
# event handler (AppDelegate.swift 1903-1906); everything after it parses tg:
# (LinkParsing.swift 45, 747), so a plm: link is read there as the tg: link it
# stands for, as Pluma iOS reads plm:// (I-040). The links the app makes for
# other Pluma clients to scan or open, the QR code of a sign-in and of a proxy,
# take the scheme Pluma iOS's scanner reads (I-039).
def scheme_edits(c):
    s = c.scheme
    return (
        (APP_PLIST,
         "\t\t\t<array>\n\t\t\t\t<string>tg</string>\n\t\t\t\t<string>telegram</string>\n\t\t\t</array>\n\t\t</dict>\n"
         "\t\t<dict>\n\t\t\t<key>CFBundleURLName</key>\n\t\t\t<string>$(PRODUCT_BUNDLE_IDENTIFIER).ton</string>\n"
         "\t\t\t<key>CFBundleURLSchemes</key>\n\t\t\t<array>\n\t\t\t\t<string>ton</string>\n\t\t\t</array>\n\t\t</dict>\n"
         "\t\t<dict>\n\t\t\t<key>CFBundleURLName</key>\n\t\t\t<string>$(PRODUCT_BUNDLE_IDENTIFIER).tonconnect</string>\n"
         "\t\t\t<key>CFBundleURLSchemes</key>\n\t\t\t<array>\n\t\t\t\t<string>tc</string>\n\t\t\t</array>\n\t\t</dict>\n",
         f"\t\t\t<array>\n\t\t\t\t<string>{s}</string>\n\t\t\t</array>\n\t\t</dict>\n", 1),
        (APP_DELEGATE, '            LSSetDefaultHandlerForURLScheme("tg" as CFString, bundleId as CFString)\n',
         "            // pluma: Pluma's own scheme; tg:// stays Telegram's.\n"
         f'            LSSetDefaultHandlerForURLScheme("{s}" as CFString, bundleId as CFString)\n', 1),
        (APP_DELEGATE,
         "        let url = event.paramDescriptor(forKeyword: keyDirectObject)?.stringValue\n        processURL(url)\n",
         "        var url = event.paramDescriptor(forKeyword: keyDirectObject)?.stringValue\n"
         "        // pluma: a link of Pluma's scheme is the tg: link it stands for; the app parses tg: alone.\n"
         f'        if let value = url, value.lowercased().hasPrefix("{s}:") {{\n'
         f'            url = "tg:" + value.dropFirst("{s}:".count)\n'
         "        }\n"
         "        processURL(url)\n", 1),
        (AUTH_TOKEN, '            inputs.url = "tg://login?token=\\(tokenString)"\n',
         "            // pluma: the QR code of a sign-in, scanned by Pluma's apps, which read their own scheme.\n"
         f'            inputs.url = "{s}://login?token=\\(tokenString)"\n', 1),
        (PROXY_LINKS, '            link = "tg://\\(prefix)?server=\\(self.host)&port=\\(self.port)"\n',
         "            // pluma: a proxy link Pluma's apps open (and scan as a QR code) by their own scheme.\n"
         f'            link = "{s}://\\(prefix)?server=\\(self.host)&port=\\(self.port)"\n', 1),
    )


# --- api_id --------------------------------------------------------------------------
# The server tells platforms apart by api_id (ADR 0035 of the server); the values
# reach the app's and the share extension's network and the sign-in
# (AppDelegate.swift 1224, ShareViewController.swift 285,
# AuthLoomLibrary.swift 956, 1268, 1331). The language pack stays "macos"
# (Config.swift 64-66), Pluma's server holds it.
def api_edits(c):
    return (
        (API_CONFIG, "        return 9\n",
         "        // pluma: Pluma's Mac app to the server (api_id, ADR 0035).\n"
         f"        return {c.api_id}\n", 1),
        (API_CONFIG, f'        return "{TELEGRAM_API_HASH}"\n', f'        return "{c.api_hash}"\n', 1),
    )


# --- The core: Lean sync ------------------------------------------------------------
# Upstream stores the override "Lean sync core on" once per install
# (AppDelegate.swift 645, 1856-1863), and the override wins over the server key
# ios_lean_sync_core in every build (LeanSyncCoreSwitch.swift 6-13, 55-72).
# Pluma iOS has no edit there, so it follows the server, which leaves it off;
# this app does the same. Developer settings can still turn it on.
LEAN_SYNC_EDITS = (
    (APP_DELEGATE, "                self.applyLeanSyncCoreDefault(accountManager: accountManager)\n",
     "                // pluma: the Lean sync core follows the server (ios_lean_sync_core), as on Pluma iOS.\n", 1),
)


# --- The version ------------------------------------------------------------------------
# CFBundleShortVersionString stays upstream's (MARKETING_VERSION), as Pluma
# Desktop keeps Telegram Desktop's version. CFBundleVersion becomes
# "<upstream build>.<Pluma's build>": Sparkle orders updates by it
# (SUStandardVersionComparator, AppUpdateViewController.swift 1119-1123), so
# Pluma's builds of one upstream and the next upstream both come in order; the
# app reads only the number before the first dot (parseBuildNumber,
# AccountManagerSetup.swift 563-569, for the older-copies guard,
# AppDelegate.swift 505-509), which stays upstream's. The share extension must
# carry the app's version (buildbox/verify-build.sh 25-29). Upstream's build is
# in the anchor: a new upstream build stops the patch.
UPSTREAM_BUILD = "283641"


def version_edits(c, build):
    old = f"\t<key>CFBundleVersion</key>\n\t<string>{UPSTREAM_BUILD}</string>\n"
    new = f"\t<key>CFBundleVersion</key>\n\t<string>{UPSTREAM_BUILD}.{build}</string>\n"
    return ((APP_PLIST, old, new, 1), (SHARE_PLIST, old, new, 1))


# --- Updates ---------------------------------------------------------------------------
# Sparkle stays, pointed at Pluma's releases service with Pluma's own EdDSA key
# (as Pluma Desktop keeps its updater with Pluma's keys; ADR 0035 §5). The feed
# is <site>/dl/macos/versions.xml: this app takes the releases platform macos.
# The feed must end with a signature of that key (SignedUpdateFeed.content,
# AppUpdateViewController.swift 263-277) and so must each archive (852-857).
#   - Info.plist: Pluma's key; no Telegram DSA key file; and
#     TelegramDisableUpdateChannel, so updates never come through a channel of
#     the account (macos_stable_updates_xml, :1341-1346, 1389-1434) and the
#     server's autoupdate_url_prefix is ignored (:1815-1826), as Telegram's own
#     tooling does for separate channels (buildbox/configure-update-feed.py 13-15).
#   - The xcconfigs: Pluma's feed; the development build's on this Mac, as
#     Pluma Desktop's dev prefix (no Telegram host in any build). `//` starts a
#     comment in an xcconfig, hence upstream's $(SIMPLE_SLASH).
#   - productionPublicKey, the fallback without the Info.plist key (:254-261).
#   - A build without Pluma's key (development) checks for no updates: every
#     check goes through updater_resetWithUpdaterSource, which makes the driver
#     (:2077); without it resetUpdater asks nothing (driver?, :2007).
#   - Telegram's DSA keys are not copied into the app: nothing reads them once
#     SUPublicDSAKeyFile is gone.
def update_edits(c, key):
    return (
        (APP_PLIST,
         "\t<key>SUFeedURL</key>\n\t<string>${SFEED_URL}</string>\n\t<key>SUPublicDSAKeyFile</key>\n"
         f"\t<string>${{DSA_PEM_FILE}}</string>\n\t<key>SUPublicEDKey</key>\n\t<string>{TELEGRAM_ED_KEY}</string>\n",
         "\t<key>SUFeedURL</key>\n\t<string>${SFEED_URL}</string>\n\t<key>SUPublicEDKey</key>\n"
         f"\t<string>{key}</string>\n\t<key>TelegramDisableUpdateChannel</key>\n\t<true/>\n", 1),
        (RELEASE_XCCONFIG,
         "DSA_PEM_FILE = dsa_pub_prod.pem\nSFEED_URL = https:$(SIMPLE_SLASH)/mac-updates.telegram.org/updates/versions.xml\n",
         f"SFEED_URL = https:$(SIMPLE_SLASH)/{c.site_host}/dl/macos/versions.xml\n", 1),
        (DEBUG_XCCONFIG,
         "DSA_PEM_FILE = dsa_pub.pem\nSFEED_URL = https:$(SIMPLE_SLASH)/mac-updates.telegram.org/beta/versions.xml\n",
         "SFEED_URL = https:$(SIMPLE_SLASH)/127.0.0.1/dl/macos/versions.xml\n", 1),
        (UPDATER, f'    static let productionPublicKey = "{TELEGRAM_ED_KEY}"\n',
         "    // pluma: Pluma's update key (empty in a development build, which checks for no updates).\n"
         f'    static let productionPublicKey = "{key}"\n', 1),
        (UPDATER,
         "func updater_resetWithUpdaterSource(_ source: UpdaterSource, force: Bool = true) {\n    #if DEBUG\n",
         "func updater_resetWithUpdaterSource(_ source: UpdaterSource, force: Bool = true) {\n"
         "    // pluma: a build without Pluma's update key (a development build) checks for no updates.\n"
         "    guard let updateKey = Data(base64Encoded: SignedUpdateFeed.publicKey), updateKey.count == 32 else {\n"
         "        return\n"
         "    }\n"
         "    #if DEBUG\n", 1),
        (PBXPROJ, "\t\t\t\tC232EA3D1E1C06EF00C4D38C /* dsa_pub.pem in Resources */,\n", "", 1),
        (PBXPROJ, "\t\t\t\tC21074241E77F5DF006EE5EF /* dsa_pub_prod.pem in Resources */,\n", "", 1),
    )


# Pins: what the edits above rely on stays as it is.
PINS = (
    (UPDATER, '    return Bundle.main.object(forInfoDictionaryKey: "TelegramDisableUpdateChannel") as? Bool != true\n', 1),
    (UPDATER, '        return Bundle.main.object(forInfoDictionaryKey: "SUPublicEDKey") as? String ?? productionPublicKey\n', 1),
    (UPDATER, "        driver = makeUpdateDriver(source)\n", 1),
    # Loom screen updates come from the channel loom_macos through the account
    # (LoomUpdatesInstall.swift 12-78), only with TGLoomFlavour and TGLoomABI in
    # Info.plist (:104-150), which only buildbox/loom-publish.py stamp writes;
    # Pluma's build never calls it, so the app takes no Loom updates. verify()
    # checks the stamp is absent; a change of the mechanism stops the build here.
    (LOOM_UPDATES, 'private let loomUpdatesChannel = "loom_macos"\n', 1),
    # The network engine: the app passes the Rust factory, and the core decides
    # by the stored setting or NetworkEngineSettings.defaultSettings
    # (Network.swift 476-499), which the core patch makes MtProtoKit. If upstream
    # ever passes its own default here, the choice must be made again.
    (APP_DELEGATE, "isICloudEnabled: false, networkEngineFactory: RustNetworkEngineFactory())\n", 1),
    # Analytics: off at launch (the only assignment), and when on they go to the
    # account's server (help.saveAppLog, Analytics.swift 44-55), Pluma's.
    (APP_DELEGATE, "        Analytics.shared.isEnabled = false\n", 1),
)


# --- Telegram's identifiers and keys not shipped -------------------------------------
# Telegram's Firebase configuration is copied into the app and read by nothing
# (FirebaseApp.configure() is commented out, AppDelegate.swift 452).
RESOURCE_EDITS = (
    (PBXPROJ, "\t\t\t\t274DF1DB2DC0BE0400188E7A /* GoogleService-Info.plist in Resources */,\n", "", 1),
)


# --- Crash reports -------------------------------------------------------------------------
# The "quit unexpectedly" card of the chat list sends the reports to the bot
# macos_stable_updater_bot (CrashReportStore.swift 4) through the account; on
# Pluma's server that username is anybody's. As Pluma iOS (CRASH_REPORT_PROMPT):
# the reports go to a chat the user picks, and the user still sees the files
# and the caption before sending (PreviewSenderController). The picker is
# upstream's (ShareObjects.swift 269-279, as AppActionsInstall.swift 1091-1098
# uses it); it may let several chats be picked, the reports go to the first.
CRASH_EDITS = (
    (CRASH_HOOKS, "import PreviewSenderUI\n", "import PreviewSenderUI\nimport ShareUI\n", 1),
    (CRASH_HOOKS,
     "    _ = (context.engine.peers.resolvePeerByName(name: crashReportsBotUsername, referrer: nil) |> filter { $0 != .progress } |> take(1) |> deliverOnMainQueue).start(next: { result in\n"
     "        guard let peer = result.result else {\n"
     "            showModalText(for: context.window, text: L.crashReport.couldNotOpenBot(crashReportsBotUsername))\n"
     "            return\n"
     "        }\n"
     "        navigateToChat(navigation: context.bindings.rootNavigation(), context: context, chatLocation: .peer(peer.id), callback: { controller in\n"
     "            if let preview = PreviewSenderController(urls: reports.map { $0.url }, chatInteraction: controller.chatInteraction, asMedia: false, attributedString: NSAttributedString(string: caption)) {\n"
     "                showModal(with: preview, for: context.window)\n"
     "            }\n"
     "        })\n"
     "    })\n",
     "    // pluma: to a chat the user picks; the username of Telegram's crash bot is anybody's on Pluma's server.\n"
     "    let pick = ShareCallbackObject(context, callback: { peerIds in\n"
     "        guard let peerId = peerIds.first else {\n"
     "            return .complete()\n"
     "        }\n"
     "        DispatchQueue.main.async {\n"
     "            navigateToChat(navigation: context.bindings.rootNavigation(), context: context, chatLocation: .peer(peerId), callback: { controller in\n"
     "                if let preview = PreviewSenderController(urls: reports.map { $0.url }, chatInteraction: controller.chatInteraction, asMedia: false, attributedString: NSAttributedString(string: caption)) {\n"
     "                    showModal(with: preview, for: context.window)\n"
     "                }\n"
     "            })\n"
     "        }\n"
     "        return .complete()\n"
     "    })\n"
     "    if let modal = ShareModalController(pick) {\n"
     "        showModal(with: modal, for: context.window)\n"
     "    }\n", 1),
)


# The crash-recovery window's "download from the website" (CrashRecovery.swift
# 206, 328-337) opens Pluma's site, as Pluma iOS's update prompt does.
def recovery_edits(c):
    return (
        (CRASH_RECOVERY, 'private let websiteURL = URL(string: "https://macos.telegram.org")!\n',
         "// pluma: Pluma's site says how to get the current build.\n"
         f'private let websiteURL = URL(string: "{c.site}/")!\n', 1),
    )


def edits(c):
    team = team_id(c)
    key = sparkle_public_key(c)
    build = build_number(c)
    return (bundle_edits(c, team) + keychain_edits(c) + scheme_edits(c) + api_edits(c) + LEAN_SYNC_EDITS
            + version_edits(c, build) + update_edits(c, key) + RESOURCE_EDITS + CRASH_EDITS + recovery_edits(c))


def patch(tree, c):
    check_config(c)
    for rel, s, count in PINS:
        tree.expect(rel, s, count)
    for rel, old, new, count in edits(c):
        tree.replace(rel, old, new, count)


# --- verify -------------------------------------------------------------------------------

# Telegram's address ranges (core.telegram.org/resources/cidr.txt) and the one
# seed address outside them, and its RSA keys: as pluma-ios's verify, whose
# core mode does not run it (patch.py 13646-13649).
TELEGRAM_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "91.108.56.0/22", "91.108.4.0/22", "91.108.8.0/22", "91.108.16.0/22", "91.108.12.0/22",
    "149.154.160.0/20", "91.105.192.0/23", "91.108.20.0/22", "185.76.151.0/24",
    "2001:b28:f23d::/48", "2001:b28:f23f::/48", "2001:67c:4e8::/48", "2001:b28:f23c::/48", "2a0a:f280::/32",
    "95.161.76.100/32",
))
TELEGRAM_KEY_LINES = (
    "MIIBCgKCAQEA6LszBcC1LGzyr992NzE0ieY+BSaOW622Aa9Bd4ZHLl+TuFQ4lo4g",
    "MIIBCgKCAQEAyMEdY1aR+sCR3ZSJrtztKTKqigvO/vBfqACJLZtS7QMgCGXJ6XIR",
    "MIIBCgKCAQEAyr+18Rex2ohtVy8sroGPBwXD3DOoKCSpjDqYoXgCqB7ioln4eDCF",
)
NETWORK_DIRS = ("submodules/telegram-ios/submodules/MtProtoKit",
                "submodules/telegram-ios/submodules/TelegramCore/Sources",
                "submodules/telegram-ios/submodules/TelegramVoip/Sources")
IPV4 = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")
IPV6 = re.compile(r"(?<![0-9A-Za-z:])[0-9A-Fa-f]{1,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![0-9A-Za-z:])")
# Where the app itself could name a server, an update feed or Telegram's key.
APP_DIRS = ("Telegram-Mac", "TelegramShare", "packages")


def telegram_address(text):
    for pattern, kind in ((IPV4, ipaddress.IPv4Address), (IPV6, ipaddress.IPv6Address)):
        for m in pattern.finditer(text):
            try:
                a = kind(m.group(0))
            except ValueError:
                continue
            if any(a.version == net.version and a in net for net in TELEGRAM_NETWORKS):
                return str(a)
    return None


def source_files(tree, dirs, suffixes):
    """Files of the app's targets, without unit tests (directories ending in
    Tests) and without links (each file is read once, by its real path)."""
    for d in dirs:
        base = tree.path(d)
        if not base.is_dir():
            raise PatchError(f"{d}: missing; not a full checkout")
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(tree.root).as_posix()
            if (p.suffix in suffixes and not p.is_symlink() and p.is_file()
                    and not any(part.endswith("Tests") for part in rel.split("/")[:-1])):
                yield rel


def verify_edits(tree, c):
    for rel, s, count in PINS:
        if tree.count(rel, s) != count:
            raise PatchError(f"{rel}: {s.strip()!r} changed")
    for rel, old, new, count in edits(c):
        if new and tree.count(rel, new) < count:
            raise PatchError(f"{rel}: Pluma's edit is not in place: {new.strip()[:80]!r}")
        if old not in new and tree.count(rel, old) != 0:
            raise PatchError(f"{rel}: upstream's text is still there: {old.strip()[:80]!r}")


def verify_identity(tree, c):
    team = team_id(c)
    if tree.read(APP_ENTITLEMENTS) != app_entitlements(c, team):
        raise PatchError(f"{APP_ENTITLEMENTS}: not Pluma's entitlements (an upstream entitlement changed?)")
    if tree.read(SHARE_ENTITLEMENTS) != share_entitlements(c, team):
        raise PatchError(f"{SHARE_ENTITLEMENTS}: not Pluma's entitlements (an upstream entitlement changed?)")
    ids = re.findall(r"PRODUCT_BUNDLE_IDENTIFIER = ([^;]+);", tree.read(PBXPROJ))
    if ids.count(c.bundle_id) != 2 or ids.count(f"{c.bundle_id}.TelegramShare") != 2:
        raise PatchError(f"{PBXPROJ}: the app and its share extension are not {c.bundle_id}")
    # The XPC services and the update helper keep upstream's identifiers
    # (private to the bundle); no target may be Telegram's app or its extension.
    for value in ids:
        if value in (TELEGRAM_BUNDLE_ID, f"{TELEGRAM_BUNDLE_ID}.TelegramShare"):
            raise PatchError(f"{PBXPROJ}: a target is still {value}")
    config = tree.read(API_CONFIG)
    for s in (TELEGRAM_API_HASH, f'"{TELEGRAM_BUNDLE_ID}"', f'"{TELEGRAM_TEAM_ID}"', "        return 9\n"):
        if s in config:
            raise PatchError(f"{API_CONFIG}: Telegram's {s.strip()} is still there")
    if config.count('        return "macos"\n') != 1:
        raise PatchError(f"{API_CONFIG}: the language pack is not macos")

    plist = plistlib.loads(tree.read(APP_PLIST).encode("utf-8"))
    schemes = [s for t in plist.get("CFBundleURLTypes", []) for s in t.get("CFBundleURLSchemes", [])]
    if schemes != [c.scheme]:
        raise PatchError(f"{APP_PLIST}: registers {schemes}, not {c.scheme} alone")
    if plist.get("CFBundleName") != c.app_name or plist.get("CFBundleDisplayName") != c.app_name:
        raise PatchError(f"{APP_PLIST}: the app is not named {c.app_name}")
    share = plistlib.loads(tree.read(SHARE_PLIST).encode("utf-8"))
    if share.get("CFBundleDisplayName") != c.app_name:
        raise PatchError(f"{SHARE_PLIST}: the share extension is not named {c.app_name}")
    version = f"{UPSTREAM_BUILD}.{build_number(c)}"
    if plist.get("CFBundleVersion") != version or share.get("CFBundleVersion") != version:
        raise PatchError(f"{APP_PLIST}, {SHARE_PLIST}: CFBundleVersion is not {version} in both")
    if re.search(r'LSSetDefaultHandlerForURLScheme\("(tg|telegram|ton|tc)"', tree.read(APP_DELEGATE)):
        raise PatchError(f"{APP_DELEGATE}: still takes a scheme of Telegram's at launch")


def verify_updates(tree, c):
    key = sparkle_public_key(c)
    plist = plistlib.loads(tree.read(APP_PLIST).encode("utf-8"))
    if plist.get("SUPublicEDKey") != key or "SUPublicDSAKeyFile" in plist:
        raise PatchError(f"{APP_PLIST}: the update key is not Pluma's alone")
    if plist.get("TelegramDisableUpdateChannel") is not True:
        raise PatchError(f"{APP_PLIST}: updates may still come through a channel")
    if plist.get("SUFeedURL") != "${SFEED_URL}":
        raise PatchError(f"{APP_PLIST}: the feed is not the build's SFEED_URL")
    if any(k.startswith("TGLoom") for k in plist):
        raise PatchError(f"{APP_PLIST}: stamped for Loom updates (TGLoomFlavour/TGLoomABI)")
    feeds = {RELEASE_XCCONFIG: f"https:$(SIMPLE_SLASH)/{c.site_host}/dl/macos/versions.xml",
             DEBUG_XCCONFIG: "https:$(SIMPLE_SLASH)/127.0.0.1/dl/macos/versions.xml"}
    for rel, feed in feeds.items():
        text = tree.read(rel)
        found = re.findall(r"^SFEED_URL = (.*)$", text, re.M)
        if found != [feed] or "DSA_PEM_FILE" in text:
            raise PatchError(f"{rel}: the update feed is not Pluma's ({found})")
    # Loom plugins have no repository: the build variables Info.plist names
    # (99-102) are defined nowhere, so LoomPluginsInstall.swift 501-508 makes no
    # repository and connects nowhere.
    xcconfigs = [p.relative_to(tree.root).as_posix() for p in sorted(tree.path("Telegram-Mac").glob("*.xcconfig"))]
    for rel in [PBXPROJ, *xcconfigs]:
        if re.search(r"LOOM_PLUGIN_(REPOSITORY_URL|PUBLISHER_KEY)\s*=", tree.read(rel)):
            raise PatchError(f"{rel}: defines a Loom plugin repository")
    if plist.get("LoomPluginRepositoryURL") != "$(LOOM_PLUGIN_REPOSITORY_URL)":
        raise PatchError(f"{APP_PLIST}: LoomPluginRepositoryURL changed")
    if BUILD_SH.is_file():
        build = BUILD_SH.read_text(encoding="utf-8")
        for tool in ("loom-publish.py", "configure-update-feed.py", "configurations/"):
            if tool in build:
                raise PatchError(f"ci/build.sh: runs {tool}, which would stamp or configure Telegram's updates")
    pbx = tree.read(PBXPROJ)
    for name in ("dsa_pub.pem", "dsa_pub_prod.pem", "GoogleService-Info.plist"):
        if re.search(r"^\t\t\t\t[0-9A-F]{24} /\* " + re.escape(name) + r" in Resources \*/,$", pbx, re.M):
            raise PatchError(f"{PBXPROJ}: {name} is still copied into the app")
    for name in ("AppCenter.framework in ", "AppCenterCrashes.framework in ", "AppCenterAnalytics.framework in "):
        if name in pbx:
            raise PatchError(f"{PBXPROJ}: {name.strip()} the app is linked with Telegram's crash reporting")
    # The build configurations: Debug.xcconfig and Release.xcconfig, which
    # include common.xcconfig. Beta.xcconfig and configurations/* are Telegram's
    # CI's (buildbox/build-mac.sh 38-40 copies one over Release.xcconfig), which
    # Pluma's build never runs.
    bases = set(re.findall(r"baseConfigurationReference = [0-9A-F]{24} /\* ([^ ]+) \*/;", pbx))
    if bases != {"Debug.xcconfig", "Release.xcconfig"}:
        raise PatchError(f"{PBXPROJ}: built with the configurations {sorted(bases)}, not Debug and Release alone")
    for rel in source_files(tree, APP_DIRS, (".swift", ".m", ".mm", ".h", ".plist", ".xcconfig")):
        if rel.endswith(".xcconfig") and rel.rsplit("/", 1)[-1] not in ("Debug.xcconfig", "Release.xcconfig", "common.xcconfig"):
            continue
        # As bytes: some property lists are binary.
        text = tree.path(rel).read_bytes()
        if TELEGRAM_ED_KEY.encode() in text:
            raise PatchError(f"{rel}: Telegram's update key is still there")
        if b"mac-updates.telegram.org" in text:
            raise PatchError(f"{rel}: Telegram's update feed is still there")


def verify_reports(tree, c):
    for rel in source_files(tree, ("Telegram-Mac", "packages"), (".swift",)):
        if rel.startswith("packages/CrashReports/"):
            continue
        if "crashReportsBotUsername" in tree.read(rel):
            raise PatchError(f"{rel}: crash reports may still go to Telegram's crash bot")
    if tree.read(APP_DELEGATE).count("Analytics.shared.isEnabled") != 1:
        raise PatchError(f"{APP_DELEGATE}: analytics are switched somewhere else")
    if "macos.telegram.org" in tree.read(CRASH_RECOVERY):
        raise PatchError(f"{CRASH_RECOVERY}: the recovery window still opens Telegram's site")


def verify_network(tree, c):
    if "        return NetworkEngineSettings(engine: .mtProtoKit)\n" not in tree.read(NETWORK_ENGINE):
        raise PatchError(f"{NETWORK_ENGINE}: the default engine is not MtProtoKit (the core patch did not run?)")
    for rel in source_files(tree, NETWORK_DIRS, (".swift", ".m", ".h", ".mm", ".c", ".cpp")):
        text = tree.read(rel)
        address = telegram_address(text)
        if address:
            raise PatchError(f"{rel}: Telegram's address {address} is still there")
        for line in TELEGRAM_KEY_LINES:
            if line in text:
                raise PatchError(f"{rel}: Telegram's key {line[:24]}... is still there")
    for rel in source_files(tree, APP_DIRS, (".swift", ".m", ".mm")):
        text = tree.read(rel)
        if "MTDatacenterAddress(" in text or "BEGIN RSA PUBLIC KEY" in text:
            raise PatchError(f"{rel}: the app names a server or a server key of its own")


def verify(tree, c):
    check_config(c)
    verify_edits(tree, c)
    verify_identity(tree, c)
    verify_updates(tree, c)
    verify_reports(tree, c)
    verify_network(tree, c)

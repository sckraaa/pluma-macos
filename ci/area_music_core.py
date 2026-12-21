"""Pluma's edits of the app: what it tells the server it reads, and the Music
section's messages (tasks 142 and 143 of the server repository, ADR 0077).

- The schema of Pluma's own constructors and the section's part of the core
  (its media, updates, privacy key) are pluma-ios's core patch, which runs
  first at PLUMA_IOS_REF: the edits here use it, and both patch and verify
  check that the core has every line of the server's file
  (music/schema/pluma_own.tl, ci/music_schema.py).
- The params of initConnection of the two processes that connect, the app and
  its share extension, name what this app reads: pluma_cdn, large files over
  HTTPS from the server's CDN (ADR 0071; the core has had the code, the app did
  not say so), and pluma_music, the section's constructors, once PLUMA_MUSIC of
  config/app.env lets it.
- Until the section's bubble is there (task 150), its messages show as what
  they are to this build: unsupported.
"""
from plumatree import PatchError

import music_schema

API_CONFIG = "packages/ApiCredentials/Sources/ApiCredentials/Config.swift"
APP_DELEGATE = "Telegram-Mac/app/AppDelegate.swift"
SHARE_CONTROLLER = "TelegramShare/ShareViewController.swift"
MESSAGE_ELIGIBILITY = "packages/ChatUI/Sources/ChatUI/ChatMessageEligibility.swift"
PULL_TEXT = "packages/MessageTextUtils/Sources/MessageTextUtils/PullText.swift"
CORE = "submodules/telegram-ios/submodules"
CORE_SCHEME = f"{CORE}/TelegramApi/swift_scheme.tl"
CORE_MEDIA = f"{CORE}/TelegramCore/Sources/PlumaMusic/PlumaMusicMedia.swift"

# Both processes make their params with a signal on a background queue, for the
# signature of the app takes a while to read: the network starts without any,
# and its first initConnection would turn the capabilities off for every
# session of the key until the second (the server keeps the last params of the
# key, and MtProtoKit sends them only when they change,
# MTRequestMessageService.m 585). So the capabilities go first, at once.
# (indent of the signal, file)
PARAMS_SIGNALS = ((" " * 16, APP_DELEGATE), (" " * 8, SHARE_CONTROLLER))


def params_signal(indent, first):
    body = (f"{indent}    subscriber.putNext(ApiEnvironment.appData)\n"
            f"{indent}    subscriber.putCompletion()\n"
            f"{indent}    return EmptyDisposable\n")
    head = f"{indent}let appData: Signal<Data?, NoError> = "
    if not first:
        return head + "Signal { subscriber in\n" + body + f"{indent}}} |> runOn(.concurrentBackgroundQueue())\n"
    return (f"{indent}// pluma: what this app reads, before the network starts; the signature after it (task 143).\n"
            + head + "Signal<Data?, NoError>.single(ApiEnvironment.plumaParams)\n"
            f"{indent}|> then(Signal<Data?, NoError> {{ subscriber in\n" + body + f"{indent}}} |> runOn(.concurrentBackgroundQueue()))\n")


PARAMS_OLD = ('        let dict:[String: String] = ["bundleId": bundleId, "data": apiData]\n'
              "        return try! JSONSerialization.data(withJSONObject: dict, options: [])\n"
              "    }\n")


def params_new(c):
    music = f', "{music_schema.PARAM}": {c.music_version}' if c.music_version else ""
    return ('        // pluma: with what this app reads (task 143).\n'
            '        let dict = plumaCapabilities.merging(["bundleId": bundleId, "data": apiData], uniquingKeysWith: { _, last in last })\n'
            "        return try! JSONSerialization.data(withJSONObject: dict, options: [])\n"
            "    }\n"
            "    // pluma: what this app reads that Telegram's server has not, for initConnection.params: large files over\n"
            "    // HTTPS from the server's CDN (ADR 0071 of the server repository) and the Music section's constructors\n"
            "    // (ADR 0077), the latter only in a build that shows them.\n"
            "    private static var plumaCapabilities: [String: Any] {\n"
            f'        return ["pluma_cdn": 1{music}]\n'
            "    }\n"
            "    // pluma: appData without the signature, which takes a while to read.\n"
            "    public static var plumaParams: Data {\n"
            '        let dict = plumaCapabilities.merging(["bundleId": bundleId], uniquingKeysWith: { _, last in last })\n'
            "        return try! JSONSerialization.data(withJSONObject: dict, options: [])\n"
            "    }\n")


# (file, old, new, count)
MESSAGE_EDITS = (
    (MESSAGE_ELIGIBILITY,
     "        !message.text.isEmpty && message.anyMedia is TelegramMediaUnsupported\n",
     "        // pluma: the Music section's media have no bubble of their own yet (task 143).\n"
     "        !message.text.isEmpty && (message.anyMedia is TelegramMediaUnsupported || message.anyMedia is PlumaMusicMedia)\n", 1),
    (MESSAGE_ELIGIBILITY,
     "        if message.anyMedia is TelegramMediaUnsupported {\n            return true\n        }\n",
     "        if message.anyMedia is TelegramMediaUnsupported || message.anyMedia is PlumaMusicMedia { // pluma: see above\n            return true\n        }\n", 1),
    (PULL_TEXT,
     "        case _ as TelegramMediaUnsupported:\n",
     "        case _ as TelegramMediaUnsupported, _ as PlumaMusicMedia: // pluma: no text of their own yet (task 143)\n", 1),
)
# Every process that connects: (file, text, count). The app's lab
# (LoomParityLab.swift) has an engine that is never online.
PARAMS_SITES = (
    (APP_DELEGATE, "NetworkInitializationArguments(", 1),
    (APP_DELEGATE, "appData: appData, ", 1),
    (SHARE_CONTROLLER, "NetworkInitializationArguments(", 1),
    (SHARE_CONTROLLER, "appData: appData, ", 1),
)
LAB = "Telegram-Mac/app/LoomParityLab.swift"
LAB_ENGINE = "networkEngineFactory: LabOfflineEngineFactory("


def edits(c):
    return (tuple((rel, params_signal(indent, False), params_signal(indent, True), 1) for indent, rel in PARAMS_SIGNALS)
            + ((API_CONFIG, PARAMS_OLD, params_new(c), 1),) + MESSAGE_EDITS)


def verify_core(tree):
    """The core patch at PLUMA_IOS_REF is one with the section."""
    try:
        missing = music_schema.missing(tree.read(CORE_SCHEME))
    except music_schema.SchemaError as e:
        raise PatchError(str(e)) from None
    if missing or not tree.exists(CORE_MEDIA):
        raise PatchError(f"{CORE_SCHEME}: {len(missing)} lines of music/schema/pluma_own.tl are not there; "
                         "the core patch (PLUMA_IOS_REF, upstream.env) is older than the Music section's core, or another")


def verify_app(tree, c):
    for rel, old, new, count in edits(c):
        text = tree.read(rel)
        if text.count(new) != count or (old not in new and old in text):
            raise PatchError(f"{rel}: an edit of the Music section is not there ({new.strip().splitlines()[-1][:80]!r})")
    config = tree.read(API_CONFIG)
    if config.count('"pluma_cdn"') != 1:
        raise PatchError(f"{API_CONFIG}: pluma_cdn is not declared once")
    if config.count(f'"{music_schema.PARAM}"') != (1 if c.music_version else 0):
        raise PatchError(f"{API_CONFIG}: {music_schema.PARAM} is declared by a build that cannot show the section's messages, "
                         "or is missing in one that can")
    for rel, s, count in PARAMS_SITES:
        if tree.count(rel, s) != count:
            raise PatchError(f"{rel}: {tree.count(rel, s)} occurrences of {s!r}, expected {count}; "
                             "a process may connect without the params")
    known = {APP_DELEGATE, SHARE_CONTROLLER, LAB}
    if tree.count(LAB, "NetworkInitializationArguments(") != 1 or tree.count(LAB, LAB_ENGINE) != 1:
        raise PatchError(f"{LAB}: the lab's network is not the offline one")
    for top in ("Telegram-Mac", "TelegramShare", "packages"):
        for path in sorted((tree.root / top).rglob("*.swift")):
            rel = path.relative_to(tree.root).as_posix()
            if "/Tests/" in rel or rel in known or not path.is_file():
                continue
            if "NetworkInitializationArguments(" in path.read_text(encoding="utf-8"):
                raise PatchError(f"{rel}: another place connects; its params are not known to have the capabilities")


def patch(tree, c):
    verify_core(tree)
    for rel, old, new, count in edits(c):
        tree.replace(rel, old, new, count)


def verify(tree, c):
    verify_core(tree)
    verify_app(tree, c)

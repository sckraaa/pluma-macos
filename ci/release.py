#!/usr/bin/env python3
"""The release of the app: the checks of the built and of the signed app, its
version, and the Sparkle feed of the update (README, Releases).

    release.py check APP --build N      Pluma's checks of the built app, before
                                        signing; prints the release's version
    release.py version APP              prints "<version> <build>"
    release.py feed --app APP --archive ZIP --signature SIG --out FILE
                                        writes the feed of the release, unsigned
    release.py verify --app APP --archive ZIP --feed FILE
                                        checks the update archive and the signed
                                        feed as the installed app will
    release.py signatures APP --team T --kit DIR
                                        checks that every Mach-O file of the app
                                        is signed by team T for notarization

The version of a release is "<CFBundleShortVersionString>.<build>", the build
zero-padded to five digits ("13.4.0.00012"), as Pluma Desktop names its
releases (its ci/publish.sh): the releases service of the server takes it
for the platform macos. The build is Pluma's part of CFBundleVersion,
"<upstream build>.<build>" (ci/area_identity.py, the version).

The feed is what the app's updater reads (Telegram-Mac/updater/
AppUpdateViewController.swift at upstream.env's UPSTREAM_REF): an RSS appcast
with one item whose enclosure carries the archive's url, length and EdDSA
signature (:852-857) and sparkle:version, the CFBundleVersion Sparkle orders
updates by (:1119-1123); the app reads only a feed that ends with a signature
of the whole of it by the key in its Info.plist (SignedUpdateFeed.content,
:263-277), which Sparkle's sign_update appends (common_cli/Signing.swift,
signAppcast). Its shape follows upstream's own generator
(buildbox/teleharness-appcast.py), without the attributes that only Telegram's
update channels read (internalUrl, environment, fileName; :1631-1637) and
without a DSA signature.
"""
import argparse
import base64
import binascii
import email.utils
import io
import os
import pathlib
import plistlib
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape, quoteattr

CI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CI))

import ed25519  # noqa: E402
from area_identity import UPSTREAM_BUILD, sparkle_public_key  # noqa: E402
from plumatree import Config, PatchError, load_env  # noqa: E402

APP_ENV = CI.parent / "config" / "app.env"
SHARE = "Contents/PlugIns/TelegramShare.appex"
SPARKLE_NS = "http://www.andymatuschak.org/xml-namespaces/sparkle"
# SignedUpdateFeed.content (AppUpdateViewController.swift 248, 263-277).
SIGNATURE_PREFIX = b"<!-- sparkle-signatures:\n"
MAX_FEED = 8 << 20
# The languages of release/notes.<language>.txt; the first is for every other.
NOTES_LANGUAGES = ("en", "ru")
# Telegram's update-time resources the app must not carry
# (ci/area_identity.py removes them from the project).
FOREIGN_RESOURCES = ("GoogleService-Info.plist", "dsa_pub.pem", "dsa_pub_prod.pem")


class ReleaseError(Exception):
    pass


def config():
    try:
        return Config(load_env(APP_ENV), "server")
    except PatchError as e:
        raise ReleaseError(str(e)) from None


def read_plist(path):
    try:
        with open(path, "rb") as f:
            return plistlib.load(f)
    except (OSError, plistlib.InvalidFileException) as e:
        raise ReleaseError(f"{path}: {e}") from None


def release_version(info):
    """(version, build) of the app whose Info.plist is info."""
    short = info.get("CFBundleShortVersionString", "")
    bundle = info.get("CFBundleVersion", "")
    if not re.fullmatch(r"\d{1,4}\.\d{1,9}\.\d{1,9}", short):
        raise ReleaseError(f"CFBundleShortVersionString {short!r} is not <major>.<minor>.<patch>")
    m = re.fullmatch(re.escape(UPSTREAM_BUILD) + r"\.([1-9][0-9]{0,4})", bundle)
    if not m:
        raise ReleaseError(f"CFBundleVersion {bundle!r} is not {UPSTREAM_BUILD}.<build of Pluma, 1 to 99999>")
    build = int(m.group(1))
    return f"{short}.{build:05d}", build


def app_info(app):
    return read_plist(pathlib.Path(app) / "Contents" / "Info.plist")


def check(app, c, build):
    """Pluma's checks of a built app before it is signed: its identity, its
    updates and its version (ci/area_identity.py made them so; this checks
    what the build produced from them)."""
    app = pathlib.Path(app)
    if app.name != f"{c.app_name}.app":
        raise ReleaseError(f"{app}: not {c.app_name}.app")
    info = app_info(app)
    share = read_plist(app / SHARE / "Contents" / "Info.plist")
    problems = []
    if info.get("CFBundleIdentifier") != c.bundle_id:
        problems.append(f"CFBundleIdentifier is {info.get('CFBundleIdentifier')!r}, not {c.bundle_id}")
    if share.get("CFBundleIdentifier") != f"{c.bundle_id}.TelegramShare":
        problems.append(f"the share extension is {share.get('CFBundleIdentifier')!r}, not {c.bundle_id}.TelegramShare")
    if info.get("CFBundleName") != c.app_name or info.get("CFBundleDisplayName") != c.app_name:
        problems.append(f"the app is not named {c.app_name}")
    schemes = [s for t in info.get("CFBundleURLTypes", []) for s in t.get("CFBundleURLSchemes", [])]
    if schemes != [c.scheme]:
        problems.append(f"registers the schemes {schemes}, not {c.scheme} alone")
    feed = f"{c.site}/dl/macos/versions.xml"
    if info.get("SUFeedURL") != feed:
        problems.append(f"SUFeedURL is {info.get('SUFeedURL')!r}, not {feed}")
    try:
        key = sparkle_public_key(c)
    except PatchError as e:
        raise ReleaseError(str(e)) from None
    if info.get("SUPublicEDKey") != key:
        problems.append("SUPublicEDKey is not config/app.env's PLUMA_SPARKLE_PUBLIC_KEY")
    if "SUPublicDSAKeyFile" in info:
        problems.append("SUPublicDSAKeyFile is set")
    if info.get("TelegramDisableUpdateChannel") is not True:
        problems.append("updates may come through a channel (TelegramDisableUpdateChannel)")
    if any(k.startswith("TGLoom") for k in info):
        problems.append("stamped for Loom updates (TGLoomFlavour/TGLoomABI)")
    if info.get("SOURCE") != "STABLE":
        problems.append(f"SOURCE is {info.get('SOURCE')!r}, not STABLE")
    if not re.fullmatch(r"\d{1,2}\.\d{1,2}(\.\d{1,2})?", str(info.get("LSMinimumSystemVersion", ""))):
        problems.append(f"LSMinimumSystemVersion {info.get('LSMinimumSystemVersion')!r} is not a macOS version")
    for name in FOREIGN_RESOURCES:
        if (app / "Contents" / "Resources" / name).exists():
            problems.append(f"Contents/Resources/{name} is in the app")
    if share.get("CFBundleVersion") != info.get("CFBundleVersion"):
        problems.append(f"the share extension is {share.get('CFBundleVersion')!r}, the app {info.get('CFBundleVersion')!r}")
    version, got = release_version(info)
    if got != build:
        problems.append(f"the app is build {got}, not {build} (BUILD_NUMBER)")
    if problems:
        raise ReleaseError(f"{app}: " + "; ".join(problems))
    return version


def decode_signature(text, what):
    try:
        signature = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        signature = b""
    if len(signature) != 64:
        # The value is not printed: it may be a tool's message that names a key.
        raise ReleaseError(f"{what} is not a base64 EdDSA signature")
    return signature


def notes(directory=CI.parent / "release"):
    """What is new in the release, by language."""
    texts = {}
    for language in NOTES_LANGUAGES:
        path = pathlib.Path(directory) / f"notes.{language}.txt"
        texts[language] = path.read_text(encoding="utf-8").strip()
        if not texts[language]:
            raise ReleaseError(f"{path} is empty")
    return texts


def feed(app, archive, signature, c, news, now=None):
    """The feed of the release of app whose update archive is archive (its
    EdDSA signature: signature), before it is signed. news is what the update
    window says about the release, by language: Sparkle takes the description
    of the language the app runs in (SUAppcast.m, bestNodeInNodes)."""
    info = app_info(app)
    version, _ = release_version(info)
    archive = pathlib.Path(archive)
    name = f"{c.app_name}-{version}.zip"
    if archive.name != name:
        raise ReleaseError(f"{archive}: the update archive of {version} is {name}")
    decode_signature(signature, "the signature of the archive")
    if "LSMinimumSystemVersion" not in info:
        raise ReleaseError(f"{app}: no LSMinimumSystemVersion")
    enclosure = (
        ("url", f"{c.site}/dl/macos/{version}/{name}"),
        ("length", str(archive.stat().st_size)),
        ("type", "application/octet-stream"),
        ("sparkle:version", info["CFBundleVersion"]),
        ("sparkle:shortVersionString", info["CFBundleShortVersionString"]),
        ("sparkle:edSignature", signature),
    )
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<rss version="2.0" xmlns:sparkle="{SPARKLE_NS}">',
        "<channel>",
        f"<title>{escape(c.app_name)}</title>",
        "<item>",
        f"<title>{escape(info['CFBundleShortVersionString'])} ({escape(info['CFBundleVersion'])})</title>",
        f"<pubDate>{email.utils.formatdate(time.time() if now is None else now, usegmt=True)}</pubDate>",
        *(f"<description xml:lang={quoteattr(language)}>{escape(escape(text))}</description>" for language, text in news.items()),
        "<enclosure " + " ".join(f"{k}={quoteattr(v)}" for k, v in enclosure) + "/>",
        f"<sparkle:minimumSystemVersion>{escape(info['LSMinimumSystemVersion'])}</sparkle:minimumSystemVersion>",
        "</item>",
        "</channel>",
        "</rss>",
    ]
    return "\n".join(lines) + "\n"


def signed_content(data, public):
    """The feed without its signature, if the signature is good, as the app
    reads it (SignedUpdateFeed.content)."""
    if len(data) > MAX_FEED:
        raise ReleaseError("the feed is larger than the app reads")
    marker = data.rfind(SIGNATURE_PREFIX)
    if marker < 0:
        raise ReleaseError("the feed is not signed (no sparkle-signatures)")
    try:
        trailer = data[marker + len(SIGNATURE_PREFIX):].decode("utf-8")
    except UnicodeDecodeError:
        raise ReleaseError("the feed's signature is not text") from None
    lines = trailer.split("\n")
    if (len(lines) != 4 or not lines[0].startswith("edSignature: ") or not lines[1].startswith("length: ")
            or lines[2] != "-->" or lines[3] != ""):
        raise ReleaseError("the feed's signature is not in the form the app reads")
    signature = decode_signature(lines[0][len("edSignature: "):], "the feed's signature")
    if lines[1][len("length: "):] != str(marker):
        raise ReleaseError("the feed's signature covers another length than the feed")
    content = data[:marker]
    if not ed25519.verify(public, content, signature):
        raise ReleaseError("the feed's signature is not of the app's update key (SUPublicEDKey)")
    return content


def archive_app(archive, app_name):
    """The Info.plist of the one app the update archive holds; the app takes
    the archive's single .app (AppUpdateViewController.swift 1175-1185)."""
    try:
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            # ditto keeps extended attributes in AppleDouble files ("._"),
            # which it merges back into the files when it unpacks.
            top = {n.split("/", 1)[0] for n in names}
            top = {n for n in top if not n.startswith("._") and n != "__MACOSX"}
            if top != {f"{app_name}.app"}:
                raise ReleaseError(f"{archive}: holds {sorted(top)}, not {app_name}.app alone")
            return plistlib.load(io.BytesIO(z.read(f"{app_name}.app/Contents/Info.plist")))
    except (OSError, KeyError, zipfile.BadZipFile, plistlib.InvalidFileException) as e:
        raise ReleaseError(f"{archive}: {e}") from None


def verify(app, archive, feed_path, c):
    """Checks the update archive and the signed feed against the app's own
    update key and version, as the installed app will read them."""
    info = app_info(app)
    version, _ = release_version(info)
    try:
        public = base64.b64decode(info.get("SUPublicEDKey", ""), validate=True)
    except (binascii.Error, ValueError):
        public = b""
    if len(public) != 32:
        raise ReleaseError(f"{app}: SUPublicEDKey is not an EdDSA public key")
    archive = pathlib.Path(archive)
    content = signed_content(pathlib.Path(feed_path).read_bytes(), public)
    try:
        root = ET.fromstring(content)
    except ET.ParseError as e:
        raise ReleaseError(f"{feed_path}: {e}") from None
    items = root.findall("./channel/item")
    if len(items) != 1:
        raise ReleaseError(f"{feed_path}: {len(items)} items, not one")
    enclosures = items[0].findall("enclosure")
    if len(enclosures) != 1:
        raise ReleaseError(f"{feed_path}: the item has {len(enclosures)} enclosures, not one")
    attrs = {k.replace("{" + SPARKLE_NS + "}", "sparkle:"): v for k, v in enclosures[0].attrib.items()}
    minimum = items[0].findtext("{" + SPARKLE_NS + "}minimumSystemVersion")
    expected = {
        "url": f"{c.site}/dl/macos/{version}/{c.app_name}-{version}.zip",
        "length": str(archive.stat().st_size),
        "sparkle:version": info["CFBundleVersion"],
        "sparkle:shortVersionString": info["CFBundleShortVersionString"],
    }
    for k, v in expected.items():
        if attrs.get(k) != v:
            raise ReleaseError(f"{feed_path}: enclosure {k} is {attrs.get(k)!r}, not {v!r}")
    if archive.name != expected["url"].rsplit("/", 1)[1]:
        raise ReleaseError(f"{archive}: not the archive the feed names")
    if minimum != info.get("LSMinimumSystemVersion"):
        raise ReleaseError(f"{feed_path}: minimumSystemVersion {minimum!r} is not the app's {info.get('LSMinimumSystemVersion')!r}")
    signature = decode_signature(attrs.get("sparkle:edSignature", ""), "the archive's signature in the feed")
    if not ed25519.verify(public, archive.read_bytes(), signature):
        raise ReleaseError(f"{archive}: its signature in the feed is not of the app's update key (SUPublicEDKey)")
    inner = archive_app(archive, c.app_name)
    for k in ("CFBundleIdentifier", "CFBundleVersion", "SUPublicEDKey"):
        if inner.get(k) != info.get(k):
            raise ReleaseError(f"{archive}: the app inside has another {k} than {app}")
    return version


# --- Signatures ------------------------------------------------------------
MACHO_MAGICS = {bytes.fromhex(m) for m in ("feedface", "cefaedfe", "feedfacf", "cffaedfe", "cafebabe", "cafebabf")}


def is_macho(path):
    try:
        with open(path, "rb") as f:
            head = f.read(8)
    except OSError:
        return False
    if head[:4] not in MACHO_MAGICS:
        return False
    if head[:4] in (bytes.fromhex("cafebabe"), bytes.fromhex("cafebabf")):
        # A universal binary has a few architectures; a Java class file
        # shares the magic with its version (45 and up) in their place.
        return 0 < int.from_bytes(head[4:8], "big") < 20
    return True


def macho_files(app):
    for root, dirs, files in os.walk(app):
        dirs.sort()
        for name in sorted(files):
            p = pathlib.Path(root) / name
            if not p.is_symlink() and is_macho(p):
                yield p


def signature_problems(details, team):
    """What makes the output of codesign -dv --verbose=4 for one file fall
    short of what notarization takes: Pluma's Developer ID, the hardened
    runtime and a secure timestamp."""
    problems = []
    if f"TeamIdentifier={team}" not in details.splitlines():
        problems.append(f"not signed by team {team}")
    if not any(line.startswith("Authority=Developer ID Application: ") for line in details.splitlines()):
        problems.append("not signed with a Developer ID Application certificate")
    flags = re.search(r"flags=0x[0-9a-f]+\(([^)]*)\)", details)
    if not flags or "runtime" not in flags.group(1).split(","):
        problems.append("without the hardened runtime")
    if not any(line.startswith("Timestamp=") for line in details.splitlines()):
        problems.append("without a secure timestamp")
    return problems


def entitlements_of(code):
    run = subprocess.run(["/usr/bin/codesign", "-d", "--entitlements", "-", "--xml", str(code)],
                         capture_output=True)
    if run.returncode != 0:
        raise ReleaseError(f"{code}: codesign -d: {run.stderr.decode(errors='replace').strip()}")
    return plistlib.loads(run.stdout) if run.stdout.strip() else {}


def signatures(app, team, kit):
    app = pathlib.Path(app)
    problems = []
    files = list(macho_files(app))
    if not files:
        raise ReleaseError(f"{app}: no code")
    for p in files:
        run = subprocess.run(["/usr/bin/codesign", "-dv", "--verbose=4", str(p)], capture_output=True, text=True)
        found = [run.stderr.strip() or "not signed"] if run.returncode != 0 else signature_problems(run.stderr, team)
        problems += [f"{p.relative_to(app.parent)}: {x}" for x in found]
    kit = pathlib.Path(kit)
    for code, path in ((app, kit / "Telegram-Mac" / "Telegram-Mac.entitlements"),
                       (app / SHARE, kit / "TelegramShare" / "TelegramShare.entitlements")):
        if entitlements_of(code) != read_plist(path):
            problems.append(f"{code.relative_to(app.parent)}: signed with other entitlements than {path.name}")
    if problems:
        raise ReleaseError("\n".join(problems))
    return len(files)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check")
    p.add_argument("app")
    p.add_argument("--build", type=int, required=True)
    p = sub.add_parser("version")
    p.add_argument("app")
    p = sub.add_parser("feed")
    p.add_argument("--app", required=True)
    p.add_argument("--archive", required=True)
    p.add_argument("--signature", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("verify")
    p.add_argument("--app", required=True)
    p.add_argument("--archive", required=True)
    p.add_argument("--feed", required=True)
    p = sub.add_parser("signatures")
    p.add_argument("app")
    p.add_argument("--team", required=True)
    p.add_argument("--kit", required=True)
    a = ap.parse_args(argv)
    try:
        if a.command == "check":
            print(check(a.app, config(), a.build))
        elif a.command == "version":
            print(*release_version(app_info(a.app)))
        elif a.command == "feed":
            pathlib.Path(a.out).write_text(feed(a.app, a.archive, a.signature, config(), notes()), encoding="utf-8")
        elif a.command == "verify":
            print(f"release: {verify(a.app, a.archive, a.feed, config())}: the archive and the feed are signed by the app's update key")
        elif a.command == "signatures":
            n = signatures(a.app, a.team, a.kit)
            print(f"release: {n} Mach-O files of {a.app} signed by {a.team}, hardened runtime, timestamped")
    except (ReleaseError, OSError) as e:
        print(f"release: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

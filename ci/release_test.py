"""Tests of ci/release.py: the checks of the built app, the version, the feed
and its check, on a made-up app with a throwaway update key.

    python3 -I -m unittest discover -s ci -p '*_test.py'
"""
import base64
import html
import os
import pathlib
import plistlib
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

CI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CI))

import ed25519  # noqa: E402
import release  # noqa: E402
from plumatree import Config, load_env  # noqa: E402

SEED = bytes(range(1, 33))
PUBLIC = base64.b64encode(ed25519.public_key(SEED)).decode()
BUILD = 12
VERSION = "13.4.0.00012"
NEWS = {"en": "Music & more: <b> is text", "ru": "Музыка"}


def config(**changes):
    values = load_env(CI.parent / "config" / "app.env")
    values["PLUMA_SPARKLE_PUBLIC_KEY"] = PUBLIC
    values.update(changes)
    return Config(values, "server")


def sparkle_sign(path, seed=SEED):
    """What Sparkle's sign_update does to a feed (common_cli/Signing.swift,
    signAppcast; --disable-signing-warning)."""
    content = pathlib.Path(path).read_bytes()
    signature = base64.b64encode(ed25519.sign(seed, content)).decode()
    trailer = f"<!-- sparkle-signatures:\nedSignature: {signature}\nlength: {len(content)}\n-->\n"
    pathlib.Path(path).write_bytes(content + trailer.encode())


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.c = config()
        self.app = self.dir / "Pluma.app"
        self.info = {
            "CFBundleIdentifier": self.c.bundle_id,
            "CFBundleName": self.c.app_name,
            "CFBundleDisplayName": self.c.app_name,
            "CFBundleShortVersionString": "13.4.0",
            "CFBundleVersion": f"{release.UPSTREAM_BUILD}.{BUILD}",
            "CFBundleURLTypes": [{"CFBundleURLSchemes": [self.c.scheme]}],
            "SUFeedURL": f"{self.c.site}/dl/macos/versions.xml",
            "SUPublicEDKey": PUBLIC,
            "TelegramDisableUpdateChannel": True,
            "SOURCE": "STABLE",
            "LSMinimumSystemVersion": "10.13",
        }
        self.share = {
            "CFBundleIdentifier": f"{self.c.bundle_id}.TelegramShare",
            "CFBundleVersion": f"{release.UPSTREAM_BUILD}.{BUILD}",
        }
        self.write_app()

    def write_app(self, app=None):
        app = app or self.app
        (app / "Contents" / "Resources").mkdir(parents=True, exist_ok=True)
        (app / release.SHARE / "Contents").mkdir(parents=True, exist_ok=True)
        (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(self.info))
        (app / release.SHARE / "Contents" / "Info.plist").write_bytes(plistlib.dumps(self.share))

    def archive(self, name=f"Pluma-{VERSION}.zip", extra=()):
        path = self.dir / name
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("Pluma.app/Contents/Info.plist", plistlib.dumps(self.info))
            z.writestr("._Pluma.app", b"AppleDouble")
            for n in extra:
                z.writestr(n, b"x")
        return path

    def release_files(self, seed=SEED):
        """The archive, signed, and the feed, signed with seed."""
        archive = self.archive()
        signature = base64.b64encode(ed25519.sign(seed, archive.read_bytes())).decode()
        feed = self.dir / "versions.xml"
        feed.write_text(release.feed(self.app, archive, signature, self.c, NEWS, now=0), encoding="utf-8")
        sparkle_sign(feed, seed)
        return archive, feed

    # --- check ------------------------------------------------------------
    def test_check_takes_a_good_app(self):
        self.assertEqual(release.check(self.app, self.c, BUILD), VERSION)

    def test_check_refuses(self):
        cases = {
            "CFBundleIdentifier": ("ru.keepcoder.Telegram", "CFBundleIdentifier"),
            "CFBundleName": ("Telegram", "not named"),
            "CFBundleURLTypes": ([{"CFBundleURLSchemes": ["plm", "tg"]}], "schemes"),
            "SUFeedURL": ("https://mac-updates.telegram.org/updates/versions.xml", "SUFeedURL"),
            "SUPublicEDKey": ("1kFPVqhl5OcffO9FgaRP375S+5Lqr6T0mIcXla57QGA=", "SUPublicEDKey"),
            "SUPublicDSAKeyFile": ("dsa_pub.pem", "SUPublicDSAKeyFile"),
            "TelegramDisableUpdateChannel": (False, "channel"),
            "TGLoomFlavour": ("Stable", "Loom"),
            "SOURCE": ("APP_STORE", "SOURCE"),
            "LSMinimumSystemVersion": ("$(MACOSX_DEPLOYMENT_TARGET)", "LSMinimumSystemVersion"),
        }
        good = dict(self.info)
        for key, (value, message) in cases.items():
            with self.subTest(key=key):
                self.info = dict(good, **{key: value})
                self.write_app()
                with self.assertRaisesRegex(release.ReleaseError, message):
                    release.check(self.app, self.c, BUILD)
        self.info = good
        self.write_app()

    def test_check_refuses_the_rest(self):
        with self.assertRaisesRegex(release.ReleaseError, "not 13 "):
            release.check(self.app, self.c, 13)
        (self.app / "Contents" / "Resources" / "GoogleService-Info.plist").write_bytes(b"")
        with self.assertRaisesRegex(release.ReleaseError, "GoogleService"):
            release.check(self.app, self.c, BUILD)
        (self.app / "Contents" / "Resources" / "GoogleService-Info.plist").unlink()
        self.share["CFBundleVersion"] = f"{release.UPSTREAM_BUILD}.11"
        self.write_app()
        with self.assertRaisesRegex(release.ReleaseError, "share extension is"):
            release.check(self.app, self.c, BUILD)
        telegram = self.dir / "Telegram.app"
        self.write_app(telegram)
        with self.assertRaisesRegex(release.ReleaseError, "not Pluma.app"):
            release.check(telegram, self.c, BUILD)

    def test_check_needs_the_update_key(self):
        with self.assertRaisesRegex(release.ReleaseError, "PLUMA_SPARKLE_PUBLIC_KEY"):
            release.check(self.app, config(PLUMA_SPARKLE_PUBLIC_KEY=""), BUILD)

    def test_version(self):
        self.assertEqual(release.release_version(self.info), (VERSION, BUILD))
        self.assertEqual(release.release_version(dict(self.info, CFBundleVersion=f"{release.UPSTREAM_BUILD}.99999")),
                         ("13.4.0.99999", 99999))
        for short, bundle in (("13.4", None), ("13.4.0.1", None), ("13.4.0", "283641"), ("13.4.0", "283641.0"),
                              ("13.4.0", "283641.012"), ("13.4.0", "283641.100000"), ("13.4.0", "283640.12")):
            info = dict(self.info, CFBundleShortVersionString=short)
            if bundle:
                info["CFBundleVersion"] = bundle
            with self.subTest(short=short, bundle=bundle), self.assertRaises(release.ReleaseError):
                release.release_version(info)

    # --- feed and verify --------------------------------------------------
    def test_feed(self):
        archive, feed = self.release_files()
        text = feed.read_text(encoding="utf-8")
        url = f"{self.c.site}/dl/macos/{VERSION}/Pluma-{VERSION}.zip"
        self.assertIn(f'url="{url}"', text)
        self.assertIn(f'length="{archive.stat().st_size}"', text)
        self.assertIn(f'sparkle:version="{release.UPSTREAM_BUILD}.{BUILD}"', text)
        self.assertIn('sparkle:shortVersionString="13.4.0"', text)
        self.assertIn("<sparkle:minimumSystemVersion>10.13</sparkle:minimumSystemVersion>", text)
        self.assertIn("<pubDate>Thu, 01 Jan 1970 00:00:00 GMT</pubDate>", text)
        self.assertEqual(text.count("<item>"), 1)
        # What is new, by language, as the update window makes text of it.
        root = ET.fromstring(text)
        said = {d.get("{http://www.w3.org/XML/1998/namespace}lang"): html.unescape(d.text)
                for d in root.findall("./channel/item/description")}
        self.assertEqual(said, NEWS)
        self.assertNotIn("internalUrl", text)
        self.assertNotIn("dsaSignature", text)
        self.assertEqual(release.verify(self.app, archive, feed, self.c), VERSION)

    def test_notes(self):
        self.assertEqual(set(release.notes()), {"en", "ru"})
        (self.dir / "notes.en.txt").write_text("New\n", encoding="utf-8")
        (self.dir / "notes.ru.txt").write_text("\n", encoding="utf-8")
        with self.assertRaisesRegex(release.ReleaseError, "notes.ru.txt is empty"):
            release.notes(self.dir)

    def test_feed_refuses(self):
        archive = self.archive()
        signature = base64.b64encode(ed25519.sign(SEED, archive.read_bytes())).decode()
        with self.assertRaisesRegex(release.ReleaseError, "update archive of"):
            release.feed(self.app, self.archive(name="Pluma.zip"), signature, self.c, NEWS)
        # A tool's message instead of a signature is not repeated.
        with self.assertRaises(release.ReleaseError) as e:
            release.feed(self.app, archive, "ERROR! Failed to decode base64 encoded key data from: c2VjcmV0", self.c, NEWS)
        self.assertNotIn("c2VjcmV0", str(e.exception))

    def test_verify_refuses_a_feed_signed_by_another_key(self):
        archive, feed = self.release_files(seed=bytes(32))
        with self.assertRaisesRegex(release.ReleaseError, "feed's signature is not of the app's update key"):
            release.verify(self.app, archive, feed, self.c)

    def test_verify_refuses_a_changed_feed(self):
        archive, feed = self.release_files()
        data = feed.read_bytes()
        feed.write_bytes(data.replace(b"<title>Pluma</title>", b"<title>Plumb</title>"))
        with self.assertRaisesRegex(release.ReleaseError, "feed's signature is not of"):
            release.verify(self.app, archive, feed, self.c)
        unsigned = data[:data.rfind(release.SIGNATURE_PREFIX)]
        feed.write_bytes(unsigned)
        with self.assertRaisesRegex(release.ReleaseError, "not signed"):
            release.verify(self.app, archive, feed, self.c)
        feed.write_bytes(data + b"\n")
        with self.assertRaisesRegex(release.ReleaseError, "form the app reads"):
            release.verify(self.app, archive, feed, self.c)

    def test_verify_refuses_a_changed_archive(self):
        archive, feed = self.release_files()
        with zipfile.ZipFile(archive, "a") as z:
            z.writestr("Pluma.app/Contents/Resources/x", b"x")
        with self.assertRaisesRegex(release.ReleaseError, "length"):
            release.verify(self.app, archive, feed, self.c)

    def test_verify_refuses_an_archive_signed_by_another_key(self):
        archive = self.archive()
        signature = base64.b64encode(ed25519.sign(bytes(32), archive.read_bytes())).decode()
        feed = self.dir / "versions.xml"
        feed.write_text(release.feed(self.app, archive, signature, self.c, NEWS), encoding="utf-8")
        sparkle_sign(feed)
        with self.assertRaisesRegex(release.ReleaseError, "its signature in the feed is not"):
            release.verify(self.app, archive, feed, self.c)

    def test_verify_refuses_a_feed_of_another_build(self):
        archive, feed = self.release_files()
        self.info["CFBundleVersion"] = f"{release.UPSTREAM_BUILD}.{BUILD + 1}"
        self.write_app()
        with self.assertRaisesRegex(release.ReleaseError, "enclosure url"):
            release.verify(self.app, archive, feed, self.c)

    def test_archive_holds_one_app(self):
        self.assertEqual(release.archive_app(self.archive(), "Pluma")["CFBundleVersion"], self.info["CFBundleVersion"])
        with self.assertRaisesRegex(release.ReleaseError, "not Pluma.app alone"):
            release.archive_app(self.archive(extra=("Telegram.app/Contents/Info.plist",)), "Pluma")

    # --- signatures ---------------------------------------------------------
    def test_macho(self):
        files = {
            "thin": bytes.fromhex("cffaedfe0c000001"),
            "fat": bytes.fromhex("cafebabe00000002"),
            "java": bytes.fromhex("cafebabe00000041"),
            "text": b"#!/bin/sh\n",
            "empty": b"",
        }
        for name, data in files.items():
            (self.dir / name).write_bytes(data)
        os.symlink(self.dir / "thin", self.dir / "link")
        found = {p.name for p in release.macho_files(self.dir)}
        self.assertEqual(found, {"thin", "fat"})

    def test_signature_problems(self):
        good = ("Executable=/x/Pluma.app/Contents/MacOS/Telegram\nIdentifier=chat.pluma.mac\n"
                "CodeDirectory v=20500 size=1 flags=0x10000(runtime) hashes=1+7 location=embedded\n"
                "Authority=Developer ID Application: Someone (ABCDE12345)\n"
                "Authority=Developer ID Certification Authority\nAuthority=Apple Root CA\n"
                "Timestamp=Dec 9, 2026 at 10:00:00\nTeamIdentifier=ABCDE12345\n")
        self.assertEqual(release.signature_problems(good, "ABCDE12345"), [])
        adhoc = ("Executable=/x/Telegram\nCodeDirectory v=20400 size=1 flags=0x20002(adhoc,linker-signed) hashes=1\n"
                 "Signature=adhoc\nTeamIdentifier=not set\n")
        self.assertEqual(len(release.signature_problems(adhoc, "ABCDE12345")), 4)
        self.assertEqual(release.signature_problems(good, "ZZZZZ99999"), ["not signed by team ZZZZZ99999"])


if __name__ == "__main__":
    unittest.main()

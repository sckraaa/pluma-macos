"""Tests of the patch: the settings it accepts, and the whole patch on a copy
of the upstream checkout.

    python3 -I -m unittest discover -s ci -p '*_test.py'

The whole-patch tests need a telegram-macos checkout whose shared core is
already patched (ci/configure.sh does the core first): PLUMA_MACOS_UPSTREAM,
default ./upstream of this repository. They work on a copy, in the system's
temporary directory (TMPDIR), and are skipped when there is no checkout.
"""
import base64
import contextlib
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

CI = pathlib.Path(__file__).resolve().parent
REPO = CI.parent
sys.path.insert(0, str(CI))

import area_brand  # noqa: E402
import area_calls  # noqa: E402
import area_features  # noqa: E402
import area_identity  # noqa: E402
import area_visual  # noqa: E402
import patch  # noqa: E402
from plumatree import Config, PatchError, Tree, load_env  # noqa: E402

APP_ENV = REPO / "config" / "app.env"
UPSTREAM = REPO / os.environ.get("PLUMA_MACOS_UPSTREAM", "upstream")

# The settings a server build takes from the environment (area_identity).
SERVER_ENV = {"PLUMA_TEAM_ID": "ABCDE12345", "BUILD_NUMBER": "7"}
NO_SERVER_ENV = {"PLUMA_TEAM_ID": "", "BUILD_NUMBER": ""}


def app_env(**changes):
    env = load_env(APP_ENV)
    env.update(changes)
    return env


def a_key():
    """A well-formed Sparkle public key: base64 of 32 bytes."""
    return base64.b64encode(bytes(range(32))).decode()


def copy_tree(src, dst):
    # A clone on APFS costs no space; elsewhere a plain copy, links kept.
    if sys.platform == "darwin":
        subprocess.run(["cp", "-cR", str(src), str(dst)], check=True)
    else:
        shutil.copytree(src, dst, symlinks=True)


class ConfigTest(unittest.TestCase):
    def test_the_repository_config_loads(self):
        c = Config(app_env(), "dev")
        self.assertEqual(c.api_id, 10005)
        self.assertEqual(c.site_host, "pluma.chat")
        with mock.patch.dict(os.environ, NO_SERVER_ENV):
            area_identity.check_config(c)

    def test_api_hash_must_be_32_lowercase_hex_digits(self):
        for bad in ("", "d0cb02e06f5db145da6d7400b8c3aa7", "D0CB02E06F5DB145DA6D7400B8C3AA72",
                    "d0cb02e06f5db145da6d7400b8c3aa72 ", "z0cb02e06f5db145da6d7400b8c3aa72"):
            with self.subTest(api_hash=bad), self.assertRaisesRegex(PatchError, "PLUMA_API_HASH"):
                Config(app_env(PLUMA_API_HASH=bad), "dev")

    def test_telegrams_api_hash_is_refused(self):
        c = Config(app_env(PLUMA_API_HASH=area_identity.TELEGRAM_API_HASH), "dev")
        with mock.patch.dict(os.environ, NO_SERVER_ENV), self.assertRaisesRegex(PatchError, "PLUMA_API_HASH"):
            area_identity.check_config(c)

    def test_site_must_be_https_and_a_host(self):
        for bad in ("http://pluma.chat", "pluma.chat", "https://pluma.chat/dl", "https://Pluma.chat",
                    "https://pluma.chat:8443", ""):
            with self.subTest(site=bad), self.assertRaisesRegex(PatchError, "PLUMA_SITE"):
                Config(app_env(PLUMA_SITE=bad), "dev")
        self.assertEqual(Config(app_env(PLUMA_SITE="https://pluma.chat/"), "dev").site, "https://pluma.chat")

    def test_api_id_must_be_a_number(self):
        with self.assertRaisesRegex(PatchError, "config/app.env"):
            Config(app_env(PLUMA_API_ID="ten"), "dev")

    def test_a_missing_setting_is_refused(self):
        for key in ("PLUMA_BUNDLE_ID", "PLUMA_API_HASH", "PLUMA_SITE", "PLUMA_SPARKLE_PUBLIC_KEY"):
            env = app_env()
            del env[key]
            with self.subTest(key=key), self.assertRaisesRegex(PatchError, key):
                Config(env, "dev")

    def test_telegrams_identity_is_refused(self):
        cases = ((dict(PLUMA_BUNDLE_ID="ru.keepcoder.Telegram"), "PLUMA_BUNDLE_ID"),
                 (dict(PLUMA_URL_SCHEME="tg"), "PLUMA_URL_SCHEME"),
                 (dict(PLUMA_API_ID="9"), "PLUMA_API_ID"))
        for changes, setting in cases:
            c = Config(app_env(**changes), "dev")
            with self.subTest(**changes), mock.patch.dict(os.environ, NO_SERVER_ENV), \
                    self.assertRaisesRegex(PatchError, setting):
                area_identity.check_config(c)

    def test_a_server_build_needs_the_update_key(self):
        c = Config(app_env(PLUMA_SPARKLE_PUBLIC_KEY=""), "server")
        with mock.patch.dict(os.environ, SERVER_ENV), self.assertRaisesRegex(PatchError, "PLUMA_SPARKLE_PUBLIC_KEY"):
            area_identity.check_config(c)

    def test_the_update_key_must_be_plumas_and_well_formed(self):
        for bad in (area_identity.TELEGRAM_ED_KEY, "not base64!", base64.b64encode(bytes(31)).decode()):
            c = Config(app_env(PLUMA_SPARKLE_PUBLIC_KEY=bad), "server")
            with self.subTest(key=bad), mock.patch.dict(os.environ, SERVER_ENV), \
                    self.assertRaisesRegex(PatchError, "PLUMA_SPARKLE_PUBLIC_KEY"):
                area_identity.check_config(c)

    def test_a_server_build_with_its_settings_is_accepted(self):
        c = Config(app_env(PLUMA_SPARKLE_PUBLIC_KEY=a_key()), "server")
        with mock.patch.dict(os.environ, SERVER_ENV):
            area_identity.check_config(c)
        for missing in SERVER_ENV:
            with self.subTest(missing=missing), mock.patch.dict(os.environ, {**SERVER_ENV, missing: ""}), \
                    self.assertRaisesRegex(PatchError, missing):
                area_identity.check_config(c)

    def test_a_development_build_needs_no_update_key(self):
        c = Config(app_env(PLUMA_SPARKLE_PUBLIC_KEY=""), "dev")
        with mock.patch.dict(os.environ, NO_SERVER_ENV):
            area_identity.check_config(c)
            self.assertEqual(area_identity.sparkle_public_key(c), "")


@unittest.skipUnless((UPSTREAM / "Telegram-Mac.xcworkspace").is_dir(),
                     f"no telegram-macos checkout at {UPSTREAM} (PLUMA_MACOS_UPSTREAM)")
class WholePatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = mock.patch.dict(os.environ, NO_SERVER_ENV)
        cls.env.start()
        cls.work = tempfile.mkdtemp(prefix="pluma-macos-patch-")
        cls.source = pathlib.Path(cls.work) / "upstream"
        try:
            copy_tree(UPSTREAM, cls.source)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = patch.main(["--source", str(cls.source), "--app", str(APP_ENV), "--target", "dev"])
            if rc != 0:
                raise AssertionError(f"the whole patch failed: {err.getvalue()}")
        except BaseException:
            cls.tearDownClass()
            raise
        cls.c = Config(load_env(APP_ENV), "dev")
        cls.tree = Tree(cls.source)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)
        cls.env.stop()

    @contextlib.contextmanager
    def undone(self, rel):
        """The file as it is now comes back after the block."""
        path = self.tree.path(rel).resolve()
        saved = path.read_bytes()
        try:
            yield
        finally:
            path.write_bytes(saved)

    def test_the_patched_tree_verifies(self):
        patch.verify(self.tree, self.c)

    def test_a_second_patch_is_refused(self):
        rel = patch.ACCOUNT_MANAGER
        before = self.tree.path(rel).read_bytes()
        with self.assertRaisesRegex(PatchError, "upstream changed it"):
            patch.patch(self.tree, self.c)
        self.assertEqual(self.tree.path(rel).read_bytes(), before)

    def test_undoing_an_edit_fails_verify(self):
        areas = (
            (area_identity, area_identity.edits(self.c)),
            (area_brand, area_brand.edits(self.c)),
            (area_features, area_features.edits(self.c)),
            (area_visual, area_visual._all_edits()),
            (area_calls, area_calls.EDITS),
        )
        for area, edits in areas:
            # Edits that remove text leave nothing to find; the rest is sampled
            # across the module: first, middle, last.
            undoable = [e for e in edits if e[2] and e[2] != e[1]]
            self.assertTrue(undoable, area.__name__)
            sample = {0: None, len(undoable) // 2: None, len(undoable) - 1: None}
            for i in sample:
                rel, old, new, _ = undoable[i]
                with self.subTest(area=area.__name__, edit=i, file=rel), self.undone(rel):
                    text = self.tree.read(rel)
                    self.assertIn(new, text)
                    self.tree.write(rel, text.replace(new, old, 1))
                    with self.assertRaises(PatchError):
                        area.verify(self.tree, self.c)

    def test_a_missing_pluma_string_fails_verify(self):
        rel = "Telegram-Mac/en.lproj/Localizable.strings"
        cases = ((area_features, '"Pluma.MentionAll.Title" = '), (area_calls, '"Pluma.GroupCall.EncryptionFailed" = '))
        for area, entry in cases:
            with self.subTest(area=area.__name__), self.undone(rel):
                path = self.tree.path(rel).resolve()
                data = path.read_bytes()
                text = data[2:].decode("utf-16-le")
                line = next(s for s in text.splitlines(keepends=True) if s.startswith(entry))
                path.write_bytes(data[:2] + text.replace(line, "", 1).encode("utf-16-le"))
                with self.assertRaises(PatchError):
                    area.verify(self.tree, self.c)

    def test_stale_generated_strings_fail_verify(self):
        rel = "packages/TelegramCallsCore/Sources/TelegramCallsCore/Strings+TelegramCallsCore.swift"
        with self.undone(rel):
            text = self.tree.read(rel)
            line = next(s for s in text.splitlines(keepends=True) if "groupCallEncryptionFailed" in s)
            self.tree.write(rel, text.replace(line, "", 1))
            with self.assertRaisesRegex(PatchError, "tools/l10n gen --check"):
                patch.verify(self.tree, self.c)

    def test_a_server_build_without_the_update_key_is_refused_before_any_edit(self):
        with tempfile.TemporaryDirectory() as d:
            env = pathlib.Path(d) / "app.env"
            env.write_text("".join(f"{k}={v}\n" for k, v in app_env(PLUMA_SPARKLE_PUBLIC_KEY="").items()),
                           encoding="utf-8")
            rel = patch.ACCOUNT_MANAGER
            before = self.tree.path(rel).read_bytes()
            err = io.StringIO()
            with mock.patch.dict(os.environ, SERVER_ENV), contextlib.redirect_stderr(err):
                rc = patch.main(["--source", str(self.source), "--app", str(env), "--target", "server"])
            self.assertEqual(rc, 1)
            self.assertIn("PLUMA_SPARKLE_PUBLIC_KEY", err.getvalue())
            self.assertEqual(self.tree.path(rel).read_bytes(), before)


if __name__ == "__main__":
    unittest.main()

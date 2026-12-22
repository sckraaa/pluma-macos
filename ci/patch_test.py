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
import area_music  # noqa: E402
import area_music_core  # noqa: E402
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

    def test_music(self):
        # The repository's setting: declared to the development server only.
        self.assertEqual(load_env(APP_ENV)["PLUMA_MUSIC"], "dev")
        self.assertEqual(Config(app_env(), "dev").music_version, 1)
        self.assertEqual(Config(app_env(), "server").music_version, 0)
        self.assertEqual(Config(app_env(PLUMA_MUSIC="release"), "server").music_version, 1)
        for value in ("", "1", "off"):
            with self.subTest(value=value), self.assertRaisesRegex(PatchError, "PLUMA_MUSIC"):
                Config(app_env(PLUMA_MUSIC=value), "dev")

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
            (area_music, area_music.edits.EDITS + area_music.edits.CORE_EDITS),
            (area_music_core, area_music_core.edits(self.c)),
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



class MusicTest(unittest.TestCase):
    KEYS = {"android": "PlumaMusicTitle", "ios": "Pluma.Music.Title", "macos": "Pluma.Music.Title",
            "tdesktop": "lng_pluma_music_title", "webk": "Pluma.Music.Title"}
    STRINGS = '"Common.OK" = "OK";\n'
    MANIFEST = ('let package = Package(\n    name: "PlumaMusicUI",\n    products: [\n'
                '        .library(name: "PlumaMusicUI", targets: ["PlumaMusicUI"]),\n    ]\n)\n')

    def tree(self, root):
        (root / "Telegram-Mac.xcworkspace").mkdir(parents=True)
        project = "// !$*UTF8*$!\n" + "".join(f"\t\t/* before */\n{anchor}\t\t/* after */\n"
                                                for anchor, _ in area_music.PROJECT_EDITS)
        (root / area_music.PROJECT).parent.mkdir(parents=True)
        (root / area_music.PROJECT).write_text(project)
        (root / area_music.STRINGS).parent.mkdir(parents=True)
        (root / area_music.STRINGS).write_bytes(b"\xff\xfe" + self.STRINGS.encode("utf-16-le"))
        texts = {}
        for rel, old, _, count in area_music.edits.EDITS + area_music.edits.CORE_EDITS:
            texts[rel] = texts.get(rel, "") + (old + "\n") * count
        for rel, text in texts.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        for _, target in area_music.PARTS:
            (root / target).mkdir(parents=True, exist_ok=True)
        return Tree(root)

    def catalog(self, root, files, entries=()):
        """A catalog of its own in root/music, which the patch then takes."""
        base = root / "music"
        for rel, text in files.items():
            (base / "macos" / rel).parent.mkdir(parents=True, exist_ok=True)
            (base / "macos" / rel).write_text(text)
        for part, _ in area_music.PARTS:
            (base / part).mkdir(parents=True, exist_ok=True)
            (base / part / f"Pluma-{part}.swift").write_text("")
        (base / "strings.json").write_text(__import__("json").dumps({"strings": list(entries)}))
        return mock.patch.object(area_music.music_catalog, "CATALOG", base)

    def strings(self, tree):
        return tree.path(area_music.STRINGS).read_bytes()[2:].decode("utf-16-le")

    def test_repository_catalog(self):
        with tempfile.TemporaryDirectory() as d:
            tree = self.tree(pathlib.Path(d))
            with self.assertRaisesRegex(PatchError, "not the file of music/macos"):
                area_music.verify(tree, None)
            area_music.patch(tree, None)
            area_music.verify(tree, None)
            for rel in ("Package.swift", "Sources/PlumaMusicUI/PlumaMusic.swift"):
                self.assertEqual(tree.read(f"packages/PlumaMusicUI/{rel}"), (REPO / "music/macos" / rel).read_text())
            project = tree.read(area_music.PROJECT)
            self.assertIn("\t\t\t\tF8E0981226904E24BA172FF8 /* NewsUI */,\n"
                          "\t\t\t\t504C554D414D555349430002 /* PlumaMusicUI */,\n\t\t/* after */\n", project)
            self.assertIn("504C554D414D555349430002 /* PlumaMusicUI */ = {isa = PBXFileReference; lastKnownFileType = folder; "
                          "name = PlumaMusicUI; path = packages/PlumaMusicUI; sourceTree = \"<group>\"; };\n", project)
            strings = self.strings(tree)
            self.assertTrue(strings.startswith(self.STRINGS + '\n// pluma: the Music section (ADR 0077 of the server).\n'))
            self.assertIn('"Pluma.Music.Title" = "Music";\n', strings)
            self.assertIn('"Pluma.Music.RadioSource" = "Radio data: %@";\n', strings)
            for part, target in area_music.PARTS:
                for path in (REPO / "music" / part).iterdir():
                    self.assertEqual(tree.read(f"{target}/{path.name}"), path.read_text())
            # What tools/l10n generates for the package is checked as the catalog is.
            generated = tree.path("packages/PlumaMusicUI/Sources/PlumaMusicUI/Strings+PlumaMusicUI.swift")
            generated.write_text('let a = "https://example.org"\n')
            with self.assertRaisesRegex(PatchError, "Strings\\+PlumaMusicUI.swift:1: 'https://example.org'"):
                area_music.verify(tree, None)
            generated.unlink()
            tree.path("packages/PlumaMusicUI/Sources/PlumaMusicUI/Other.swift").write_text("")
            with self.assertRaisesRegex(PatchError, "Other.swift: not a file of music/macos"):
                area_music.verify(tree, None)
            with self.assertRaisesRegex(PatchError, "already there"):
                area_music.patch(tree, None)

    def test_strings(self):
        entries = [{"keys": self.KEYS, "text": {"en": 'The "Music"', "ru": "Музыка"}}]
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            tree = self.tree(root / "tree")
            with self.catalog(root, {"Package.swift": self.MANIFEST, "Sources/PlumaMusicUI/A.swift": ""}, entries):
                area_music.patch(tree, None)
                area_music.verify(tree, None)
                self.assertEqual(self.strings(tree), self.STRINGS + "\n// pluma: the Music section (ADR 0077 of the server).\n"
                                                                    '"Pluma.Music.Title" = "The \\"Music\\"";\n'
                                                                    '"Pluma.Music.RadioSource" = "Radio data: %@";\n')

    def test_foreign_address(self):
        cases = (('let cover = URL(string: "https://i.ytimg.com/vi/x/hq.jpg")\n', "https://i.ytimg.com"),
                 ('let host = "music.youtube.com"\n', "music.youtube.com"),
                 ('let address = "2001:db8::1"\n', "2001:db8::1"))
        for text, what in cases:
            with self.subTest(what=what), tempfile.TemporaryDirectory() as d:
                root = pathlib.Path(d)
                with self.catalog(root, {"Package.swift": self.MANIFEST, "Sources/PlumaMusicUI/A.swift": text}):
                    with self.assertRaisesRegex(PatchError, "music/macos/Sources/PlumaMusicUI/A.swift:1: "
                                                            f"'{__import__('re').escape(what)}' is not an address of Pluma"):
                        area_music.patch(self.tree(root / "tree"), None)

    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            with self.catalog(root, {"Package.swift": self.MANIFEST.replace("PlumaMusicUI", "Other")}):
                with self.assertRaisesRegex(PatchError, "not the package PlumaMusicUI"):
                    area_music.patch(self.tree(root / "tree"), None)

    def test_undone_edit(self):
        with tempfile.TemporaryDirectory() as d:
            tree = self.tree(pathlib.Path(d))
            area_music.patch(tree, None)
            for rel, old, new, _ in area_music.edits.EDITS + area_music.edits.CORE_EDITS:
                with self.subTest(file=rel, edit=new.strip()[:60]):
                    text = tree.read(rel)
                    tree.write(rel, text.replace(new, old, 1))
                    with self.assertRaisesRegex(PatchError, "an edit of the Music section is not there"):
                        area_music.verify(tree, None)
                    tree.write(rel, text)

    def test_a_core_with_the_requests(self):
        with tempfile.TemporaryDirectory() as d:
            tree = self.tree(pathlib.Path(d))
            tree.path(area_music.edits.CORE_REQUESTS).write_text("")
            with self.assertRaisesRegex(PatchError, "remove music/macos-core"):
                area_music.patch(tree, None)

    def test_project(self):
        with tempfile.TemporaryDirectory() as d:
            tree = self.tree(pathlib.Path(d))
            area_music.patch(tree, None)
            project = tree.read(area_music.PROJECT)
            tree.write(area_music.PROJECT, project.replace("\t\t\t\t504C554D414D555349430003 /* PlumaMusicUI */,\n", ""))
            with self.assertRaisesRegex(PatchError, "504C554D414D555349430003 /\\* PlumaMusicUI \\*/,' is not there once"):
                area_music.verify(tree, None)
        with tempfile.TemporaryDirectory() as d:
            tree = self.tree(pathlib.Path(d))
            tree.write(area_music.PROJECT, tree.read(area_music.PROJECT) + "\t\t504C554D414D555349430001 /* taken */\n")
            with self.assertRaisesRegex(PatchError, "1 occurrences of '504C554D414D555349430001'"):
                area_music.patch(tree, None)



class MusicCoreTest(unittest.TestCase):
    """The capabilities in the params and the section's messages, on the
    files of the edits alone."""

    LAB_TEXT = "let a = NetworkInitializationArguments(networkEngineFactory: LabOfflineEngineFactory(engines: engines))\n"

    def tree(self, root, c):
        (root / "Telegram-Mac.xcworkspace").mkdir(parents=True)
        texts = {}
        for rel, old, _, count in area_music_core.edits(c):
            texts[rel] = texts.get(rel, "") + old * count
        for rel in (area_music_core.APP_DELEGATE, area_music_core.SHARE_CONTROLLER):
            texts[rel] += "        let a = NetworkInitializationArguments(apiId: 1, appData: appData, )\n"
        texts[area_music_core.LAB] = self.LAB_TEXT
        texts[area_music_core.CORE_SCHEME] = area_music_core.music_schema.with_own("a#00000001 = A;\n\n---functions---\n\nb#00000002 = A;")
        texts[area_music_core.CORE_MEDIA] = ""
        texts["packages/Other/Sources/Other/A.swift"] = "let a = 1\n"
        for rel, text in texts.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        return Tree(root)

    @contextlib.contextmanager
    def patched(self, target="server", **changes):
        c = Config(app_env(**changes), target)
        with tempfile.TemporaryDirectory() as d:
            tree = self.tree(pathlib.Path(d), c)
            area_music_core.patch(tree, c)
            area_music_core.verify(tree, c)
            yield tree, c

    def test_music_is_declared_only_where_it_can_be_shown(self):
        with self.patched() as (tree, c):
            config = tree.read(area_music_core.API_CONFIG)
            self.assertIn('        return ["pluma_cdn": 1]\n', config)
            self.assertNotIn("pluma_music", config)
            tree.write(area_music_core.API_CONFIG, config + '// "pluma_music"\n')
            with self.assertRaisesRegex(PatchError, "declared by a build that cannot show"):
                area_music_core.verify(tree, c)
        for target, changes in (("dev", {}), ("server", {"PLUMA_MUSIC": "release"})):
            with self.subTest(target=target), self.patched(target, **changes) as (tree, c):
                self.assertIn('        return ["pluma_cdn": 1, "pluma_music": 1]\n', tree.read(area_music_core.API_CONFIG))

    def test_both_processes_send_the_params_at_once(self):
        with self.patched() as (tree, c):
            for rel in (area_music_core.APP_DELEGATE, area_music_core.SHARE_CONTROLLER):
                text = tree.read(rel)
                self.assertLess(text.index(".single(ApiEnvironment.plumaParams)"), text.index("putNext(ApiEnvironment.appData)"))
                for damaged in (text.replace("appData: appData, ", "appData: .single(nil), "),
                                text + "let b = NetworkInitializationArguments()\n"):
                    tree.write(rel, damaged)
                    with self.assertRaisesRegex(PatchError, "a process may connect without the params"):
                        area_music_core.verify(tree, c)
                    tree.write(rel, text)
            other = "packages/Other/Sources/Other/A.swift"
            tree.write(other, "let a = NetworkInitializationArguments()\n")
            with self.assertRaisesRegex(PatchError, "another place connects"):
                area_music_core.verify(tree, c)
            tree.write(other, "")
            tree.write(area_music_core.LAB, self.LAB_TEXT.replace("LabOfflineEngineFactory", "RustNetworkEngineFactory"))
            with self.assertRaisesRegex(PatchError, "the lab's network is not the offline one"):
                area_music_core.verify(tree, c)

    def test_an_older_core_is_refused(self):
        with self.patched() as (tree, c):
            line = area_music_core.music_schema.own()[1][0]
            tree.write(area_music_core.CORE_SCHEME, tree.read(area_music_core.CORE_SCHEME).replace(line + "\n", ""))
            for run in (area_music_core.patch, area_music_core.verify):
                with self.assertRaisesRegex(PatchError, "PLUMA_IOS_REF"):
                    run(tree, c)

if __name__ == "__main__":
    unittest.main()

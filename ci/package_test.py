"""Tests of ci/package.sh update: the update archive and the feed of a
made-up app, signed by a stand-in for Sparkle's sign_update that does what
sign_update does (sign_update/main.swift, common_cli/Signing.swift of the
Sparkle upstream embeds), with a throwaway key; codesign and xcrun are
stand-ins that take everything.

    python3 -I -m unittest discover -s ci -p '*_test.py'

They need macOS's ditto and are skipped without it.
"""
import base64
import os
import pathlib
import plistlib
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

CI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CI))

import ed25519  # noqa: E402
import release  # noqa: E402
from plumatree import Config, load_env  # noqa: E402

SEED = bytes(range(7, 39))
KEY = base64.b64encode(SEED).decode()

SIGN_UPDATE = textwrap.dedent(f"""\
    #!/usr/bin/env python3
    # sign_update [-p] [--disable-signing-warning] --ed-key-file - FILE
    import base64, sys
    sys.path.insert(0, {str(CI)!r})
    import ed25519
    args = sys.argv[1:]
    path = args[-1]
    assert args[args.index("--ed-key-file") + 1] == "-"
    line = sys.stdin.readline().rstrip("\\n")
    try:
        seed = base64.b64decode(line, validate=True)
        assert len(seed) == 32
    except Exception:
        print("ERROR! Failed to decode base64 encoded key data from: " + line)
        sys.exit(1)
    data = open(path, "rb").read()
    if path.endswith(".xml"):
        assert "--disable-signing-warning" in args
        signature = base64.b64encode(ed25519.sign(seed, data)).decode()
        open(path, "wb").write(data + (
            "<!-- sparkle-signatures:\\nedSignature: %s\\nlength: %d\\n-->\\n" % (signature, len(data))).encode())
    else:
        assert "-p" in args
        print(base64.b64encode(ed25519.sign(seed, data)).decode())
    """)


@unittest.skipUnless(shutil.which("ditto"), "needs macOS's ditto")
class PackageUpdate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        c = Config(load_env(CI.parent / "config" / "app.env"), "server")
        self.app = self.dir / f"{c.app_name}.app"
        info = {
            "CFBundleIdentifier": c.bundle_id,
            "CFBundleShortVersionString": "13.4.0",
            "CFBundleVersion": f"{release.UPSTREAM_BUILD}.12",
            "SUPublicEDKey": base64.b64encode(ed25519.public_key(SEED)).decode(),
            "LSMinimumSystemVersion": "10.13",
        }
        (self.app / "Contents" / "MacOS").mkdir(parents=True)
        (self.app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(info))
        (self.app / "Contents" / "MacOS" / "Telegram").write_bytes(b"\0" * 4096)
        self.kit = self.dir / "kit"
        bin_dir = self.kit / "bin"
        bin_dir.mkdir(parents=True)
        (bin_dir / "sign_update").write_text(SIGN_UPDATE)
        tools = self.dir / "tools"
        tools.mkdir()
        for tool in ("codesign", "xcrun"):
            (tools / tool).write_text("#!/bin/sh\nexit 0\n")
        for p in (bin_dir / "sign_update", tools / "codesign", tools / "xcrun"):
            p.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}", PLUMA_SPARKLE_PRIVATE_KEY=KEY)
        self.out = self.dir / "out"
        self.version = "13.4.0.00012"
        self.name = c.app_name

    def package(self):
        return subprocess.run([str(CI / "package.sh"), "update", str(self.app), str(self.out), str(self.kit)],
                              env=self.env, capture_output=True, text=True)

    def test_update(self):
        run = self.package()
        self.assertEqual(run.returncode, 0, run.stderr)
        archive = self.out / f"{self.name}-{self.version}.zip"
        feed = self.out / "versions.xml"
        for f in (archive, feed):
            self.assertTrue(f.is_file())
            self.assertTrue((self.out / f"{f.name}.sha256").is_file())
        self.assertIn(b"<!-- sparkle-signatures:\nedSignature: ", feed.read_bytes())
        c = Config(load_env(CI.parent / "config" / "app.env"), "server")
        self.assertEqual(release.verify(self.app, archive, feed, c), self.version)
        self.assertNotIn(KEY, run.stdout + run.stderr)

    def test_another_key_is_refused(self):
        self.env["PLUMA_SPARKLE_PRIVATE_KEY"] = base64.b64encode(bytes(32)).decode()
        run = self.package()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("not of the app's update key", run.stderr)

    def test_a_bad_key_is_not_printed(self):
        self.env["PLUMA_SPARKLE_PRIVATE_KEY"] = "not-a-key-c2VjcmV0"
        run = self.package()
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("c2VjcmV0", run.stdout + run.stderr)

    def test_no_key(self):
        del self.env["PLUMA_SPARKLE_PRIVATE_KEY"]
        run = self.package()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("PLUMA_SPARKLE_PRIVATE_KEY is not set", run.stderr)


if __name__ == "__main__":
    unittest.main()

"""The checkout being patched and the configuration of the build."""
import pathlib
import re

import music_schema


class PatchError(Exception):
    pass


class Tree:
    def __init__(self, root):
        self.root = pathlib.Path(root)
        if not (self.root / "Telegram-Mac.xcworkspace").is_dir():
            raise PatchError(f"{root}: not a telegram-macos checkout")

    def path(self, rel):
        return self.root / rel

    def exists(self, rel):
        return (self.root / rel).exists()

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def write(self, rel, text):
        # Writes through a symbolic link, as the build reads the file it names.
        (self.root / rel).resolve().write_bytes(text.encode("utf-8"))

    def count(self, rel, s):
        return self.read(rel).count(s)

    def expect(self, rel, s, count=1):
        found = self.count(rel, s)
        if found != count:
            raise PatchError(f"{rel}: {found} occurrences of {s!r}, expected {count}; upstream changed it")

    def replace(self, rel, old, new, count=1):
        text = self.read(rel)
        found = text.count(old)
        if found != count:
            raise PatchError(f"{rel}: {found} occurrences of {old!r}, expected {count}; upstream changed it")
        self.write(rel, text.replace(old, new))

    def remove(self, rel):
        p = self.root / rel
        if not p.exists():
            raise PatchError(f"{rel}: not there; upstream changed it")
        p.unlink()


def load_env(path):
    values = {}
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", key):
            raise PatchError(f"{path}:{n}: not KEY=value")
        values[key] = value
    return values


class Config:
    def __init__(self, app, target):
        try:
            self.bundle_id = app["PLUMA_BUNDLE_ID"]
            self.app_name = app["PLUMA_APP_NAME"]
            self.scheme = app["PLUMA_URL_SCHEME"]
            self.api_id = int(app["PLUMA_API_ID"])
            self.api_hash = app["PLUMA_API_HASH"]
            self.site = app["PLUMA_SITE"].rstrip("/")
            # Empty in development builds; area_identity checks it.
            self.sparkle_public_key = app["PLUMA_SPARKLE_PUBLIC_KEY"]
            music = app["PLUMA_MUSIC"]
        except (KeyError, ValueError) as e:
            raise PatchError(f"config/app.env: {e}") from None
        if not re.fullmatch(r"[0-9a-f]{32}", self.api_hash):
            raise PatchError("config/app.env: PLUMA_API_HASH is not 32 hex digits")
        if not re.fullmatch(r"https://[a-z0-9.-]+", self.site):
            raise PatchError("config/app.env: PLUMA_SITE is not https://<host>")
        self.site_host = self.site[len("https://"):]
        self.target = target
        # The Music capability (task 143 of the server repository): the version
        # of pluma_music the app declares, 0 for none. "dev" until the app shows
        # the section's messages: a build for a real server does not declare it.
        if music not in ("dev", "release"):
            raise PatchError(f"config/app.env: PLUMA_MUSIC {music!r}: \"dev\" (only builds for the development server) or \"release\"")
        try:
            version = music_schema.own()[0]
        except music_schema.SchemaError as e:
            raise PatchError(str(e)) from None
        self.music_version = version if music == "release" or target == "dev" else 0

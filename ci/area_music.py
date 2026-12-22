"""Pluma's edits of the app: the Music section (task 128 of the server
repository, ADR 0077 sections 10 and 11).

- Its screens are the Swift package of music/macos (ci/music.py checks it),
  which goes to packages/PlumaMusicUI as it is and is linked to the Telegram
  target the way upstream links NewsUI: a folder reference in the Packages
  group, the product among the target's package dependencies and in its
  Frameworks phase. The app's build compiles it, so a file of the catalog that
  does not compile fails the build of CI. tools/l10n finds the package by its
  Package.swift, as it finds every package.
- What has to be inside a module of upstream's is in music/macos-<part>, whose
  files go beside that module's own (PARTS): the queue of the section in the
  app's player, and the declarations of the functions its Loom documents call.
- The edits that let them in, put the section's tab in the place of News and
  show its queue in the player's bar are in ci/area_music_edits.py.
- Its texts are keys of music/strings.json, the table of the five clients,
  which go into the English strings; the server's language pack has the other
  languages (pkg/langpack own.json and patchkeys.json, macos).
- ci/music.py keeps any address but Pluma's out of the files and the texts;
  verify checks them in the tree again, the generated strings included.
"""
from plumatree import PatchError

import area_music_edits as edits
import music as music_catalog

PACKAGE = "PlumaMusicUI"
MUSIC_DIR = f"packages/{PACKAGE}"
PROJECT = "Telegram.xcodeproj/project.pbxproj"
STRINGS = "Telegram-Mac/en.lproj/Localizable.strings"
# A Loom document has Swift's comments and strings, interpolation included; the
# strings of a JSON fixture are read by the same rules.
READERS = {".swift": "swift", ".loom": "swift", ".json": "swift"}
# The directories of music/ whose files join a module of upstream's or of the
# core, and where they go.
PARTS = (
    ("macos-player", "packages/AudioPlayerCore/Sources/AudioPlayerCore"),
    ("macos-player-tests", "packages/AudioPlayerCore/Tests/AudioPlayerCoreTests"),
    ("macos-loom", "packages/LoomTelegram/Sources/LoomTelegram"),
    ("macos-core", edits.CORE_REQUESTS.rpartition("/")[0]),
)
BUNDLED = ("en",)
# A text with a parameter, which the table has no form for; the server's language
# pack has it in every language (pkg/langpack own.json).
PARAMETER_STRINGS = (("Pluma.Music.RadioSource", {"en": "Radio data: %@"}),)
STRINGS_HEAD = "// pluma: the Music section (ADR 0077 of the server).\n"
# What tools/l10n writes into the package once its code reads a string.
GENERATED_STRINGS = f"Sources/{PACKAGE}/Strings+{PACKAGE}.swift"
_UTF16_BOM = b"\xff\xfe"

# The objects of the project that link the package, Pluma's own identifiers
# ("PLUMAMUSIC" in hex): the build file of the Frameworks phase, the folder
# reference and the product dependency.
BUILD_FILE_ID = "504C554D414D555349430001"
FOLDER_ID = "504C554D414D555349430002"
PRODUCT_ID = "504C554D414D555349430003"

# Each after NewsUI's own line: the build file, the folder, the target's
# Frameworks phase, the Packages group, the target's package dependencies, the
# product. (anchor, what follows it)
PROJECT_EDITS = (
    ("\t\tCDD79D2994CF4729A411C9B0 /* NewsUI in Frameworks */ = {isa = PBXBuildFile; "
     "productRef = 0CE0935947C44FDC8D1C5C6D /* NewsUI */; };\n",
     f"\t\t{BUILD_FILE_ID} /* {PACKAGE} in Frameworks */ = {{isa = PBXBuildFile; "
     f"productRef = {PRODUCT_ID} /* {PACKAGE} */; }};\n"),
    ("\t\tF8E0981226904E24BA172FF8 /* NewsUI */ = {isa = PBXFileReference; lastKnownFileType = folder; "
     "name = NewsUI; path = packages/NewsUI; sourceTree = \"<group>\"; };\n",
     f"\t\t{FOLDER_ID} /* {PACKAGE} */ = {{isa = PBXFileReference; lastKnownFileType = folder; "
     f"name = {PACKAGE}; path = {MUSIC_DIR}; sourceTree = \"<group>\"; }};\n"),
    ("\t\t\t\tCDD79D2994CF4729A411C9B0 /* NewsUI in Frameworks */,\n",
     f"\t\t\t\t{BUILD_FILE_ID} /* {PACKAGE} in Frameworks */,\n"),
    ("\t\t\t\tF8E0981226904E24BA172FF8 /* NewsUI */,\n",
     f"\t\t\t\t{FOLDER_ID} /* {PACKAGE} */,\n"),
    ("\t\t\t\t0CE0935947C44FDC8D1C5C6D /* NewsUI */,\n",
     f"\t\t\t\t{PRODUCT_ID} /* {PACKAGE} */,\n"),
    ("\t\t0CE0935947C44FDC8D1C5C6D /* NewsUI */ = {\n\t\t\tisa = XCSwiftPackageProductDependency;\n"
     "\t\t\tproductName = NewsUI;\n\t\t};\n",
     f"\t\t{PRODUCT_ID} /* {PACKAGE} */ = {{\n\t\t\tisa = XCSwiftPackageProductDependency;\n"
     f"\t\t\tproductName = {PACKAGE};\n\t\t}};\n"),
)


def sources():
    """The package and the app's strings, checked (ci/music.py)."""
    try:
        files = music_catalog.catalog_files("macos", READERS)
        entries = music_catalog.strings("macos", BUNDLED) + list(PARAMETER_STRINGS)
    except music_catalog.CatalogError as e:
        raise PatchError(str(e)) from None
    manifest = dict(files).get("Package.swift", "")
    if manifest.count(f'\n    name: "{PACKAGE}",\n') != 1 or f'.library(name: "{PACKAGE}", targets: ["{PACKAGE}"])' not in manifest:
        raise PatchError(f"music/macos/Package.swift: not the package {PACKAGE} with its library")
    return files, entries


def parts():
    """[(path in the tree, text)] of the files of PARTS, checked."""
    files = []
    for part, target in PARTS:
        try:
            files += [(f"{target}/{rel}", text) for rel, text in music_catalog.catalog_files(part, READERS)]
        except music_catalog.CatalogError as e:
            raise PatchError(str(e)) from None
    return files


def strings_entry(key, english):
    escaped = english.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{key}" = "{escaped}";\n'


def _read_utf16(tree, rel):
    data = tree.path(rel).read_bytes()
    if not data.startswith(_UTF16_BOM):
        raise PatchError(f"{rel}: not UTF-16 with a byte order mark; upstream changed it")
    return data[len(_UTF16_BOM):].decode("utf-16-le")


def _write_utf16(tree, rel, text):
    tree.path(rel).resolve().write_bytes(_UTF16_BOM + text.encode("utf-16-le"))


def patch(tree, c):
    files, entries = sources()
    base = tree.path(MUSIC_DIR)
    if base.exists():
        raise PatchError(f"{MUSIC_DIR}: already there; upstream has a package of that name")
    for rel, text in files:
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    if tree.exists(edits.CORE_REQUESTS):
        raise PatchError(f"{edits.CORE_REQUESTS}: the core patch of PLUMA_IOS_REF has the section's requests now; "
                         "remove music/macos-core and CORE_EDITS (ci/area_music_edits.py)")
    for rel, text in parts():
        if tree.exists(rel):
            raise PatchError(f"{rel}: already there; upstream has a file of that name")
        tree.path(rel).write_bytes(text.encode("utf-8"))
    for rel, old, new, count in edits.EDITS + edits.CORE_EDITS:
        tree.replace(rel, old, new, count)
    for object_id in (BUILD_FILE_ID, FOLDER_ID, PRODUCT_ID):
        tree.expect(PROJECT, object_id, 0)
    for anchor, added in PROJECT_EDITS:
        tree.replace(PROJECT, anchor, anchor + added, 1)
    if entries:
        strings = _read_utf16(tree, STRINGS)
        for key, _ in entries:
            if f'"{key}" = ' in strings:
                raise PatchError(f"{STRINGS}: {key} is already there; upstream changed it")
        if not strings.endswith("\n"):
            raise PatchError(f"{STRINGS}: does not end with a line; upstream changed it")
        _write_utf16(tree, STRINGS, strings + "\n" + STRINGS_HEAD
                     + "".join(strings_entry(key, text["en"]) for key, text in entries))


def verify(tree, c):
    files, entries = sources()
    base = tree.path(MUSIC_DIR)
    for rel, text in files:
        if not (base / rel).is_file() or (base / rel).read_text(encoding="utf-8") != text:
            raise PatchError(f"{MUSIC_DIR}/{rel}: not the file of music/macos")
    for rel, text in parts():
        if not tree.exists(rel) or tree.read(rel) != text:
            raise PatchError(f"{rel}: not the file of music/")
    for rel, old, new, count in edits.EDITS + edits.CORE_EDITS:
        found = tree.read(rel)
        if found.count(new) != count or (old not in new and old in found):
            raise PatchError(f"{rel}: an edit of the Music section is not there ({new.strip().splitlines()[-1][:80]!r})")
    # Besides the catalog's files, the package holds only the strings
    # tools/l10n generates for it; all of them are checked as the catalog is.
    keys = music_catalog.table_keys()
    catalog = {rel for rel, _ in files}
    for path in sorted(base.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(base).as_posix()
        if rel not in catalog and rel != GENERATED_STRINGS:
            raise PatchError(f"{MUSIC_DIR}/{rel}: not a file of music/macos")
        try:
            music_catalog.check_file(f"{MUSIC_DIR}/{rel}", path.read_text(encoding="utf-8"),
                                     music_catalog.reader_of(rel, READERS), keys)
        except music_catalog.CatalogError as e:
            raise PatchError(str(e)) from None
    project = tree.read(PROJECT)
    for anchor, added in PROJECT_EDITS:
        if project.count(anchor + added) != 1:
            raise PatchError(f"{PROJECT}: {added.strip().splitlines()[0]!r} is not there once")
    # Each object is defined once and named where it is used: the build file
    # in the Frameworks phase, the folder in the group, the product by the
    # build file and among the target's dependencies.
    for object_id, count in ((BUILD_FILE_ID, 2), (FOLDER_ID, 2), (PRODUCT_ID, 3)):
        if project.count(object_id) != count:
            raise PatchError(f"{PROJECT}: {object_id} is named {project.count(object_id)} times, expected {count}")
    strings = _read_utf16(tree, STRINGS)
    for key, text in entries:
        if strings.count(f'"{key}" = ') != 1 or strings_entry(key, text["en"]) not in strings:
            raise PatchError(f"{STRINGS}: {key} is not there once in English")

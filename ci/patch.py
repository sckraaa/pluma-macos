#!/usr/bin/env python3
"""Patches a telegram-macos checkout for Pluma.

Every edit names the upstream text it replaces and how often it occurs; a
changed upstream stops the build. The shared core is patched before, by
pluma-ios's patch in its core mode (ci/configure.sh); the edits here are the
app's, by area, each in its own module (README, Patch).
"""
import argparse
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from plumatree import Config, PatchError, Tree, load_env  # noqa: E402
import area_identity  # noqa: E402
import area_brand  # noqa: E402
import area_features  # noqa: E402
import area_visual  # noqa: E402
import area_calls  # noqa: E402
import area_music  # noqa: E402
import area_music_core  # noqa: E402

# The order matters only where two areas touch one file: each module's edits
# expect the text the modules before it left.
AREAS = (area_identity, area_brand, area_features, area_visual, area_calls, area_music, area_music_core)


# --- The core --------------------------------------------------------------
# The app waits for the queue of the account records when it quits
# (Telegram-Mac/app/AppDelegate.swift:2170). The public core keeps that queue
# private to its file.
ACCOUNT_MANAGER = "submodules/telegram-ios/submodules/TelegramCore/Sources/AccountManager/AccountManagerImpl.swift"
CORE_EDITS = (
    (ACCOUNT_MANAGER, "private let sharedQueue = Queue()\n", "private let accountManagerQueue = Queue()\n", 1),
    (ACCOUNT_MANAGER, "queue = sharedQueue\n", "queue = accountManagerQueue\n", 2),
    (ACCOUNT_MANAGER,
     "public final class AccountManager<Types: AccountManagerTypes> {\n",
     "public final class AccountManager<Types: AccountManagerTypes> {\n"
     "    public static var sharedQueue: Queue {\n"
     "        return accountManagerQueue\n"
     "    }\n"
     "    \n", 1),
)


# --- Build fixes -------------------------------------------------------------
# An expression the compiler of a CI runner cannot type-check within its time
# limit: the same arithmetic in steps of a declared type.
NEURAL_ACTIVITY = "packages/NeuralActivityUI/Sources/NeuralActivityUI/ChatNeuralActivityView.swift"
BUILD_EDITS = (
    (NEURAL_ACTIVITY,
     "                strand.velocity -= offset * (well / pow(distance * distance + soft * soft, 1.5) * (1 - grip) * dt)\n",
     "                let pull: Float = well / pow(distance * distance + soft * soft, 1.5) * (1 - grip) * dt\n"
     "                strand.velocity -= offset * pull\n", 1),
)


# --- Strings ----------------------------------------------------------------
# Swift reads a string through the accessors of the generated
# Strings+<Target>.swift and a Loom document through the generated key list;
# both come from upstream's own generator (AGENTS.md "Strings",
# docs/swift/LocalizationArchitecture.md), which also refuses an unknown key
# or accessor. It runs once, after every area's keys and references are in;
# -B and not -I, as the tool imports its sibling modules. verify runs its
# check, which upstream's CI runs too (stale or missing output fails).
def l10n(tree, *args):
    run = subprocess.run([sys.executable, "-B", "-E", "-s", "tools/l10n", "gen", *args], cwd=tree.root,
                         capture_output=True, text=True)
    if run.returncode != 0:
        raise PatchError(f"tools/l10n gen {' '.join(args)} failed:\n{run.stdout}{run.stderr}")


def patch(tree, c):
    # A wrong or missing setting stops the build before the tree is touched.
    area_identity.check_config(c)
    for rel, old, new, count in CORE_EDITS + BUILD_EDITS:
        tree.replace(rel, old, new, count)
    for area in AREAS:
        area.patch(tree, c)
    l10n(tree)


def verify(tree, c):
    for area in AREAS:
        area.verify(tree, c)
    l10n(tree, "--check")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True, help="the telegram-macos checkout")
    ap.add_argument("--app", required=True, help="config/app.env")
    ap.add_argument("--target", choices=("dev", "server"), default="dev")
    a = ap.parse_args(argv)
    try:
        c = Config(load_env(a.app), a.target)
        tree = Tree(a.source)
        patch(tree, c)
        verify(tree, c)
    except PatchError as e:
        print(f"patch: {e}", file=sys.stderr)
        return 1
    print(f"patch: {c.bundle_id} \"{c.app_name}\", api_id {c.api_id}, {c.target} build")
    return 0


if __name__ == "__main__":
    sys.exit(main())

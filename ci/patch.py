#!/usr/bin/env python3
"""Patches a telegram-macos checkout for Pluma.

Every edit names the upstream text it replaces and how often it occurs; a
changed upstream stops the build.
"""
import argparse
import pathlib
import sys


class PatchError(Exception):
    pass


class Tree:
    def __init__(self, root):
        self.root = pathlib.Path(root)
        if not (self.root / "Telegram-Mac.xcworkspace").is_dir():
            raise PatchError(f"{root}: not a telegram-macos checkout")

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def replace(self, rel, old, new, count=1):
        text = self.read(rel)
        found = text.count(old)
        if found != count:
            raise PatchError(f"{rel}: {found} occurrences of {old!r}, expected {count}; upstream changed it")
        (self.root / rel).write_bytes(text.replace(old, new).encode("utf-8"))


# --- The core --------------------------------------------------------------
# The app waits for the queue of the account records when it quits
# (Telegram-Mac/app/AppDelegate.swift:2170). The public core the app pins keeps
# that queue private to its file.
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


# --- The app -----------------------------------------------------------------
# An expression the compiler of a CI runner cannot type-check within its time
# limit: the same arithmetic in steps of a declared type.
NEURAL_ACTIVITY = "packages/NeuralActivityUI/Sources/NeuralActivityUI/ChatNeuralActivityView.swift"
APP_EDITS = (
    (NEURAL_ACTIVITY,
     "                strand.velocity -= offset * (well / pow(distance * distance + soft * soft, 1.5) * (1 - grip) * dt)\n",
     "                let pull: Float = well / pow(distance * distance + soft * soft, 1.5) * (1 - grip) * dt\n"
     "                strand.velocity -= offset * pull\n", 1),
)


def patch(tree):
    for rel, old, new, count in CORE_EDITS + APP_EDITS:
        tree.replace(rel, old, new, count)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True, help="the telegram-macos checkout")
    a = ap.parse_args()
    try:
        patch(Tree(a.source))
    except PatchError as e:
        print(f"patch: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

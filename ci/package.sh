#!/usr/bin/env bash
# Packages a release of the app (README, Releases):
#
#   package.sh dmg APP DMG
#       The disk image of a first install: the app, a link to /Applications
#       and the background of brand/dmg, the icons where the background
#       expects them (ci/dmg-settings.py), as Pluma Desktop's DMG
#       (its ci/make-dmg.sh). dmgbuild writes the window's .DS_Store itself,
#       without Finder, so it works on a runner with no one at the screen;
#       it and the packages it needs are pinned in ci/dmg-requirements.txt
#       and installed with their hashes into a throwaway venv. The image is
#       then mounted and checked: the app's signature as it went in, and the
#       link. ci/sign.sh makes it, of the signed app, and signs it.
#       PLUMA_DMGBUILD names a dmgbuild to run instead.
#
#   package.sh update APP OUT KIT
#       The update of installed apps, of the notarized and stapled APP: OUT
#       gets <name>-<version>.zip, the archive Sparkle installs (ditto, as
#       the updater unpacks it: AppUpdateViewController.swift 703-706), and
#       versions.xml, the feed of the release (ci/release.py feed), each
#       signed with Pluma's update key by Sparkle's sign_update of KIT
#       (build.sh release's signing kit): the archive's signature goes into
#       the feed, the feed's at its end. ci/release.py verify then checks
#       both against the key the app carries, as the app will. Each file
#       with its SHA-256.
#       Environment: PLUMA_SPARKLE_PRIVATE_KEY, the private half of the
#       update key, base64 of its 32-byte seed (the secret of the release
#       environment). sign_update reads it on its standard input
#       (--ed-key-file -), never from the command line or a file.
set -euo pipefail
cd "$(dirname "$0")/.."
usage="usage: package.sh dmg APP DMG | update APP OUT KIT"
# shellcheck source=../config/app.env
. ./config/app.env

case ${1:-} in
dmg)
	[ $# = 3 ] || { echo "$usage" >&2; exit 2; }
	app=$2 dmg=$3
	if [ "$(basename "$app")" != "$PLUMA_APP_NAME.app" ] || [ ! -d "$app" ]; then
		echo "package: $app is not a $PLUMA_APP_NAME.app" >&2
		exit 1
	fi
	work=$(mktemp -d)
	mnt=$work/mnt
	mounted=
	cleanup() {
		if [ -n "$mounted" ]; then
			hdiutil detach "$mnt" -force >/dev/null 2>&1 || true
		fi
		rm -rf "$work"
	}
	trap cleanup EXIT
	dmgbuild=${PLUMA_DMGBUILD:-}
	if [ -z "$dmgbuild" ]; then
		python3 -I -m venv "$work/venv"
		"$work/venv/bin/pip" install --quiet --disable-pip-version-check --require-hashes \
			--only-binary=:all: --no-deps -r ci/dmg-requirements.txt
		dmgbuild=$work/venv/bin/dmgbuild
	fi
	# The volume name is the app's, never the version: it names the window.
	"$dmgbuild" -s ci/dmg-settings.py -D app="$app" -D background="$PWD/brand/dmg/background.png" \
		"$PLUMA_APP_NAME" "$dmg"
	mkdir "$mnt"
	hdiutil attach -readonly -nobrowse -noautoopen -mountpoint "$mnt" "$dmg" >/dev/null
	mounted=1
	codesign --verify --deep --strict "$mnt/$PLUMA_APP_NAME.app"
	if [ "$(readlink "$mnt/Applications")" != /Applications ]; then
		echo "package: $dmg has no link to /Applications" >&2
		exit 1
	fi
	hdiutil detach "$mnt" >/dev/null
	mounted=
	echo "package: $dmg ($(du -h "$dmg" | awk '{print $1}'))"
	;;
update)
	[ $# = 4 ] || { echo "$usage" >&2; exit 2; }
	app=$2 out=$3 kit=$4
	sign_update=$kit/bin/sign_update
	if [ -z "${PLUMA_SPARKLE_PRIVATE_KEY:-}" ]; then
		echo "package: PLUMA_SPARKLE_PRIVATE_KEY is not set (README, Signing)" >&2
		exit 1
	fi
	if [ "$(basename "$app")" != "$PLUMA_APP_NAME.app" ] || [ ! -d "$app" ] || [ ! -x "$sign_update" ]; then
		echo "package: $app is not a $PLUMA_APP_NAME.app or $kit has no bin/sign_update" >&2
		exit 1
	fi
	# Only a notarized app goes to installed apps: Gatekeeper checks the
	# update as it checks a download.
	codesign --verify --deep --strict "$app"
	xcrun stapler validate "$app"
	read -r version _ < <(python3 -I ci/release.py version "$app")
	zip=$PLUMA_APP_NAME-$version.zip
	mkdir -p "$out"
	rm -f "$out/$zip" "$out/versions.xml"
	ditto -c -k --keepParent "$app" "$out/$zip"
	# sign_update writes its errors on its standard output, and one of them
	# repeats the key it was given: its output is kept to itself, and
	# ci/release.py names no value it refuses.
	if ! signature=$(printf '%s\n' "$PLUMA_SPARKLE_PRIVATE_KEY" | "$sign_update" -p --ed-key-file - "$out/$zip"); then
		echo "package: sign_update could not sign $zip (is PLUMA_SPARKLE_PRIVATE_KEY base64 of a 32-byte seed?)" >&2
		exit 1
	fi
	python3 -I ci/release.py feed --app "$app" --archive "$out/$zip" --signature "$signature" --out "$out/versions.xml"
	# A feed is signed in place: its signature goes at its end, in the form
	# the app reads (SignedUpdateFeed.content). No warning comment: the feed
	# stays the bytes ci/release.py wrote.
	if ! printf '%s\n' "$PLUMA_SPARKLE_PRIVATE_KEY" |
		"$sign_update" -p --disable-signing-warning --ed-key-file - "$out/versions.xml" >/dev/null; then
		echo "package: sign_update could not sign versions.xml" >&2
		exit 1
	fi
	python3 -I ci/release.py verify --app "$app" --archive "$out/$zip" --feed "$out/versions.xml"
	(cd "$out" && for f in "$zip" versions.xml; do shasum -a 256 "$f" >"$f.sha256"; done)
	echo "package: $out/$zip and $out/versions.xml, signed"
	;;
*)
	echo "$usage" >&2
	exit 2
	;;
esac

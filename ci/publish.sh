#!/usr/bin/env bash
# Hands a release of the app to the releases service of the server, which
# serves it on the site and to the updater of installed apps (task 054 and
# ADR 0035 of the server repository; README, Releases):
#
#   publish.sh DIR
#
# DIR holds what the release job made: <name>.app (signed, notarized,
# stapled), <name>-<version>.dmg (ci/sign.sh, ci/notarize.sh), and
# <name>-<version>.zip and versions.xml (ci/package.sh update). The release
# is platform macos, version <version> ("13.4.0.00012", ci/release.py), build
# the BUILD_NUMBER the app was patched with. Its files, by the protocol of
# Pluma Desktop's ci/publish.sh (POST /dl/upload with the upload token, one
# part of a multipart form per file, named by its kind and processor):
#   installer.universal  the DMG, which the site's download button and
#                        /dl/macos/latest give;
#   update.universal     the archive Sparkle installs; the feed's enclosure
#                        names it at <site>/dl/macos/<version>/<name>;
#   feed                 versions.xml, the signed feed, which the server
#                        serves at /dl/macos/versions.xml while the release
#                        is current. It also says what is new (release/,
#                        README, Release notes), which the site gets as text.
# Before the upload the files are checked once more: the DMG and the app
# notarized, the archive and the feed signed by the key the app carries.
#
# Environment:
#   BUILD_NUMBER           the number the build was patched with (the run
#                          number of the macos workflow);
#   RELEASES_UPLOAD_TOKEN  the releases service's upload token
#                          (teamgramd/deploy/releases/put-token.sh of the
#                          server repository sets it).
# The site is config/app.env's PLUMA_SITE, the one the app's feed is on.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=../config/app.env
. ./config/app.env
dir=${1:?usage: publish.sh DIR}
build=${BUILD_NUMBER:?publish: BUILD_NUMBER is not set}
: "${RELEASES_UPLOAD_TOKEN:?publish: RELEASES_UPLOAD_TOKEN is not set}"
if [[ ! "$PLUMA_SITE" =~ ^https://[a-z0-9.-]+$ ]]; then
	echo "publish: PLUMA_SITE is not the site's https:// address" >&2
	exit 1
fi
app=$dir/$PLUMA_APP_NAME.app
read -r version app_build < <(python3 -I ci/release.py version "$app")
if [ "$app_build" != "$((10#$build))" ]; then
	echo "publish: the app is build $app_build, BUILD_NUMBER $build" >&2
	exit 1
fi
dmg=$dir/$PLUMA_APP_NAME-$version.dmg
zip=$dir/$PLUMA_APP_NAME-$version.zip
feed=$dir/versions.xml
for f in "$dmg" "$zip" "$feed" release/notes.en.txt release/notes.ru.txt; do
	[ -s "$f" ] || { echo "publish: $f is missing or empty" >&2; exit 1; }
done
# Notarized and stapled, or the site would offer what Gatekeeper refuses.
codesign --verify --strict "$dmg"
xcrun stapler validate "$dmg"
codesign --verify --deep --strict "$app"
xcrun stapler validate "$app"
python3 -I ci/release.py verify --app "$app" --archive "$zip" --feed "$feed"

work=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/pluma-publish.XXXXXX")
trap 'rm -rf "$work"' EXIT
# The token goes in a header file, not on the command line.
umask 077
printf 'Authorization: Bearer %s\n' "$RELEASES_UPLOAD_TOKEN" >"$work/auth"
status=$(curl -sS --retry 3 --retry-all-errors --max-time 1800 -o "$work/answer" -w '%{http_code}' \
	-H @"$work/auth" \
	-F "platform=macos" -F "version=$version" -F "build=$app_build" \
	-F "notes_en=<release/notes.en.txt" -F "notes_ru=<release/notes.ru.txt" \
	-F "installer.universal=@$dmg;filename=$(basename "$dmg")" \
	-F "update.universal=@$zip;filename=$(basename "$zip")" \
	-F "feed=@$feed;filename=versions.xml" \
	"$PLUMA_SITE/dl/upload")
case $status in
200) echo "publish: $PLUMA_APP_NAME $version (build $app_build) for macos is on the site" ;;
409) echo "publish: build $app_build for macos is published already" ;;
*)
	echo "publish: HTTP $status: $(head -c 500 "$work/answer")" >&2
	exit 1
	;;
esac

#!/usr/bin/env bash
# Signs a release of the app with Pluma's Developer ID and puts it into
# Pluma's DMG, signed too (README, Signing):
#
#   sign.sh ZIP KIT OUT
#
# ZIP is build.sh release's <name>-<version>-unsigned.zip, KIT its
# signing-kit.tar.gz. OUT gets the signed <name>.app and
# <name>-<version>.dmg; ci/notarize.sh has Apple notarize them next.
#
# The app is signed inside out, each piece with the hardened runtime and a
# secure timestamp, never with --deep (which would give every nested piece
# the entitlements of the app):
#   1. what Sparkle carries (Versions/B/Autoupdate and Updater.app, which
#      upstream's buildbox/embed-sparkle2.sh requires) and the update helper
#      in Contents/Helpers (TelegramUpdateDelta, the "Embed Update Helper"
#      phase of the project);
#   2. upstream's buildbox/xpc-services.py sign-appstore: the frameworks and
#      libraries of the app, of its extension and of its XPC services, then
#      each XPC service with its own sandbox entitlements (the mode's name
#      is upstream's; what it does is not specific to the App Store);
#   3. the share extension with TelegramShare.entitlements;
#   4. the app with Telegram-Mac.entitlements (ci/area_identity.py writes
#      both: no sandbox for the app, no restricted entitlements, the App
#      Group of the signing team).
# Then the signature is checked: codesign --verify --deep --strict,
# xpc-services.py verify, and ci/release.py signatures, which looks at
# every Mach-O file of the app (team, Developer ID, hardened runtime,
# timestamp) and at the entitlements of the app and the extension.
# Gatekeeper's own check (spctl) needs Apple's ticket: ci/notarize.sh runs
# it.
#
# From the environment:
#   PLUMA_DEVELOPER_ID_P12       the Developer ID Application certificate and
#                                its key, a PKCS#12 file
#   PLUMA_DEVELOPER_ID_PASSWORD  its password
# It runs on a GitHub runner only: codesign finds an identity only in a
# keychain on the user's search list, and the script puts its own there,
# which on a Mac of a person would change their keychains.
set -euo pipefail
cd "$(dirname "$0")/.."
usage="usage: sign.sh ZIP KIT OUT"
[ $# = 3 ] || { echo "$usage" >&2; exit 2; }
input=$1 kit_archive=$2 out=$3
if [ "${GITHUB_ACTIONS:-}" != true ]; then
	echo "sign: runs on a GitHub runner only (it changes the keychain search list)" >&2
	exit 2
fi
for v in PLUMA_DEVELOPER_ID_P12 PLUMA_DEVELOPER_ID_PASSWORD; do
	if [ -z "${!v:-}" ]; then
		echo "sign: $v is not set (README, Signing)" >&2
		exit 1
	fi
done
# shellcheck source=../config/app.env
. ./config/app.env

work=$(mktemp -d)
keychain=$work/signing.keychain-db
cleanup() {
	if [ -e "$keychain" ]; then
		security delete-keychain "$keychain" 2>/dev/null || true
	fi
	rm -rf "$work"
}
trap cleanup EXIT

ditto -x -k "$input" "$work/app"
tar -xzf "$kit_archive" -C "$work"
kit=$work/signing-kit
app=$work/app/$PLUMA_APP_NAME.app
if [ ! -d "$app" ] || [ ! -f "$kit/xpc-services.py" ]; then
	echo "sign: no $PLUMA_APP_NAME.app in $input or no signing kit in $kit_archive" >&2
	exit 1
fi
read -r version _ < <(python3 -I ci/release.py version "$app")

# A keychain of its own holds the identity, on the search list, and codesign
# may use its key without asking.
password=$(openssl rand -hex 16)
security create-keychain -p "$password" "$keychain"
security set-keychain-settings -lut 3600 "$keychain"
security unlock-keychain -p "$password" "$keychain"
security import "$PLUMA_DEVELOPER_ID_P12" -k "$keychain" -P "$PLUMA_DEVELOPER_ID_PASSWORD" -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k "$password" "$keychain" >/dev/null
security list-keychains -d user -s "$keychain" login.keychain-db
found=$(security find-identity -v -p codesigning "$keychain" | grep -m 1 '"Developer ID Application: ' || true)
identity=$(awk '{print $2}' <<<"$found")
team=$(sed -nE 's/.*"Developer ID Application: .*\(([A-Z0-9]{10})\)"$/\1/p' <<<"$found")
if [ -z "$identity" ] || [ -z "$team" ]; then
	echo "sign: PLUMA_DEVELOPER_ID_P12 holds no valid Developer ID Application identity" >&2
	exit 1
fi
# The App Group the app keeps its data in is prefixed by the team that
# signs it (ci/area_identity.py, PLUMA_TEAM_ID): another team's signature
# would leave the app without its container.
# plutil splits a key path at its dots: those of the key are escaped.
group=$(plutil -extract 'com\.apple\.security\.application-groups.0' raw -o - "$kit/Telegram-Mac/Telegram-Mac.entitlements")
if [ "${group%%.*}" != "$team" ]; then
	echo "sign: the certificate is team $team's, the app's App Group $group another team's (PLUMA_TEAM_ID)" >&2
	exit 1
fi

sign() { # sign [codesign options] PATH
	codesign --force --timestamp --options runtime --keychain "$keychain" --sign "$identity" "$@"
}

sparkle=$app/Contents/Frameworks/Sparkle.framework/Versions/B
for f in "$sparkle/Autoupdate" "$sparkle/Updater.app"; do
	if [ ! -e "$f" ]; then
		echo "sign: $f is missing" >&2
		exit 1
	fi
	sign "$f"
done
shopt -s nullglob
for f in "$app"/Contents/Helpers/*; do
	sign "$f"
done
python3 -I "$kit/xpc-services.py" sign-appstore "$app" "$kit" --identity "$identity" --keychain "$keychain"
appexes=("$app"/Contents/PlugIns/*.appex)
if [ "${#appexes[@]}" != 1 ] || [ "$(basename "${appexes[0]}")" != TelegramShare.appex ]; then
	echo "sign: the app's extensions are not TelegramShare.appex alone: ${appexes[*]}" >&2
	exit 1
fi
sign --entitlements "$kit/TelegramShare/TelegramShare.entitlements" "${appexes[0]}"
sign --entitlements "$kit/Telegram-Mac/Telegram-Mac.entitlements" "$app"

codesign --verify --deep --strict --verbose=2 "$app"
python3 -I "$kit/xpc-services.py" verify "$app" "$kit"
python3 -I ci/release.py signatures "$app" --team "$team" --kit "$kit"

# The DMG holds the signed app, and is signed itself, with an identifier of
# its own.
dmg=$work/$PLUMA_APP_NAME-$version.dmg
ci/package.sh dmg "$app" "$dmg"
codesign --force --timestamp --keychain "$keychain" --sign "$identity" -i "$PLUMA_BUNDLE_ID.dmg" "$dmg"
codesign --verify --strict "$dmg"

mkdir -p "$out"
rm -rf "${out:?}/$PLUMA_APP_NAME.app"
ditto "$app" "$out/$PLUMA_APP_NAME.app"
cp "$dmg" "$out/"
echo "sign: $out/$PLUMA_APP_NAME.app and $out/$(basename "$dmg"), signed by team $team"

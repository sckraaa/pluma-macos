#!/usr/bin/env bash
# Has Apple notarize a signed release and staples the ticket (README,
# Signing):
#
#   notarize.sh DMG APP
#
# DMG and APP are ci/sign.sh's. The DMG goes to Apple once, with the app
# inside, as Pluma Desktop's does (its ci/sign-macos.sh) and upstream
# Telegram Desktop's: Apple issues tickets for the image and for the code it
# holds. The ticket is stapled to the DMG, which the site offers, and to the
# app, from which ci/package.sh update makes the update archive, so that
# Gatekeeper accepts both without asking Apple. Then Gatekeeper's own check
# (spctl) must take each as notarized Developer ID code.
#
# The script waits PLUMA_NOTARY_WAIT (default 1h) for Apple's answer. When
# Apple has not answered by then, it fails and names the submission: a new
# run of the release job signs and submits again.
#
# From the environment:
#   PLUMA_NOTARY_KEY        an App Store Connect API key, a .p8 file
#   PLUMA_NOTARY_KEY_ID     its key id
#   PLUMA_NOTARY_ISSUER_ID  its issuer id
set -euo pipefail
cd "$(dirname "$0")/.."
usage="usage: notarize.sh DMG APP"
[ $# = 2 ] || { echo "$usage" >&2; exit 2; }
dmg=$1 app=$2
for v in PLUMA_NOTARY_KEY PLUMA_NOTARY_KEY_ID PLUMA_NOTARY_ISSUER_ID; do
	if [ -z "${!v:-}" ]; then
		echo "notarize: $v is not set (README, Signing)" >&2
		exit 1
	fi
done
if [[ "$dmg" != *.dmg ]] || [ ! -f "$dmg" ] || [ ! -d "$app" ]; then
	echo "$usage" >&2
	exit 2
fi
keys=(--key "$PLUMA_NOTARY_KEY" --key-id "$PLUMA_NOTARY_KEY_ID" --issuer "$PLUMA_NOTARY_ISSUER_ID")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# notary CMD...: runs notarytool CMD; its answer goes to $work/notary.json,
# its exit code to rc. The answer is JSON on stdout, except that wait prints
# it on stderr when it stops waiting first, so both streams are kept.
notary() {
	rc=0
	xcrun notarytool "$@" "${keys[@]}" --output-format json >"$work/notary.json" 2>&1 || rc=$?
}

# field KEY: KEY of the last JSON object in the answer that has it.
field() {
	python3 -I -c '
import json, sys
for line in reversed(open(sys.argv[1]).read().splitlines()):
    try:
        answer = json.loads(line)
    except ValueError:
        continue
    if isinstance(answer, dict) and sys.argv[2] in answer:
        print(answer[sys.argv[2]])
        break
' "$work/notary.json" "$1"
}

# The id of the submission comes right after the upload: whatever happens
# while waiting, it is known.
notary submit "$dmg"
id=$(field id)
if [ -z "$id" ]; then
	echo "notarize: the upload to Apple failed (exit code $rc):" >&2
	cat "$work/notary.json" >&2
	exit 1
fi
echo "notarize: submission $id"
notary wait "$id" --timeout "${PLUMA_NOTARY_WAIT:-1h}"
notary info "$id"
status=$(field status)
case $status in
Accepted) ;;
Invalid | Rejected)
	echo "notarize: submission $id: $status; Apple's log:" >&2
	xcrun notarytool log "$id" "${keys[@]}" >&2 || true
	exit 1
	;;
*)
	echo "notarize: Apple has not answered on submission $id (${status:-no answer}); run the release job again" >&2
	exit 1
	;;
esac

xcrun stapler staple "$dmg"
xcrun stapler validate "$dmg"
xcrun stapler staple "$app"
xcrun stapler validate "$app"
codesign --verify --strict "$dmg"
codesign --verify --deep --strict "$app"
# gatekeeper SPCTL-OPTIONS... PATH: Gatekeeper takes PATH as notarized
# Developer ID code.
gatekeeper() {
	local assessment rc=0
	assessment=$(spctl --assess --verbose=4 "$@" 2>&1) || rc=$?
	echo "$assessment"
	if [ "$rc" != 0 ] || ! grep -q 'source=Notarized Developer ID' <<<"$assessment"; then
		echo "notarize: Gatekeeper does not take ${*: -1} as notarized Developer ID code" >&2
		exit 1
	fi
}
# The app as it is opened, the DMG as a download is.
gatekeeper --type execute "$app"
gatekeeper --type open --context context:primary-signature "$dmg"
echo "notarize: $dmg and $app, notarized and stapled"

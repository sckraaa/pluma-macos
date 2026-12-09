#!/usr/bin/env bash
# Builds the app: build.sh libraries   the native libraries, once;
#                 build.sh app         the Debug app for Apple silicon, unsigned,
#                                      into out/.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=${UPSTREAM_DIR:-$PWD/upstream}
out=$PWD/out
cd "$dir"
case "${1:?usage: build.sh libraries|app}" in
libraries)
	mkdir -p "$out"
	# mozjpeg and td declare a minimum CMake that CMake 4 no longer takes.
	if ! CMAKE_POLICY_VERSION_MINIMUM=3.5 bash scripts/configure_frameworks.sh >"$out/libraries.log" 2>&1; then
		grep -nE 'error:|Error |fatal' "$out/libraries.log" | tail -40 || true
		tail -80 "$out/libraries.log"
		exit 1
	fi
	grep -E '^(framework-stamp:|build-timing:)' "$out/libraries.log" || true
	;;
app)
	mkdir -p "$out"
	. buildbox/cache-paths.sh
	telegram_configure_caches "$PWD"
	if ! xcodebuild -workspace Telegram-Mac.xcworkspace -scheme Telegram -configuration Debug \
		-destination 'platform=macOS,arch=arm64' -skipPackagePluginValidation -skipMacroValidation \
		-derivedDataPath "$TELEGRAM_DERIVED_DATA_PATH" -clonedSourcePackagesDirPath "$TELEGRAM_SWIFTPM_CACHE_PATH" \
		COMPILER_INDEX_STORE_ENABLE=NO MACOSX_DEPLOYMENT_TARGET=12.0 CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=YES ARCHS=arm64 \
		build >"$out/app.log" 2>&1; then
		grep -E -A3 '(^|: )(fatal )?error: |^ld: [^w]|^Undefined symbols' "$out/app.log" | head -200 || true
		tail -20 "$out/app.log"
		exit 1
	fi
	app=$(find "$TELEGRAM_DERIVED_DATA_PATH/Build/Products/Debug" -maxdepth 1 -name '*.app' -print -quit)
	ditto -c -k --keepParent "$app" "$out/$(basename "$app" .app).zip"
	du -sh "$app"
	;;
*)
	echo "usage: build.sh libraries|app" >&2
	exit 2
	;;
esac

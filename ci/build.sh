#!/usr/bin/env bash
# Builds the app: build.sh libraries   the native libraries, once;
#                 build.sh app         the Debug app for Apple silicon, unsigned,
#                                      into out/;
#                 build.sh release     the release of a build for the server
#                                      (configure.sh server), unsigned, into
#                                      out/ (README, Releases).
set -euo pipefail
cd "$(dirname "$0")/.."
repo=$PWD
dir=${UPSTREAM_DIR:-$PWD/upstream}
out=$PWD/out
logs=$PWD/logs
cd "$dir"
case "${1:?usage: build.sh libraries|app|release}" in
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
	# shellcheck source=/dev/null # upstream's, in the fetched checkout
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
release)
	# Telegram's Stable build of the app, as upstream's own release
	# (buildbox/build-mac.sh): the Release scheme archived for Apple silicon
	# and Intel by buildbox/archive-release.sh with the STABLE condition (it
	# relinks SharedCore with its export list and checks it), the build
	# paths kept out of the binaries, the sources of Loom's tools stripped
	# and buildbox/verify-build.sh. Unlike upstream's, it takes none of
	# Telegram's update channel settings or stamps (ci/area_identity.py
	# checks this file for them), and it is not signed: ci/sign.sh signs it
	# with Pluma's Developer ID in the release job.
	#
	# out/ gets <name>-<version>-unsigned.zip, the app renamed to its name,
	# and signing-kit.tar.gz, what ci/sign.sh and ci/package.sh need of the
	# checkout: the signed entitlements (the app's and its share
	# extension's, patched; each XPC service's), upstream's
	# buildbox/xpc-services.py, and Sparkle's sign_update, built from the
	# Sparkle the app embeds. Each with its SHA-256.
	build=${BUILD_NUMBER:?build.sh release: BUILD_NUMBER is not set (the number the build was patched with)}
	# shellcheck source=../config/app.env
	. "$repo/config/app.env"
	mkdir -p "$out" "$logs"
	work=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/pluma-release.XXXXXX")
	trap 'rm -rf "$work"' EXIT
	archive=$work/Telegram.xcarchive
	# Every error of the build in one run, not those of the first module that fails.
	set -- -IDEBuildingContinueBuildingAfterErrors=YES CODE_SIGNING_ALLOWED=NO SWIFT_UPCOMING_FEATURE_CONCISE_MAGIC_FILE=YES \
		"OTHER_CFLAGS=\$(inherited) -fmacro-prefix-map=$PWD=telegrammacos -fmacro-prefix-map=$HOME=~"
	bash buildbox/archive-release.sh "$logs/release.log" STABLE "$archive" "$work/sharedcore-exports" "$@"
	sed -n '/^Build Timing Summary/,$p' "$logs/release.log" | tail -30
	mkdir "$work/verify" "$work/app"
	ditto "$archive/Products/Applications/Telegram.app" "$work/verify/Telegram.app"
	python3 -I buildbox/loom-strip-sources.py "$work/verify/Telegram.app"
	sh buildbox/verify-build.sh "$work/verify" "$PWD"
	app=$work/app/$PLUMA_APP_NAME.app
	mv "$work/verify/Telegram.app" "$app"
	version=$(python3 -I "$repo/ci/release.py" check "$app" --build "$build")

	kit=$work/signing-kit
	mkdir -p "$kit/Telegram-Mac" "$kit/TelegramShare" "$kit/bin"
	cp buildbox/xpc-services.py "$kit/"
	cp Telegram-Mac/Telegram-Mac.entitlements "$kit/Telegram-Mac/"
	cp TelegramShare/TelegramShare.entitlements "$kit/TelegramShare/"
	for service in "$app"/Contents/XPCServices/*.xpc "$app"/Contents/PlugIns/*.appex/Contents/XPCServices/*.xpc; do
		[ -e "$service" ] || continue
		name=$(basename "$service" .xpc)
		mkdir -p "$kit/Telegram-Mac/$name"
		cp "Telegram-Mac/$name/$name.entitlements" "$kit/Telegram-Mac/$name/"
	done
	if ! xcodebuild -project submodules/Sparkle/Sparkle.xcodeproj -scheme sign_update -configuration Release \
		-destination 'platform=macOS,arch=arm64' -derivedDataPath "$work/sparkle" -onlyUsePackageVersionsFromResolvedFile \
		CODE_SIGNING_ALLOWED=NO build >"$logs/sign_update.log" 2>&1; then
		grep -E -A3 '(^|: )(fatal )?error: ' "$logs/sign_update.log" | head -60 || true
		tail -20 "$logs/sign_update.log"
		exit 1
	fi
	cp "$work/sparkle/Build/Products/Release/sign_update" "$kit/bin/"

	zip=$PLUMA_APP_NAME-$version-unsigned.zip
	ditto -c -k --keepParent "$app" "$out/$zip"
	tar -C "$work" -czf "$out/signing-kit.tar.gz" signing-kit
	(cd "$out" && for f in "$zip" signing-kit.tar.gz; do shasum -a 256 "$f" >"$f.sha256"; done)
	du -sh "$app"
	echo "build: $PLUMA_APP_NAME $version, unsigned"
	;;
*)
	echo "usage: build.sh libraries|app|release" >&2
	exit 2
	;;
esac

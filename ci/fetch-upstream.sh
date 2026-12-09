#!/usr/bin/env bash
# Fetches the upstream commit upstream.env pins, with its submodules, into
# $UPSTREAM_DIR (default ./upstream): one commit of each, no history.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=../upstream.env
. ./upstream.env
dir=${UPSTREAM_DIR:-upstream}

retry() {
	local attempt
	for attempt in 1 2 3; do
		if "$@"; then
			return 0
		fi
		echo "fetch-upstream: attempt $attempt of '$*' failed" >&2
		sleep $((attempt * 15))
	done
	return 1
}

# .gitmodules names SSH addresses; every repository is public over HTTPS.
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=url.https://github.com/.insteadOf GIT_CONFIG_VALUE_0=git@github.com:
export GIT_CONFIG_KEY_1=advice.detachedHead GIT_CONFIG_VALUE_1=false

rm -rf "$dir"
git init -q "$dir"
git -C "$dir" remote add origin "$UPSTREAM_REPO"
retry git -C "$dir" fetch -q --depth 1 origin "$UPSTREAM_REF"
git -C "$dir" checkout -q FETCH_HEAD
test "$(git -C "$dir" rev-parse HEAD)" = "$UPSTREAM_REF"
git -C "$dir" submodule init -q
git -C "$dir" config submodule.submodules/telegram-ios.url "$CORE_REPO"
# The core at CORE_REF instead of the commit the app records.
git -C "$dir" update-index --cacheinfo "160000,$CORE_REF,submodules/telegram-ios"
# Dictator is an app of its own, which the messenger builds without.
git -C "$dir" config submodule.tools/agent-harness.update none
# A retry skips a submodule whose clone has the recorded commit as HEAD and an
# empty work tree; --force checks out each one anyway.
retry git -C "$dir" submodule update -q --recursive --init --force --depth 1 --jobs 4
test "$(git -C "$dir/submodules/telegram-ios" rev-parse HEAD)" = "$CORE_REF"
du -sh "$dir"

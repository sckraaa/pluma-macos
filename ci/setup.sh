#!/usr/bin/env bash
# Installs age, pinned and checked against its SHA-256, into
# ${RUNNER_TEMP:-$HOME/.local}/pluma-bin and adds it to the PATH of the next
# workflow steps: setup.sh age. The build job encrypts a build for the
# server with it (ci/encrypt.sh), the release job decrypts it. The same
# release and hash as Pluma Desktop's ci/setup.sh, for the runners' macOS
# on Apple silicon.
set -euo pipefail
tool=${1:?usage: setup.sh age}

AGE_VERSION=1.3.2

case $tool/$(uname -s)_$(uname -m) in
age/Darwin_arm64)
	url=https://github.com/FiloSottile/age/releases/download/v$AGE_VERSION/age-v$AGE_VERSION-darwin-arm64.tar.gz
	sha256=e2020b073c44f692685a24d6abc378817eb81ffaaf49fd0531ef8565f767f2f5
	member=age/age
	;;
*)
	echo "setup: no pinned $tool for $(uname -s) $(uname -m)" >&2
	exit 1
	;;
esac

bin=${RUNNER_TEMP:-$HOME/.local}/pluma-bin
mkdir -p "$bin"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
archive=$tmp/${url##*/}
curl -fsSL --retry 3 -o "$archive" "$url"
got=$(shasum -a 256 "$archive" | awk '{print $1}')
if [ "$got" != "$sha256" ]; then
	echo "setup: ${url##*/} has SHA-256 $got, expected $sha256" >&2
	exit 1
fi
tar -xzf "$archive" -C "$tmp" "$member"
install -m 0755 "$tmp/$member" "$bin/${member##*/}"
if [ -n "${GITHUB_PATH:-}" ]; then
	echo "$bin" >>"$GITHUB_PATH"
fi
echo "setup: $tool $("$bin/${member##*/}" --version | head -n 1) in $bin"

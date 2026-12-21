#!/usr/bin/env bash
# Patches $UPSTREAM_DIR (default ./upstream) for Pluma:
#   configure.sh dev     for the development server of config/dev;
#   configure.sh server  for the server the repository variables name.
# The shared core first, with pluma-ios's patch (--core) at PLUMA_IOS_REF,
# then the app with ci/patch.py.
#
# Environment for server: SERVER_IPV4, SERVER_PORT, SERVER_IPV6 (optional),
# RSA_PUBLIC_KEY (PKCS#1 PEM), EDGE_WS_URLS (optional).
set -euo pipefail
cd "$(dirname "$0")/.."
target=${1:?usage: configure.sh dev|server}
dir=${UPSTREAM_DIR:-upstream}
# shellcheck source=../upstream.env
. ./upstream.env

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

case "$target" in
dev)
	# shellcheck source=../config/dev/server.env
	. config/dev/server.env
	SERVER_IPV4=$PLUMA_SERVER_IPV4
	SERVER_PORT=$PLUMA_SERVER_PORT
	SERVER_IPV6=
	# The stand's CDN speaks plain HTTP; only a development build takes it.
	DEV_CDN_HTTP=$PLUMA_SERVER_IPV4
	cp config/dev/server_public.pem "$tmp/key.pem"
	edges=${PLUMA_EDGE_WS_URLS:-}
	;;
server)
	for v in SERVER_IPV4 SERVER_PORT RSA_PUBLIC_KEY; do
		if [ -z "${!v:-}" ]; then
			echo "configure: PLUMA_$v is not set" >&2
			exit 1
		fi
	done
	printf '%s\n' "$RSA_PUBLIC_KEY" >"$tmp/key.pem"
	edges=${EDGE_WS_URLS:-}
	;;
*)
	echo "configure: unknown target $target" >&2
	exit 1
	;;
esac

git init -q "$tmp/pluma-ios"
git -C "$tmp/pluma-ios" fetch -q --depth 1 "$PLUMA_IOS_REPO" "$PLUMA_IOS_REF"
git -C "$tmp/pluma-ios" -c advice.detachedHead=false checkout -q FETCH_HEAD
# The core mode reads the iOS app's configuration for the layer and the
# server; nothing of the iOS app's identity reaches the shared modules.
python3 -I "$tmp/pluma-ios/ci/patch.py" --core --source "$dir/submodules/telegram-ios" \
	--tgcalls "$dir/submodules/tgcalls" \
	--upstream "$tmp/pluma-ios/upstream.env" --app "$tmp/pluma-ios/config/app.env" \
	--server-ipv4 "$SERVER_IPV4" --server-port "$SERVER_PORT" --server-ipv6 "${SERVER_IPV6:-}" \
	--rsa-public-key "$tmp/key.pem" --team-id 0000000000 --dev-cdn-http "${DEV_CDN_HTTP:-}" --edge-ws-urls "$edges"
python3 -I ci/patch.py --source "$dir" --app config/app.env --target "$target"
echo "configure: $target build"

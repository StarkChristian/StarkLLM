#!/bin/bash
# starkllm-relay-update (installed by install.sh to /usr/local/sbin): puts a release of the relay next to the one in use,
# switches over and goes back to the old one if the new one does not answer within 20 seconds. As root:
#   starkllm-relay-update v2.10.0          the relay of that release of the public repository on GitHub
#   starkllm-relay-update /path/to/relay   a relay folder copied to the server (server.js, package*.json, relay-direct)
# Releases are in /opt/starkllm-relay/releases; /opt/starkllm-relay/current points to the one in use. The one in use
# and the two before it are kept. The data folder (/var/lib/starkllm-relay) is not touched.
set -euo pipefail
PREFIX="${RELAY_PREFIX:-/opt/starkllm-relay}"
SERVICE="${RELAY_SERVICE:-starkllm-relay}"
HEALTH_URL="${RELAY_HEALTH_URL:-http://127.0.0.1:8787/health}"
REPO="${RELAY_REPO:-https://github.com/StarkChristian/StarkLLM}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
NPM="${NPM:-npm}"
NODE="${NODE:-node}"
WAIT="${RELAY_WAIT:-20}"
KEEP=3
FILES=(server.js package.json package-lock.json relay-direct)

say() { echo "starkllm-relay-update: $*"; }
fail() { say "$*" >&2; exit 1; }

[ "$#" -eq 1 ] || fail "usage: starkllm-relay-update v2.10.0 | /path/to/relay"
if [ -z "${RELAY_PREFIX:-}" ] && [ "$(id -u)" != 0 ]; then fail "run it as root (sudo)"; fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/src"
if [[ "$1" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  name="$1"
  say "downloading $name"
  curl -fsSL --proto '=https' --max-time 300 -o "$work/src.tar.gz" "$REPO/archive/refs/tags/$1.tar.gz" \
    || fail "could not download $1"
  members=()
  for f in "${FILES[@]}"; do members+=("*/relay/$f"); done
  tar -xzf "$work/src.tar.gz" -C "$work/src" --strip-components=2 --wildcards "${members[@]}" \
    || fail "$1 does not contain the relay"
elif [ -d "$1" ]; then
  name="local-$(date -u +%Y%m%d-%H%M%S)-$$"
  for f in "${FILES[@]}"; do if [ -f "$1/$f" ]; then cp "$1/$f" "$work/src/"; fi; done
else
  fail "neither a release (v2.10.0) nor a folder: $1"
fi
for f in "${FILES[@]}"; do [ -f "$work/src/$f" ] || fail "$f is missing"; done

mkdir -p "$PREFIX/releases"
rel="$PREFIX/releases/$name"
old=""
[ -L "$PREFIX/current" ] && old="$(readlink -f "$PREFIX/current")"
[ "$old" = "$(readlink -f "$rel" 2>/dev/null || true)" ] && [ -n "$old" ] && { say "$name is already in use"; exit 0; }

rm -rf "$rel.new" "$rel"
mkdir "$rel.new"
cp "$work/src/"* "$rel.new/"
chmod 0755 "$rel.new/relay-direct"
(cd "$rel.new" && "$NPM" ci --omit=dev --no-audit --no-fund --ignore-scripts > /dev/null) || fail "npm ci failed"
"$NODE" --check "$rel.new/server.js" || fail "server.js does not parse"
chmod -R u=rwX,go=rX "$rel.new"
mv "$rel.new" "$rel"

point() { ln -sfn "$1" "$PREFIX/current.new" && mv -Tf "$PREFIX/current.new" "$PREFIX/current"; }
healthy() {
  local i
  for ((i = 0; i < WAIT; i++)); do
    [ "$(curl -fsS --max-time 2 "$HEALTH_URL" 2>/dev/null)" = ok ] && return 0
    sleep 1
  done
  return 1
}

point "$rel"
"$SYSTEMCTL" restart "$SERVICE"
if ! healthy; then
  if [ -n "$old" ] && [ -d "$old" ]; then
    point "$old"
    "$SYSTEMCTL" restart "$SERVICE"
    fail "$name did not answer within ${WAIT}s; back to $(basename "$old") (journalctl -u $SERVICE)"
  fi
  fail "$name did not answer within ${WAIT}s (journalctl -u $SERVICE)"
fi
say "$name is running"

# keep the one in use and the newest others, up to KEEP in all
current="$(readlink -f "$PREFIX/current")"
n=1
while IFS= read -r d; do
  [ "$(readlink -f "$d")" = "$current" ] && continue
  if [ "$n" -lt "$KEEP" ]; then n=$((n + 1)); else rm -rf "$d"; fi
done < <(ls -1dt "$PREFIX"/releases/*/ 2>/dev/null | sed 's#/$##')

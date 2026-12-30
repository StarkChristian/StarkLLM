#!/bin/bash
# The first setup of the relay on a rented server (OWNER-STEPS.md), run as root from a copy of the repository's relay
# folder:   sudo bash relay/deploy/install.sh [--stun]
# It installs the relay (through update.sh), its sandboxed service, the health check, the short journal, Caddy's
# settings and the firewall; with --stun also the STUN responder on UDP 3478 (stun-server.js), without it the responder
# is switched off if it was on. Running it again is safe: it brings every file up to date and keeps the data folder.
# A file it replaces is kept once as <file>.before-starkllm.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
relay="$(dirname "$here")"

say() { echo "install: $*"; }
fail() { say "$*" >&2; exit 1; }
keep() { if [ -f "$1" ] && [ ! -f "$1.before-starkllm" ] && ! cmp -s "$1" "$2"; then cp -p "$1" "$1.before-starkllm"; fi; }
put() { keep "$3" "$2"; install -D -m "$1" "$2" "$3"; }

stun=0
case "${1:-}" in
  --stun) stun=1 ;;
  '') ;;
  *) fail "usage: sudo bash $0 [--stun]" ;;
esac
[ "$(id -u)" = 0 ] || fail "run it as root: sudo bash $0"
for tool in node npm caddy nft curl systemctl sshd; do
  command -v "$tool" > /dev/null || fail "$tool is missing (OWNER-STEPS.md, step 3)"
done
major="$(node -p 'process.versions.node.split(".")[0]')"
[ "$major" -ge 22 ] || fail "Node.js $major is too old; 22 or newer is needed"
[ "$(command -v node)" = /usr/bin/node ] || fail "the service starts /usr/bin/node; node is at $(command -v node)"
for f in server.js package.json package-lock.json relay-direct; do
  [ -f "$relay/$f" ] || fail "$relay/$f is missing: run this from the copied relay folder"
done

# the firewall opens SSH on port 22 only: make sure SSH is not listening elsewhere, or this would lock you out
ports="$(sshd -T 2>/dev/null | awk '$1 == "port" { print $2 }' | sort -u | tr '\n' ' ')"
[ "$ports" = "22 " ] || fail "SSH listens on port(s) ${ports:-unknown}; nftables.conf opens 22 only. Change it there first."
if command -v ufw > /dev/null && ufw status 2>/dev/null | grep -q '^Status: active'; then
  fail "ufw is active; this kit brings its own firewall (nftables.conf). Turn ufw off first: ufw disable"
fi
nft -c -f "$here/nftables.conf" || fail "nftables.conf does not check out"

say "files"
put 0755 "$here/update.sh" /usr/local/sbin/starkllm-relay-update
put 0755 "$here/health-check.sh" /usr/local/sbin/starkllm-relay-health
put 0644 "$here/starkllm-relay.service" /etc/systemd/system/starkllm-relay.service
put 0644 "$here/starkllm-relay-health.service" /etc/systemd/system/starkllm-relay-health.service
put 0644 "$here/starkllm-relay-health.timer" /etc/systemd/system/starkllm-relay-health.timer
put 0644 "$here/journald-starkllm-relay.conf" /etc/systemd/journald.conf.d/starkllm-relay.conf
put 0644 "$here/Caddyfile" /etc/caddy/Caddyfile
put 0644 "$here/nftables.conf" /etc/nftables.conf

say "firewall"
nft -f /etc/nftables.conf
systemctl enable nftables > /dev/null

say "relay"
systemctl restart systemd-journald
systemctl daemon-reload
systemctl enable starkllm-relay > /dev/null
/usr/local/sbin/starkllm-relay-update "$relay"
systemctl enable --now starkllm-relay-health.timer > /dev/null

# the relay names the STUN port in its hello only while the responder runs: on, the responder starts first; off, the
# relay stops naming it first (the PCs reconnect within seconds and then use the next STUN server they know)
dropin=/etc/systemd/system/starkllm-relay.service.d/stun.conf
if [ "$stun" = 1 ]; then
  say "stun"
  put 0644 "$here/stun-server.js" /usr/local/lib/starkllm-relay/stun-server.js
  put 0644 "$here/starkllm-stun.service" /etc/systemd/system/starkllm-stun.service
  put 0644 "$here/starkllm-relay-stun.conf" "$dropin"
  systemctl daemon-reload
  systemctl enable starkllm-stun > /dev/null
  systemctl restart starkllm-stun
  systemctl restart starkllm-relay
else
  if [ -f "$dropin" ]; then
    rm -f "$dropin"
    systemctl daemon-reload
    systemctl restart starkllm-relay
  fi
  if [ -f /etc/systemd/system/starkllm-stun.service ]; then
    say "stun: switched off (run with --stun to keep it)"
    systemctl disable --now starkllm-stun > /dev/null 2>&1 || true
  fi
fi

say "caddy"
systemctl enable caddy > /dev/null
systemctl restart caddy

say "done. Check:"
/usr/local/sbin/starkllm-relay-health status || true

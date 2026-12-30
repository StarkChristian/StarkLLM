#!/bin/bash
# starkllm-relay-health (installed by install.sh to /usr/local/sbin): is the relay answering?
#   starkllm-relay-health status   shows the relay on this server and the way in through Caddy and its certificate
#   starkllm-relay-health check    run every minute by starkllm-relay-health.timer: after 3 failed checks in a row the
#                                  relay is restarted. Caddy is only reported, never restarted (each restart would ask
#                                  for a certificate again, and before the DNS change there cannot be one).
# From any other computer: curl https://relay.starkllm.com/health answers "ok".
set -u
PORT="${RELAY_PORT:-8787}"
NAME="${RELAY_NAME:-relay.starkllm.com}"
STATE="${RELAY_HEALTH_STATE:-/run/starkllm-relay-health}"
SERVICE="${RELAY_SERVICE:-starkllm-relay}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
LIMIT=3

relay_ok() { [ "$(curl -fsS --max-time 5 "http://127.0.0.1:$PORT/health" 2>/dev/null)" = ok ]; }
caddy_ok() { [ "$(curl -fsS --max-time 10 --resolve "$NAME:443:127.0.0.1" "https://$NAME/health" 2>/dev/null)" = ok ]; }

# counts failures in a row in $STATE/<part>; prints the new count
count() {
  local file="$STATE/$1" n=0
  if [ "$2" = ok ]; then rm -f "$file"; echo 0; return; fi
  [ -f "$file" ] && n="$(cat "$file")"
  case "$n" in ''|*[!0-9]*) n=0 ;; esac
  n=$((n + 1))
  echo "$n" > "$file"
  echo "$n"
}

case "${1:-status}" in
  status)
    code=0
    if relay_ok; then echo "relay on this server: ok"; else echo "relay on this server: not answering (journalctl -u $SERVICE)"; code=1; fi
    if caddy_ok; then echo "https://$NAME: ok (certificate valid)"
    else echo "https://$NAME: not answering through Caddy (before the DNS change this is expected; journalctl -u caddy)"; code=1; fi
    if "$SYSTEMCTL" is-enabled --quiet starkllm-stun 2>/dev/null; then
      if "$SYSTEMCTL" is-active --quiet starkllm-stun; then echo "stun (UDP 3478): running"
      else echo "stun (UDP 3478): not running (journalctl -u starkllm-stun)"; code=1; fi
    fi
    exit "$code"
    ;;
  check)
    mkdir -p "$STATE"
    if relay_ok; then count relay ok > /dev/null
    else
      n="$(count relay fail)"
      echo "relay did not answer ($n in a row)"
      if [ "$n" -ge "$LIMIT" ]; then
        echo "restarting $SERVICE"
        "$SYSTEMCTL" restart "$SERVICE"
        count relay ok > /dev/null
      fi
    fi
    if caddy_ok; then count caddy ok > /dev/null
    else
      n="$(count caddy fail)"
      # one line when it starts failing, then one per hour, so the journal stays short
      if [ "$n" -eq 1 ] || [ $((n % 60)) -eq 0 ]; then echo "https://$NAME does not answer through Caddy ($n checks in a row)"; fi
    fi
    exit 0
    ;;
  *)
    echo "usage: starkllm-relay-health status|check" >&2
    exit 2
    ;;
esac

#!/bin/bash
# The NAT lab for phones away from home (docs/phone-away.md, "Direct over UDP"): a PC and a phone, each in a network of
# its own behind a NAT router, and the relay and a stand-in for the public STUN server on a simulated internet (11.11.0.0/24, closed to the
# real one: all three networks are Docker "internal" networks).
#
#   ./run.sh cone         both routers keep the port (Linux MASQUERADE, like most home routers): direct over UDP expected
#   ./run.sh symmetric    the phone's router gives every destination a new port (MASQUERADE --random-fully, like many
#                         carrier NATs): punching fails, the relay must take over at once
#   ./run.sh off          as cone, but the relay's switch is off (relay-direct off): no direct way, the relay at once
#   ./run.sh both         cone and symmetric, one after the other (all: and off)
#
# Needs Docker and the repository with `npm ci` done in relay/ and desktop/ (it is mounted read-only). One container set
# at a time, each container limited to --memory 3g --cpus 2. Everything is removed at the end.
set -euo pipefail
cd "$(dirname "$0")"
SELF="$(pwd)/$(basename "$0")"
REPO=$(cd ../../.. && pwd)
P=starklab
IMG=starkllm-natlab
LIMITS=(--memory 3g --cpus 2)

if [ "${1:-cone}" = both ]; then "$SELF" cone; exec "$SELF" symmetric; fi
if [ "${1:-cone}" = all ]; then "$SELF" cone; "$SELF" symmetric; exec "$SELF" off; fi
SCEN=${1:-cone}
case "$SCEN" in cone|off) PHONE_NAT="" ;; symmetric) PHONE_NAT="--random-fully" ;; *) echo "usage: $0 cone|symmetric|off|both|all" >&2; exit 2 ;; esac

OUT=$(mktemp -d)
cleanup() {
  docker rm -f $P-relay $P-natpc $P-natphone $P-pc $P-phone >/dev/null 2>&1 || true
  docker network rm $P-inet $P-lanpc $P-lanphone >/dev/null 2>&1 || true
  [ -n "${LAB_LOGS:-}" ] && cp -r "$OUT"/. "$LAB_LOGS"/ 2>/dev/null; rm -rf "$OUT"
}
trap cleanup EXIT
cleanup; OUT=$(mktemp -d)

docker build -q -t $IMG . >/dev/null
docker network create --internal --subnet 11.11.0.0/24 $P-inet >/dev/null
docker network create --internal --subnet 10.31.1.0/24 $P-lanpc >/dev/null
docker network create --internal --subnet 10.31.2.0/24 $P-lanphone >/dev/null

box() {  # name network ip [docker options]
  local name=$1 net=$2 ip=$3; shift 3
  docker run -d --name $P-$name "${LIMITS[@]}" --cap-add NET_ADMIN --network $net --ip $ip -v "$REPO:/repo:ro" -v "$OUT:/out" \
    -e LAB_RELAY=ws://11.11.0.10:8787 -e LAB_STUN=11.11.0.10:3478 -e LAB_SCENARIO=$SCEN "$@" $IMG sleep infinity >/dev/null
}
box relay $P-inet 11.11.0.10
box natpc $P-inet 11.11.0.2 --sysctl net.ipv4.ip_forward=1
docker network connect --ip 10.31.1.2 $P-lanpc $P-natpc
box natphone $P-inet 11.11.0.3 --sysctl net.ipv4.ip_forward=1
docker network connect --ip 10.31.2.2 $P-lanphone $P-natphone
box pc $P-lanpc 10.31.1.10
box phone $P-lanphone 10.31.2.10

# the routers: source NAT to the internet side, and a firewall like a home router's: nothing comes in that was not
# asked for, neither to the network behind it nor to the router itself (a dropped packet leaves no conntrack entry, so
# an early probe of the other side does not take the port the router would use for its own probe)
nat() {
  docker exec $P-$1 sh -c "IF=\$(ip -o -4 addr | awk '/ 11\\.11\\./{print \$2}');
    iptables -t nat -A POSTROUTING -o \$IF -j MASQUERADE $2;
    iptables -A FORWARD -i \$IF -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT;
    iptables -A FORWARD -i \$IF -j DROP;
    iptables -A INPUT -i \$IF -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT;
    iptables -A INPUT -i \$IF -j DROP"
}
nat natpc ""
nat natphone "$PHONE_NAT"
docker exec $P-pc ip route replace default via 10.31.1.2
docker exec $P-phone ip route replace default via 10.31.2.2

ME="$(id -u):$(id -g)"
[ "$SCEN" = off ] && docker exec -u "$ME" $P-relay sh -c 'RELAY_DATA=/tmp/relay sh /repo/relay/relay-direct off'
docker exec -d -u "$ME" $P-relay sh -c 'cd /repo/relay && HOST=0.0.0.0 PORT=8787 RELAY_DATA=/tmp/relay node server.js > /out/relay.log 2>&1'
# the public STUN server (stun.cloudflare.com in real life) on the simulated internet
docker exec -d -u "$ME" $P-relay sh -c 'node /repo/relay/lab/nat/fake-stun.js 3478 0.0.0.0 > /out/stun.log 2>&1'
sleep 1
docker exec -d -u "$ME" $P-pc sh -c 'HOME=/tmp node /repo/relay/lab/nat/pc.js > /out/pc.log 2>&1'
for _ in $(seq 1 60); do [ -f "$OUT/pair.json" ] && break; sleep 0.5; done
[ -f "$OUT/pair.json" ] || { echo "the PC did not come up:"; cat "$OUT/pc.log" "$OUT/relay.log"; exit 1; }

echo "== scenario: $SCEN (phone's router: MASQUERADE ${PHONE_NAT:-keeps the port})"
set +e
docker exec -u "$ME" $P-phone node /repo/relay/lab/nat/phone.js | grep '^RESULT'
STATUS=${PIPESTATUS[0]}
set -e
# the routers' UDP mappings: on the cone router one public port per socket, on the symmetric one a port per destination
for r in natpc natphone; do
  echo "-- $r UDP mappings (inside -> public port, destination):"
  docker exec $P-$r conntrack -L -p udp 2>/dev/null | awk '{ for (i=1;i<=NF;i++) { if ($i ~ /^src=/ && !s) s=$i; if ($i ~ /^dst=/ && !d) d=$i; if ($i ~ /^sport=/ && !sp) sp=$i; if ($i ~ /^dport=/) dp=$i } print "   ", s, sp, "->", d, "| reply", dp; s=d=sp=dp="" }' | sort | uniq | head -8
done
grep -vE "^s*$" "$OUT/pc.log" | tail -8 || true
exit $STATUS

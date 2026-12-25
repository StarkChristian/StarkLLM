# The relay on a rented server in the EU

The kit for moving `relay.starkllm.com` from the home server (behind the Cloudflare tunnel) to a rented server in the EU
(decided 9 Dec 2026; design: `docs/design/phone-anywhere.md`, 5.2). Choosing and renting the server, the DNS change and
the move itself need the owner; nothing here is run by an agent.

Files: `starkllm-relay.service` (systemd, sandboxed), `Caddyfile` (certificate, no access log),
`journald-starkllm-relay.conf` (journal kept 7 days). `relay/deploy.test.js` checks the privacy and sandbox lines of
these files and that the relay reads the caller's address from Caddy as set here.

## What the server needs

- A small Linux server in the EU (1 vCPU, 1–2 GB memory is plenty), Debian or Ubuntu with systemd, IPv4 and IPv6.
- Node.js 22 or newer from the distribution or NodeSource at `/usr/bin/node`; Caddy 2 from its Debian package.
- Open ports: 22 (SSH, keys only), 80 (certificate), 443. Nothing else.

## Steps

1. `sudo mkdir -p /opt/starkllm-relay && sudo cp relay/server.js relay/package.json relay/package-lock.json relay/relay-direct /opt/starkllm-relay/`,
   then `cd /opt/starkllm-relay && sudo npm ci --omit=dev --no-audit --no-fund`.
2. `sudo cp relay/deploy/starkllm-relay.service /etc/systemd/system/` and
   `sudo cp relay/deploy/journald-starkllm-relay.conf /etc/systemd/journald.conf.d/starkllm-relay.conf`, then
   `sudo systemctl restart systemd-journald && sudo systemctl daemon-reload && sudo systemctl enable --now starkllm-relay`.
3. `sudo cp relay/deploy/Caddyfile /etc/caddy/Caddyfile && sudo systemctl reload caddy`.
4. Firewall, for example: `sudo ufw default deny incoming && sudo ufw allow 22,80,443/tcp && sudo ufw enable`.
5. Optional: copy `pcs.json` from the home relay's data folder to `/var/lib/starkllm-relay/` (owned by the service; stop
   the service first). Without it every PC registers its ids again by itself on its next connection, and phones notice
   nothing.
6. Check before the DNS change: `curl --resolve relay.starkllm.com:443:<server address> https://relay.starkllm.com/health`
   answers `ok`; `systemd-analyze security starkllm-relay` rates it well; `sudo RELAY_DATA=/var/lib/starkllm-relay
   /opt/starkllm-relay/relay-direct status` answers.
7. The DNS change: the record `relay.starkllm.com` points to the new server (A and AAAA). The name stays the same, so no
   phone pairs again and no app needs an update. Keep the home relay running for a day, then stop it and remove the
   tunnel's public hostname.
8. After the move: the job list in `docs/design/phone-anywhere.md` (5.5), at least a phone on mobile data and the switch
   `relay-direct off` / `on`.

## The switch for direct connections

On this server: `sudo RELAY_DATA=/var/lib/starkllm-relay /opt/starkllm-relay/relay-direct off` (or `on`, `status`).

## What is stored on the server

`/var/lib/starkllm-relay/pcs.json`: per relay id a SHA-256 of the PC's secret, the day it registered and the day it was
last seen. No address, no content. The journal holds the relay's short lines ("pc online (abcdef…)") for 7 days. Caddy
writes no access log; its certificate data stays in its own folder.

# The relay on a rented server in the EU

The kit for moving `relay.starkllm.com` from the home server (behind the Cloudflare tunnel) to a rented server in the EU
(decided 9 Dec 2026; design: `docs/design/phone-anywhere.md`, 5.2). Choosing and renting the server, the DNS change and
the move itself need the owner; nothing here is run by an agent. The owner's checklist is [OWNER-STEPS.md](OWNER-STEPS.md).

| File | Installed as | What |
|---|---|---|
| `install.sh` | (run once, and again after a change to this folder) | installs everything below; safe to repeat |
| `update.sh` | `/usr/local/sbin/starkllm-relay-update` | a new release next to the old one, back to the old one if it does not answer |
| `starkllm-relay.service` | `/etc/systemd/system/` | the relay: own throw-away user, systemd sandbox, 127.0.0.1 only, connects to nothing |
| `health-check.sh` | `/usr/local/sbin/starkllm-relay-health` | `status` for people; `check` restarts the relay after 3 failed checks in a row |
| `starkllm-relay-health.service`, `.timer` | `/etc/systemd/system/` | the check every minute |
| `Caddyfile` | `/etc/caddy/Caddyfile` | the certificate for the relay's name, only the relay's paths, no access log, no HTTP/3 |
| `nftables.conf` | `/etc/nftables.conf` | firewall: TCP 22, 80 and 443 and UDP 3478 in, nothing else; SSH and STUN limited per address |
| `stun-server.js`, `starkllm-stun.service` | `/usr/local/lib/starkllm-relay/`, `/etc/systemd/system/` | optional (`install.sh --stun`): STUN on UDP 3478, binding answers only, limited |
| `starkllm-relay-stun.conf` | `/etc/systemd/system/starkllm-relay.service.d/stun.conf` | only with `--stun`: the relay names port 3478 in its hello to the PCs |
| `journald-starkllm-relay.conf` | `/etc/systemd/journald.conf.d/starkllm-relay.conf` | the journal keeps 7 days |

`relay/deploy.test.js` checks these files against each other and against `server.js` (ports, paths, names, the sandbox,
the firewall, no access log) and runs `update.sh` with a stand-in service, including the way back to the old release.

## Addresses: what is kept, and for how long

| Where | Addresses of PCs and phones | How long |
|---|---|---|
| The relay's data file `/var/lib/starkllm-relay/pcs.json` | none (per relay id: a SHA-256 of the PC's secret, the day it registered, the day it was last seen) | an id unseen for 90 days is removed |
| The relay's memory | per address: open connections, and new ids of the last minute and of today (the limits against abuse) | until the connection ends; the counts of new ids until the end of the day (UTC); nothing after a restart |
| The relay's log (journal) | none; ids cut to 6 characters | 7 days |
| Caddy | no access log | – |
| The firewall | the SSH and STUN limits count packets per address in the kernel's memory | 1 minute |
| The STUN responder | its own limit per address (IPv6: per /64) in memory; no log | 1 minute after the last request |
| sshd's login lines (journal) | the address of each SSH login and failed attempt (needed to see and stop attacks on the server) | 7 days |

## Updating the relay

`sudo starkllm-relay-update v2.10.0` (a release of the public repository) or `sudo starkllm-relay-update /path/to/relay`
(a copied folder). The phones reconnect by themselves within seconds; no app needs an update. After a change to this
`deploy` folder itself (the service, Caddy, the firewall), copy the new `relay` folder and run `install.sh` again.

## STUN on this server (optional)

PCs and phones ask a STUN server for their public address before they try a direct UDP connection. Today the apps ask
`stun.cloudflare.com`; with `install.sh --stun` this server answers on UDP 3478 too, and the relay names that port in
its hello (`"stun": 3478`; a port only, never a host, so it can point the apps only at itself). PCs that know the field
ask this server first and Cloudflare second; older PCs ignore it. Running `install.sh` without `--stun` takes the field
away first and then stops the responder.
So that a public STUN port cannot be turned against others, it is limited three times: the firewall drops low source ports and allows 10 requests per second per address and 2000 in all, without
connection tracking so every packet meets the limit; the program answers only small, well-formed binding requests, 5 per
second per address (burst 20) and 2000 in all; an answer is at most 44 bytes.

## The switch for direct connections

On this server: `sudo RELAY_DATA=/var/lib/starkllm-relay /opt/starkllm-relay/current/relay-direct off` (or `on`, `status`).

## Taking the PCs' ids along (optional)

Without this every PC registers its ids again by itself on its next connection, and phones notice nothing. With it:

```bash
sudo systemctl stop starkllm-relay
sudo install -m 600 -o "$(stat -c %u /var/lib/private/starkllm-relay)" pcs.json /var/lib/private/starkllm-relay/pcs.json
sudo systemctl start starkllm-relay
```

`pcs.json` comes from the home relay's data folder (`~/starkllm-relay/data/`).

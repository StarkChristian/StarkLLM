# Moving the relay to a rented server: the owner's steps

About an hour, most of it waiting. Phones and PCs keep working the whole time: the name `relay.starkllm.com` stays the
same, so nobody pairs again and no app needs an update. Details and the reasons behind each file: [README.md](README.md).

**1. Rent a server.** In the EU, the smallest plan is enough (1 vCPU, 1–2 GB memory, 10 GB disk, IPv4 and IPv6), with
**Debian 13** (or 12, or Ubuntu 24.04) and your SSH key, not a password. Note its IPv4 and IPv6 address.
- **Hetzner Cloud** (first choice): a location in Germany or Finland (FSN1, NBG1, HEL1). You log in as `root`: leave out
  `sudo` below. A Hetzner "Firewall" is optional; if you attach one, it must allow TCP 22, 80, 443 and UDP 3478 in.
- **OVHcloud VPS-1** (second choice): an EU location (France, Germany, Poland). You log in as `debian` or `ubuntu`.
  IPv6 is not switched on by itself: follow OVH's guide "Configuring IPv6 on a VPS", and check that `ping -6 -c 3
  one.one.one.one` answers. Leave OVH's "Network firewall" off, or allow the same ports as above in it.
- Either way: conclude the provider's data processing agreement (DPA) in its customer area and keep a copy.

**2. A day before: make the DNS change quick.** In the DNS of `starkllm.com`, give `relay.starkllm.com` a short TTL
(5 minutes), so the change in step 6 reaches phones quickly. Don't change where it points yet.

**3. Prepare the server** (logged in by SSH):

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y caddy nftables curl unattended-upgrades
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo bash - && sudo apt install -y nodejs
```

Caddy must be 2.6 or newer (`caddy version`); if the distribution's is older, use caddyserver.com/docs/install.

**4. Copy the relay over and start it.** From a computer with the repository (the `relay` folder of the release to run):

```bash
scp -r relay you@<server address>:
ssh -t you@<server address> sudo bash relay/deploy/install.sh --stun
```

`--stun` also starts the STUN responder on UDP 3478 (limited so it cannot be used against others; README.md). Leave
it out for the relay alone. The firewall it installs lets in TCP 22, 80, 443 and UDP 3478, nothing else. The end of
the output shows the checks: "relay on this server: ok" is what counts now; `https://relay.starkllm.com` only turns
ok after step 6.

**5. Check from home, before the DNS change:** `curl -I --resolve relay.starkllm.com:80:<server IPv4> http://relay.starkllm.com/`
answers with a redirect to https (Caddy is reachable, port 80 is open), and `ssh -t you@<server address> sudo starkllm-relay-health status` shows the relay ok.

**6. The DNS change.** Replace the record of `relay.starkllm.com` (today it leads to the Cloudflare tunnel) with an
**A** record to the IPv4 address and an **AAAA** record to the IPv6 address (no AAAA if the server has no working
IPv6). In Cloudflare: **DNS only** (grey cloud), not proxied: the server gets its own certificate. Then on the server:
`sudo systemctl restart caddy`, wait a minute, and `sudo starkllm-relay-health status` shows every line ok. From
anywhere: `curl https://relay.starkllm.com/health` answers `ok`.

**7. Try it.** A phone on mobile data (Wi-Fi off) opens the app: it connects as before. In the PC's app the phone shows
as connected.

**8. A day later: switch the old relay off.** On the home server: `systemctl --user disable --now starkllm-relay`; in the
Cloudflare Zero Trust dashboard remove the tunnel's public hostname `relay.starkllm.com`. Set the TTL back to normal.

## Later

- **New release of the relay:** `sudo starkllm-relay-update v2.10.0` (it goes back by itself if the new one fails).
- **Direct connections off for everyone at once:** `sudo RELAY_DATA=/var/lib/starkllm-relay /opt/starkllm-relay/current/relay-direct off` (`on` to undo).
- **Something wrong?** `sudo starkllm-relay-health status`, then `journalctl -u starkllm-relay -n 50` and `journalctl -u caddy -n 50`.
- **System updates** install themselves (unattended-upgrades); reboot now and then: `sudo reboot` (the relay starts by itself).

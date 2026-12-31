# Phones away from home (2.6.0; direct connection: option 15; UDP through NAT)

Status: the relay way is built on `dev/2.6.0`, tested end to end (`relay/e2e.test.js`, `relay/limits.test.js`) and on
the real phone. The relay runs at `wss://relay.starkllm.com` (since 23 Nov 2026): a user service on the home server
(`relay/starkllm-relay.service`, 127.0.0.1:8787) behind the server2000 Cloudflare tunnel. The direct way (option 15,
[below](#direct-connection-option-15)) is tested with unit tests and a simulation on one machine
(`relay/direct.test.js`); it still needs tests on real networks (see the end of that section).

## What the user gets

Settings › Phone › "Phones away from home": off until the user turns it on, and then per phone ("Also away from home
(directly or through the relay)"). A phone allowed this way reaches its PC also over mobile data or another Wi-Fi:
directly where the networks allow it, otherwise through the relay. The phone's top bar says "Connected · away · direct"
or "Connected · away · via relay", from the way the last answer really came. At home nothing changes: the phone uses
the home network first, as before.

Two more switches under "Phones away from home": "Try a direct connection first" (on; it opens no port on the router, but after a phone's first UDP ask the PC keeps
one UDP port bound until the switch is off, answering only packets with a paired phone's key) and "Open a
port on the router for direct connections (UPnP / NAT-PMP)" (off until the user turns it on).

2.11: "Keep this computer awake while phones may connect from away" (off until the user turns it on; shown while
"Phones away from home" is on). While it is on, a phone is allowed away and the PC runs on mains power, the desktop
app holds Electron's `powerSaveBlocker` 'prevent-app-suspension' (desktop/keep-awake.js): the PC does not suspend, but
the screen may still turn off. On battery, or when no phone may connect from away, nothing is held. The choice is
kept in the profile folder as keep-awake.json. There is no Wake-on-LAN: a PC that is already asleep stays out of reach
until it wakes. No new network connection. Also in 2.11, with or without that switch: while an answer for a phone is being
written, the desktop app holds the same request (desktop/answer-hold.js, also on battery), and lets go when the answer
is done, broken off or the phone goes away, at the latest after 15 minutes.

## How it works

```
 phone ──(TLS with the PC's own certificate, pinned at pairing)──────────────────────────────┐
   │                                                                                          │
   └─ WebSocket ─▶  StarkLLM relay  ◀─ WebSocket ─ desktop app (phone-relay.js) ─ 127.0.0.1 ─▶ phone link (phonelink.js)
                    passes bytes on                                                           TLS server, device tokens,
                    (encrypted only)                                                          levels, accounts
```

1. **Introduction.** The PC keeps one WebSocket to the relay (`/v1/pc`) per phone that may be used away from home
   (`desktop/phone-relay-ids.js`). Each pairing has a relay id of its own, a random 128-bit value made by the PC; it is
   in that pairing's QR code (`r=` relay address, `i=` id). A phone that is removed or no longer allowed away from home
   loses its relay connection at once, so the relay refuses it; one phone's id takes no other phone's token
   (`wrong-device`). The QR code names a pairing's id only once the relay keeps it for this PC: it is registered with a
   short connection before the code is shown, and only while "Phones away from home" is on. Without that switch, or if
   the relay does not answer in time, the QR code has no relay part; the phone pairs for home, and once the switch is
   on the PC gives it an id, registers it and names it in `hello` together with the relay's address (`relay_url`).
   If the relay no longer takes a phone's registered id as this PC's, the PC gives that phone a new id the same way.
   Phones paired before 2.10 share the PC's older id, which stays open only while one of them is
   allowed away from home ([design](design/phone-anywhere.md), 5.1). They move to an id of their own without pairing
   again: the PC gives each one an id and registers it, `hello` names it (`relay_id`) once the relay has it, and the
   shared id takes that phone until its first request on its own id; then the shared id closes when no phone needs it.
   A phone app that does not know `relay_id` yet keeps using the shared id. How a phone app takes it (store it, keep
   the shared id as the fallback for a 404 from the relay, drop that after the first answer on its own id) is written
   out with cases in `desktop/test/fixtures/relay-id-move.json`, for the phone tests. The PC proves it owns the id with a secret only it knows (the relay keeps a SHA-256 of it; the first PC
   that registers an id keeps it).
2. **A phone connects.** The phone opens `/v1/phone?id=…`. The relay tells the PC, the PC opens a second WebSocket for
   this phone (`/v1/pc-stream`) and connects it to its own phone-link server on 127.0.0.1. The relay pipes the two.
3. **End to end.** Inside the pipe the phone does the same TLS handshake as at home and checks the PC's certificate
   against the fingerprint it scanned (`Pinning.kt`, `RelaySocket.kt`). The relay therefore sees encrypted bytes only:
   no question, answer, document, device token or account. It stores no content and logs no content.
4. **Rules on the PC.** A connection that came through the relay is accepted only for a phone with "Also away from
   home"; everything else (device token, level, account, cloud models never, web search never) is as at home. Pairing is
   never possible through the relay (`pair-at-home`); it needs "Allow" at the PC, and a new phone starts at "Ask only"
   (no documents sent) until the PC raises its level in Settings > Phone. Wrong tokens through the relay are counted
   for the relay together.
   Fully offline closes the relay connection.
5. **Limits on the relay** (`relay/server.js`, after the independent review of 23 Nov 2026): per PC 16 phone connections,
   8 phones waiting for the PC, 60 new connections per minute, 200 MB per minute; 2000 waiting phones in all; new PC
   ids: 5 per minute and 30 per day per address (IPv4 address or IPv6 /64), 100 per day per IPv4 /24 or IPv6 /48, 300
   per minute in all; 500 connections that have not shown their secret, each with at most 16 KB before it does; for
   the whole relay 10,000 open connections, 3,000 phone connections and 3 GB per minute; 50 PCs online and 64 phone
   connections at the same time per address; an id whose PC has not connected for 90 days is forgotten (the PC
   registers it again by itself); the key file is written in the background at most every 10 s and on stop;
   1 MB per message, 8 MB buffered for a slow receiver; a stream without traffic or pings is closed after 6 minutes; a PC has 10 s to answer a phone. A phone of an
   unknown or offline PC is refused before anything is stored; the key file is written atomically and a damaged one
   stops the relay; a ping every 30 s finds dead connections. The PC finds them too: the relay (1.2.0) answers its ping
   every 25 s, and a PC without that answer, or without a hello within 20 s, connects again. On the PC, wrong tokens
   through the relay are counted per token, and a connection is marked as relayed once at its TLS handshake
   (`relay/limits.test.js`, `relay/e2e.test.js`).

## Direct connection (option 15)

The owner's design (22 Nov 2026): the server only introduces PC and phone; after that they connect directly, end to end
encrypted, and the server never sees questions, answers or documents. The relay stays the fallback, because carrier NAT
on mobile networks often allows no direct way at all.

```
 phone ──(1) relay, pinned TLS: POST /phone/v1/direct/offer ──▶ PC: a key for this phone (15 min) + its ways
   │
   ├─(2a) router port (UPnP / NAT-PMP, opt-in) ── TCP ──▶ router ──▶ PC (phone-direct.js listener)
   ├─(2b) IPv6: POST /phone/v1/direct/punch (through the relay) ─▶ PC connects to the phone's address and port while
   │        the phone connects to the PC's (TCP simultaneous open; each side's attempt opens its own firewall)
   │
   └─ on the direct connection: 68 bytes "SLD1" | key id | time | nonce | HMAC-SHA256 ─▶ PC answers 0x01
        then the same TLS as at home (certificate pinned at pairing), device token, levels, accounts
```

**The introducer.** The relay introduces the two: the phone already reaches the PC through it (pinned TLS from end to
end), and asks *inside* that TLS for the direct ways (`POST /phone/v1/direct/offer`). The PC answers with a key for this
phone (8-byte id, 32-byte secret, valid 15 minutes, at most two per phone) and the ways it offers: the router port (when
mapped) and whether it has an IPv6 address. For the IPv6 way the phone sends its own address and a port it bound
(`POST /phone/v1/direct/punch`, again inside the TLS through the relay); the PC answers its address and a port and
starts connecting at once. So the relay never sees an address, a port or a key: it passes encrypted bytes as before,
and **the relay needs no change** for option 15 (`relay/server.js` is the same; nothing to deploy).

IPv6 needs no address translation, so the two sides know their addresses themselves. For IPv4 behind NAT see
[Direct over UDP](#direct-over-udp-ipv4-through-nat) below: each side learns its public address and port from a public
STUN server (the relay's own when its operator turned it on, else Cloudflare's), because the relay is reached through
the Cloudflare tunnel, which carries TCP only and hides the public port.

**The ways, in the phone's order** (`StarkApi.kt`, `routeOrder` in `Direct.kt`): the PC's home addresses, then the
direct way (when one worked), then the relay. The way that answered last goes first; after a minute away from home the
home addresses are tried first again (as before).

1. *Router port* (`desktop/port-map.js`): only when the user turned on "Open a port on the router". StarkLLM asks the
   router of the home network with UPnP (SSDP discovery; the description and control address must be on the router's
   own home-network address) or NAT-PMP (x.y.z.1) for one TCP port with a lease of one hour, renewed while on. A router
   without a public address of its own (carrier NAT, 100.64/10 or a private address) gets no port ("double-nat"). The
   port is removed when the setting goes off, the phone link stops, StarkLLM goes fully offline or quits (main.js waits
   up to 3 s at quit).
2. *IPv6* (`desktop/phone-direct.js`, `punch`): only to a global unicast address (2000::/3, no documentation, 6to4 or
   Teredo addresses), at most 4 at once and 30 a minute per phone, for 8 seconds; the PC's source address is the one
   the system would use for the phone (a UDP socket is "connected", nothing is sent). No port is opened: the attempt
   from the PC opens the home router's firewall only for that phone address and port.
3. *UDP through NAT* (IPv4, `desktop/udp-direct.js`, `Udp.kt`): see the next section. Tried after the other two,
   because it needs a STUN request and a round trip through the relay for every new connection.

**Security on the direct way.** Before TLS the phone sends 68 bytes: `SLD1`, the key id, the time in ms, a 16-byte
random nonce and an HMAC-SHA256 with the key over those 36 bytes. The PC accepts a nonce once (replay), a time within
two minutes, and only keys it issued; anything else is closed without a byte back (a scanner of the router port sees
nothing). The PC answers one byte and only then does the phone start TLS (nothing of TLS is read before). Then it is
the same TLS as at home: the phone checks the PC's certificate against the fingerprint from pairing (`Pinning.kt`), the
PC checks the device token; a token of another phone than the key's is refused and the connection closed
(`wrong-device`). Pairing is never possible this way (`pair-at-home`); a phone that is no longer allowed away from home
loses its keys and its direct connections at once. The relay, the router and anyone on the way see encrypted bytes
only.

**Fallback and network changes.** A direct way that fails (refused, timed out, closed, `direct-off`, `away-off`) is
dropped at once and the same request goes through the relay; a new direct try follows after two minutes or after the
next network change. The phone watches Wi-Fi ↔ mobile data (`ConnectivityManager`, `ACCESS_NETWORK_STATE`): a change
forgets the direct way, clears the connection pool and tries the home addresses first. The direct key is renewed
through the direct way before it expires.

**Privacy.** The PC keeps keys, nonces and the router mapping in memory only; nothing is written about a phone's
addresses. The network log (Settings › Privacy and permissions) lists `phone_direct` with the host "paired phone (direct)"
(incoming) and "paired phone (IPv6, direct)" (the PC's outgoing attempt), never the phone's address, and `port_mapping`
for the requests to the router (its home-network address). Connections without a valid key are listed at most once
per 10 minutes, without their address. `docs/privacy-network.md` rows D14b and D14c.

**Tests.** `desktop/test/phone-direct.test.js` (the 68 bytes, replay, time, keys per phone, the gate before TLS, the
IPv6 attempts with fakes, UPnP and NAT-PMP against a fake router, the phone link with the direct way: pinned TLS, wrong
device, pairing refused, keys dropped, the router port removed at quit and offline);
`mobile/android/app/src/test/.../DirectTest.kt` (the same 68 bytes as on the PC, the pinned TLS over `DirectSocket`, a
wrong certificate gets no request, wrong or expired keys, a closed port fails at once, the order of the ways, which
addresses a direct way may go to, the IPv6 socket); `relay/direct.test.js` (a simulation on one machine: PC, local
relay and a fake phone that follows `StarkApi.kt`; direct on localhost, the relay when the direct way is blocked,
direct again after a network change, and the relay sees no token, key, address or question).

### Direct over UDP (IPv4 through NAT)

Most home networks and many mobile networks give the PC and the phone only a private IPv4 address behind a router
(NAT). Neither side can be reached from outside, but each side's router lets the answers in to what it sent. When both
sides send to each other at the same moment, each router sees the other side's packets as answers ("hole punching").

```
 PC ──udp──▶ stun.cloudflare.com (binding): "you are 81.x.x.x:40001"   phone ──udp──▶ stun.cloudflare.com: "you are 93.x.x.x:51234"
 phone ──(relay, pinned TLS): POST /phone/v1/direct/udp {key_id, session, candidates: [93.x.x.x:51234]}──▶ PC
       ◀──────────────────────────────────── {candidates: [81.x.x.x:40001]} ── PC starts probing at once
 phone ⇄ PC: PROBE / PROBE_ACK (HMAC with the offer's key) until each heard the other, at most 6 s
 phone ⇄ PC: reliable stream over that UDP path ─▶ 68 bytes "SLD1" ─▶ PC answers 0x01 ─▶ the same pinned TLS as at home
```

1. **The public address: a STUN request.** Each side sends a plain STUN binding request (RFC 8489, 20 bytes, no
   attribute, so it names no app) and takes the XOR-MAPPED-ADDRESS of the answer: only an answer to its own transaction
   id, only from the address it asked, and never the plain MAPPED-ADDRESS. The servers, in order:
   - **The relay's own STUN server**, only when the relay's operator turned it on (`relay/deploy/install.sh --stun`):
     the relay then names a port in its hello (`"stun": 3478`), a port only, never a host, so the PC asks the relay's
     own name on that port and a relay can never send it to another server. Without it (every relay today) this entry
     is not there.
   - **`stun.cloudflare.com:3478`**, Cloudflare's free public STUN server (`DEFAULT_STUN` in `desktop/udp-direct.js`,
     `STUN_SERVERS` in `Udp.kt`).

   Each name is looked up right before it is asked, and only a public IPv4 address is asked (a name that resolves to a
   private, loopback or shared address, or not at all, is skipped). Two tries 0.7 s apart for each server but the last,
   three for the last, within one budget for the whole question (at most 3.5 s with both servers, 2.1 s with one); when
   none answers, the phone simply stays on the relay. **The server asked sees the public IP address and port of the PC
   and of the phone for that request** (as any server one talks to does), nothing else: no id, no content, nothing that
   ties the two together. The relay's server already sees those addresses for the relay connection; Cloudflare, Inc.
   already processes the relay's traffic (the tunnel). `STARKLLM_STUN` (`host:port,…`) replaces the list on the PC for
   tests and the lab.
2. **The introduction stays inside the encryption.** The phone gets the offer through the relay as before (pinned TLS;
   `udp: true` when the PC has a STUN server configured, and `stun`: the PC's list as names and ports, never addresses,
   at most 3; a phone that does not read it uses its built-in list), asks the STUN server for its own public address and port, and
   sends a random session id (used once), the key id of the offer and that address in `POST /phone/v1/direct/udp`, again
   inside the TLS through the relay. The PC asks the STUN server for its own, answers it and starts probing. The relay
   never sees an address, a port, a session or a key.
3. **Probes** (`SLU` packets, the same bytes in `desktop/udp-direct.js` and `Udp.kt`): every 100 ms in the first second,
   then every 250 ms, to at most 4 candidates, for 6 seconds. A probe carries an HMAC-SHA256 tag with the offer's key (15
   minutes, this phone only). A side binds to the first address it hears a valid probe from: one of the other side's
   candidates, or the same address with another port (a router that gives every destination a port of its own on one
   side only). Anything without a valid tag, of an unknown session or from another address is dropped without an
   answer: the PC's UDP port says nothing to a scanner. Candidates are literal public IPv4 addresses only (no names,
   no home-network, carrier-NAT or reserved addresses), so an answer cannot send probes into a home network.
4. **The stream.** Over the bound path a small reliable, ordered stream (sequence numbers, cumulative and selective
   ACKs, retransmission after an RTT-based timeout or when three later packets arrived, a window that grows like TCP's
   and halves on loss; 1200-byte payloads so a packet stays under 1280 bytes). Every packet has a tag with a session key
   derived from the offer's key, so nothing can be injected without it. On it: the 68 bytes and the pinned TLS of the
   other direct ways, device token, levels, accounts, `pair-at-home`, all as before. On the PC the stream reaches the TLS
   server through its own connection to 127.0.0.1, whose port marks it as the phone's direct connection.
5. **Fallback.** Behind a router that gives every destination a new port (symmetric NAT, common in carrier NAT on mobile
   networks) the probes never meet; after 6 seconds the phone stays on the relay. The phone tries this in the
   background after an answer through the relay, so no question waits for it; a failed try is repeated after two minutes
   or a network change, as for the other direct ways.
6. **Battery and keep-alive.** Each side sends a packet at the latest every 15 s while a stream is open (routers forget
   UDP mappings after 30 s or more); the phone ends a stream after 60 s without data and nothing runs while the app does
   not ask. A stream that hears nothing for 45 s is gone, and OkHttp opens a new connection (a new punch) when needed.
7. **Why a stream of its own, not QUIC or WebRTC.** Neither Electron's Node nor Android has QUIC or WebRTC built in:
   both would need a large native library on each side (libwebrtc, or a QUIC library) and their own certificate checks
   next to the pinning StarkLLM already has. The stream here is about 300 lines on each side with no dependency, and the
   encryption is the existing pinned TLS, end to end, unchanged.

**Lab** (`relay/lab/nat/run.sh`, Docker, each container `--memory 3g --cpus 2`, one set at a time): a PC and a phone in
networks of their own behind Linux NAT routers with a home-router firewall, the relay and a stand-in for the public STUN
server (`relay/lab/nat/fake-stun.js`) on a simulated internet (all networks `internal`). `cone`: both routers keep the port: the probes meet, `hello` answers `via: direct`,
2 MB from the engine arrive intact over the UDP stream. `symmetric`: the phone's router gives each destination a new
port (`MASQUERADE --random-fully`): no stream after 6 s, and the relay answers the same request at once. `off`: as
`cone`, but with `relay-direct off`: the PC offers no direct way and the phone uses the relay at once. The script prints
both routers' UDP mappings as proof of the two kinds of NAT.

**What only a real network can test.**

- The IPv6 way (TCP simultaneous open) through a real home router's firewall (for example a FRITZ!Box) and a mobile
  network's firewall. It cannot be simulated on one machine: on loopback a connection attempt to a port without a
  listener is refused at once, so the attempts of both sides never cross.
- The phone on mobile data with carrier NAT (IPv4 only): the relay must take over within a few seconds.
- UDP through a real home router (FRITZ!Box, Speedport, an OpenWrt router) and a real mobile network: which of them keep
  the port (the lab shows both kinds), and how long they keep a UDP mapping without traffic.
- UPnP and NAT-PMP on the real home router (turned on there?), its answer for a double NAT, and that the port is gone
  after quitting StarkLLM.
- Wi-Fi ↔ mobile data on the phone while a question is answered.

## Deploying (relay)

No new DNS record: the UDP way uses Cloudflare's public STUN server, and the relay's own only when `install.sh --stun`
set it up (relay/deploy/README.md). Updating the
relay's code (`server.js`) adds only the switch below; a relay without it never sends the switch, and the PCs treat that
as "allowed".

### Turning direct connections off (for everyone, without an app update)

```
relay/relay-direct off      # or: on, status
```

`off` creates `direct-off` in the relay's data folder (`RELAY_DATA`, as in the service). The relay checks it every 5
seconds and tells every connected PC (`{"type":"config","direct":false}`), and every PC that connects later in its
hello. Such a PC offers no direct way (`/phone/v1/direct/*` answers 409 `direct-off`, `hello` says `direct: false`) and
accepts no new direct connection; its phones use the relay for everything new. Nobody is disconnected: connections that
are up keep running until they end on their own (the phone closes an idle UDP stream after 60 s). `on` removes the file,
and the PCs offer the direct ways again within 5 seconds. The PC keeps the last state it heard while the relay is away.

## Running the relay

`relay/` is a small Node service (`npm install`, `node server.js`; `PORT`, `HOST`, `RELAY_DATA`,
`RELAY_PROXIES`, `RELAY_CLIENT_HEADER`; `relay-direct` for the switch above). Callers are counted per address: by default the address Cloudflare names
(`cf-connecting-ip`), only from a proxy on the same PC. Behind another proxy, `RELAY_PROXIES` lists the addresses or networks (CIDR) it
connects from and `RELAY_CLIENT_HEADER` names the header it sets (or `none`). It must be reachable
as `wss://relay.starkllm.com` (the address the desktop app names in the pairing code; `STARKLLM_RELAY_URL` overrides it
for tests). Two ways, both need the owner:

- **On the home server behind the existing Cloudflare tunnel:** run the relay as a service on 127.0.0.1:8787 and add the
  public hostname `relay.starkllm.com` → `http://127.0.0.1:8787` to the tunnel in the Cloudflare Zero Trust dashboard.
- **On a rented server in the EU** (decided 9 Dec 2026): the kit in `relay/deploy/` (sandboxed systemd service, Caddy
  with its own certificate and no access log, firewall, health check, updates, a journal kept 7 days) and the owner's
  steps `relay/deploy/OWNER-STEPS.md`.
- **As a Cloudflare Worker with a Durable Object** (no home server needed): a port of `server.js`; the Cloudflare login on
  the server can only write Pages, not Workers, so this needs the owner's permission or token.

`npm test` in `relay/` runs `e2e.test.js`, `limits.test.js`, `relay-direct.test.js` (the switch) and the simulations of
the direct ways, `direct.test.js` (router port, and UDP with the relay as the fallback and the switch); CI runs it in `checks.yml` (job `relay`).
The UDP stream, the packets and punching are tested in `desktop/test/udp-direct.test.js` and `UdpTest.kt`.

Network log entries: `phone_relay` (the PC's connection to the relay), incoming `phone_link` entries named
"StarkLLM relay", `phone_direct` (direct connections, in and out) and `port_mapping` (the router port).

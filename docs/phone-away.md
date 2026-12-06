# Phones away from home (2.6.0; direct connection: option 15)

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

Two more switches under "Phones away from home": "Try a direct connection first" (on; it opens no port) and "Open a
port on the router for direct connections (UPnP / NAT-PMP)" (off until the user turns it on).

## How it works

```
 phone ──(TLS with the PC's own certificate, pinned at pairing)──────────────────────────────┐
   │                                                                                          │
   └─ WebSocket ─▶  StarkLLM relay  ◀─ WebSocket ─ desktop app (phone-relay.js) ─ 127.0.0.1 ─▶ phone link (phonelink.js)
                    passes bytes on                                                           TLS server, device tokens,
                    (encrypted only)                                                          levels, accounts
```

1. **Introduction.** The PC keeps one WebSocket to the relay (`/v1/pc`) while at least one phone may be used away from
   home. Its relay id is a random 128-bit value made by the PC; it is in the pairing QR code (`r=` relay address,
   `i=` id). The PC proves it owns the id with a secret only it knows (the relay keeps a SHA-256 of it; the first PC
   that registers an id keeps it).
2. **A phone connects.** The phone opens `/v1/phone?id=…`. The relay tells the PC, the PC opens a second WebSocket for
   this phone (`/v1/pc-stream`) and connects it to its own phone-link server on 127.0.0.1. The relay pipes the two.
3. **End to end.** Inside the pipe the phone does the same TLS handshake as at home and checks the PC's certificate
   against the fingerprint it scanned (`Pinning.kt`, `RelaySocket.kt`). The relay therefore sees encrypted bytes only:
   no question, answer, document, device token or account. It stores no content and logs no content.
4. **Rules on the PC.** A connection that came through the relay is accepted only for a phone with "Also away from
   home"; everything else (device token, level, account, cloud models never, web search never) is as at home. Pairing is
   never possible through the relay (`pair-at-home`). Wrong tokens through the relay are counted for the relay together.
   Fully offline closes the relay connection.
5. **Limits on the relay** (`relay/server.js`, after the independent review of 23 Nov 2026): per PC 16 phone connections,
   8 phones waiting for the PC, 60 new connections per minute, 200 MB per minute; 2000 waiting phones in all; 30 new PC
   ids per minute; 500 connections that have not shown their secret; 1 MB per message, 8 MB buffered for a slow
   receiver; a stream without traffic or pings is closed after 6 minutes; a PC has 10 s to answer a phone. A phone of an
   unknown or offline PC is refused before anything is stored; the key file is written atomically and a damaged one
   stops the relay; a ping every 30 s finds dead connections. On the PC, wrong tokens through the relay are counted per
   token, and a connection is marked as relayed once at its TLS handshake (`relay/limits.test.js`, `relay/e2e.test.js`).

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

Why not a reflector on the relay (STUN-like, for IPv4 hole punching): the relay is reached through the Cloudflare
tunnel, which ends TCP at Cloudflare, so the relay cannot see the public port of a phone or a PC, only the address in
`CF-Connecting-IP`. IPv4 hole punching would need a public STUN server (another third party that sees both addresses)
and a reliable transport over UDP on both sides (QUIC or DTLS); that is not in this step. IPv6 needs no address
translation, so the two sides know their addresses themselves.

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
addresses. The network log (Settings › Privacy & network) lists `phone_direct` with the host "paired phone (direct)"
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

**What only a real network can test.**

- The IPv6 way (TCP simultaneous open) through a real home router's firewall (for example a FRITZ!Box) and a mobile
  network's firewall. It cannot be simulated on one machine: on loopback a connection attempt to a port without a
  listener is refused at once, so the attempts of both sides never cross.
- The phone on mobile data with carrier NAT (IPv4 only): the relay must take over within a few seconds.
- UPnP and NAT-PMP on the real home router (turned on there?), its answer for a double NAT, and that the port is gone
  after quitting StarkLLM.
- Wi-Fi ↔ mobile data on the phone while a question is answered.

## Deploying (relay)

Nothing: option 15 needs no change of `relay/server.js`; the offer and the IPv6 introduction pass through the relay
inside the end-to-end TLS like any other request. The relay service on the home server stays as it is.

## Running the relay

`relay/` is a small Node service (`npm install`, `node server.js`; `PORT`, `HOST`, `RELAY_DATA`,
`RELAY_PROXIES`, `RELAY_CLIENT_HEADER`). Callers are counted per address: by default the address Cloudflare names
(`cf-connecting-ip`), only from a proxy on the same PC. Behind another proxy, `RELAY_PROXIES` lists the addresses or networks (CIDR) it
connects from and `RELAY_CLIENT_HEADER` names the header it sets (or `none`). It must be reachable
as `wss://relay.starkllm.com` (the address the desktop app names in the pairing code; `STARKLLM_RELAY_URL` overrides it
for tests). Two ways, both need the owner:

- **On the home server behind the existing Cloudflare tunnel:** run the relay as a service on 127.0.0.1:8787 and add the
  public hostname `relay.starkllm.com` → `http://127.0.0.1:8787` to the tunnel in the Cloudflare Zero Trust dashboard.
- **As a Cloudflare Worker with a Durable Object** (no home server needed): a port of `server.js`; the Cloudflare login on
  the server can only write Pages, not Workers, so this needs the owner's permission or token.

`npm test` in `relay/` runs `e2e.test.js`, `limits.test.js` and the simulation of the direct way, `direct.test.js`.

Network log entries: `phone_relay` (the PC's connection to the relay), incoming `phone_link` entries named
"StarkLLM relay", `phone_direct` (direct connections, in and out) and `port_mapping` (the router port).

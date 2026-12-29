# Design: the phone everywhere (Line N, part 1)

Status: 29 Dec 2026, brought up to date for 2.9.2 (first draft 25 Dec 2026). It sums up what is built for phones away from home, states the protections as one model,
and lists what is still missing, each with its pull request or its owner. The detailed descriptions stay where they
are: [phone-away.md](../phone-away.md) (relay, direct ways, kill switch), [phone-away-ios.md](../phone-away-ios.md)
(iPhone), [privacy-network.md](../privacy-network.md) rows D14 to D14d (every connection).

## 1. The goal (owner, 22 Nov and 9 Dec 2026)

- A paired phone reaches its own PC from anywhere: mobile data, another Wi-Fi, abroad.
- A server of ours **only introduces** the two. Questions, answers, documents and device tokens never pass through it in
  readable form. After the introduction PC and phone talk **directly**, end to end encrypted, wherever the networks
  allow it.
- When no direct way works (often on mobile networks), the same server passes the encrypted bytes on: the **fallback**.
- The relay moves from the home server to a rented server in the EU before the app is public (decided 9 Dec 2026).
- A switch on the server turns the direct ways off for everyone at once, without an app update (the kill switch).
- Nothing changes at home: the home network is tried first.

## 2. What is built (in main, 2.9.2)

| Part | Where | State |
|---|---|---|
| Pairing only at home, QR code with the PC's certificate fingerprint, a one-time code, the relay address and a relay id | `desktop/phonelink.js` (`pairingUri`, `pair`), `PairingInfo.kt`, `PairingInfo.swift` | built, tested |
| Pairing needs "Allow" on the PC, which shows the same six digits as the phone; a new phone may only ask (level "ask") | `desktop/pair-confirm.js` (#1113), Android (#1163), iOS (#1164) | built, tested |
| The PC listens for phones on home networks only, not on networks Windows calls Public | `desktop/home-listen.js` (#1114) | built, tested |
| Lifetimes: a phone unused for 180 days must pair again; sessions renewed by the PC; the certificate's key sealed by the system | `desktop/phone-keep.js` (#1107) | built, tested |
| Certificate renewal without pairing again (the phones follow the new fingerprint) | `desktop/pin-rollover.js` (#1108), Android (#1109), iOS (#1130) | built, tested |
| Pinned TLS from phone to PC on every way (home, relay, direct) | `Pinning.kt`, `PinnedTLS` (iOS), `phonelink.js` TLS server | built, tested |
| Relay: introduction and byte pipe, limits, ids forgotten after 90 days unused, ping/pong | `relay/server.js` 1.2.0 | built, runs at `wss://relay.starkllm.com` on the home server behind a Cloudflare tunnel |
| PC side of the relay | `desktop/phone-relay.js` | built, tested (`relay/e2e.test.js`) |
| One relay id per pairing, registered before the QR code names it, closed when the phone leaves (section 5.1) | `desktop/phone-relay.js` (#991, #1115), Android (#1167), iOS (#1144) | built, tested |
| Direct, router port (UPnP / NAT-PMP, opt-in) | `desktop/port-map.js`, `phone-direct.js` | built, tested against a fake router |
| Direct, IPv6 (TCP simultaneous open) | `phone-direct.js`, `Direct.kt` | built (Android, PC); iOS not built |
| Direct, UDP through NAT with Cloudflare's public STUN server | `desktop/udp-direct.js`, `Udp.kt`, `UDPTransport.swift` (#468, #482) | built, tested in unit tests and the NAT lab (`relay/lab/nat`) |
| The relay's own STUN server, asked first when the relay names it (section 5.6) | `relay/deploy/stun-server.js`, `install.sh --stun`; `phone-relay.js`, `phone-direct.js` | not in main: the responder is in the kit (#993, optional, unused by the apps); the relay and PC side are drafted, not yet proposed; phones to do |
| Kill switch for the direct ways | `relay/relay-direct`, `direct-off` file, `config` message | built, tested (`relay/relay-direct.test.js`, lab `off`) |
| Per phone: "Also away from home"; PC-wide: "Phones away from home", "Try a direct connection first", "Open a port on the router" | Settings › Phone | built |
| Network log entries `phone_relay`, `phone_link` ("StarkLLM relay"), `phone_direct`, `port_mapping` | `netguard.js` | built |

## 3. Threat model

### What we protect

1. The content: questions, answers, documents, photos, dictation, the phone's device token, the account on the PC.
2. Control of the PC: only a paired phone, at its level ("ask", "work", "manage"), may act on the PC.
3. The user's home address and habits, as far as a working connection allows.

### Who could try

| Party | Can see or do | Cannot see or do, and why |
|---|---|---|
| The relay operator (us, or whoever runs the server) | that a PC id is online, from which public address; that a phone connects to that id, from which address, when, for how long and how many bytes | any content or device token: the TLS inside the pipe ends on the PC, and the phone checks the PC's certificate against the fingerprint from pairing. It cannot pretend to be the PC (no private key) or the phone (no device token). It cannot pair a phone (pairing only at home) |
| The hosting provider of the relay, Cloudflare (tunnel, STUN) | the same as the operator; Cloudflare's STUN server sees the public address of PC and phone during a UDP try | content, tokens, the link between the two STUN requests |
| The relay operator, when the relay runs its own STUN server (section 5.6) | in addition: the public address and UDP port of PC and phone during a UDP try, close in time to that PC's relay traffic, so it can guess which pair tries a direct way and on which ports | content, tokens, the direct keys: a probe to those ports gets no answer without the per-phone key, as for anyone else |
| Someone on the phone's network (café Wi-Fi, carrier) | that the phone talks to the relay or to an address (the PC's, on a direct way) | content: pinned TLS on every way; a direct way also needs a per-phone key (HMAC, 15 minutes) before the PC answers at all |
| A scanner on the internet | the router port, only when the user turned it on; the PC's UDP port after a UDP try | an answer: without a valid key the PC closes without a byte back |
| Someone who sees or photographs the QR code | the relay id, the PC's addresses at home, the fingerprint, the one-time code | pairing from outside (only at home, the code works once and for a few minutes, and the PC asks for "Allow"); content (needs a device token) |
| A phone that was removed or is no longer allowed away from home | nothing it could use | requests: the PC refuses its device token ("not-paired") or answers "away-off"; for a phone with a relay id of its own (section 5.1) the relay refuses it as well |
| A lost or stolen phone that is still paired | what its level allows, until the user removes it on the PC or it has not been used for 180 days | anything after removal |

### Assumptions

- The PC and the phone themselves are not compromised (no malware on either).
- The relay may be curious or compromised; the design must stay safe then. It must also stay *useful* only while it is
  honest: a relay that drops connections can stop the relay way, never the home network or a direct way that is up.
- A STUN server (Cloudflare's or the relay's own) may lie about an address: the worst outcome is a failed direct try
  (probes carry an HMAC and go only to public IPv4 addresses, never into a home network), then the relay. The PC asks
  a STUN server only at a public address, whatever its name resolves to.

## 4. What the server can and cannot see

**Can see (metadata):** the PC's relay id and public IP address while it is connected; each phone connection to that
id with its public IP address, time, duration and volume; the id prefix appears in the relay's own log (`pc online
(abcdef…)`). IP addresses are held in memory only, for the limits; nothing about an address is written to disk.
`pcs.json` holds per id only a SHA-256 of the PC's secret, the day it registered and the day it was last seen.

**Cannot see:** any question, answer, document, file name, device token, account, model name, level; whether a
connection succeeded at the TLS level or which request it carried; the phone's or the PC's addresses for a direct way
(they are exchanged inside the TLS through the relay; with the relay's own STUN server it sees the addresses that
server answered, see section 5.6); the direct keys.

**To keep it that way:**

- No access log on the server or the proxy in front of it (section 5.2: the deployment kit for the EU server leaves
  the access log off and keeps the system journal short).
- The relay never terminates the inner TLS and never gets a certificate of the PC.
- The relay's code stays small and in this repository (Apache-2.0), so anyone can check what it does.

## 5. What is missing, and the plan

### 5.1 Revocation at the relay: one relay id per phone (built: #991, #1115; phones #1167, #1144)

Before, one relay id belonged to the PC and was shared by all its phones. Removing a phone, or turning "Also away from
home" off for it, was enforced on the PC only (token refused, "away-off"), and the PC stayed at the relay for its other phones.

Now each pairing gets a relay id and secret of its own, written into that pairing's QR code (`i=`), so **the phone
apps need no change**. The PC keeps one relay connection per phone that is allowed away from home. Removing a phone or
turning its "away" off closes that phone's relay connection at once: the relay then refuses that phone before anything
reaches the PC (`404`), and the PC's TLS server is no longer reachable for it through the relay. A relayed connection
that arrives on one phone's id and shows another phone's token is refused and closed (`wrong-device`), as on the direct
ways.

Phones paired before this change keep the shared id; it stays open only while at least one such phone is allowed away
from home. Pairing such a phone again moves it to an id of its own. The phone apps also take a new id from the PC's `hello`
answer inside the TLS (#1167, #1144), so that no older phone needs to pair again. The PC registers a new id at the
relay before the QR code names it (#1115).

Effect on the relay: no change to `relay/server.js`. One more WebSocket per phone allowed away from home (at most 10
phones per PC), well inside the relay's limits (50 PCs online and 5 new ids per minute per address). The relay can see
how many phones a PC allows away from home (their connections come from one address); it learns nothing else.

### 5.2 The relay on a server in the EU (deployment kit: #993)

`relay/server.js` already runs behind any proxy (`RELAY_PROXIES`, `RELAY_CLIENT_HEADER`). Missing is the kit for a
rented server without the Cloudflare tunnel:

- a systemd unit with the sandbox options of systemd (own user, read-only system, no new privileges, only the data
  folder writable, memory and task limits);
- a Caddy configuration that gets a certificate for `relay.starkllm.com` by itself, passes `/v1/*` and `/health` to
  127.0.0.1:8787, writes **no access log** and sets the address header the relay reads (`X-Forwarded-For`,
  `RELAY_PROXIES=127.0.0.1`);
- a journal limit (a few days, a few MB), a firewall with ports 80/443 only (and SSH; UDP 3478, rate-limited, only
  with the STUN server of section 5.6);
- a short check list: DNS name unchanged (`relay.starkllm.com`, so no phone pairs again), `pcs.json` copied from the
  home server (or not: PCs register their ids again by themselves), `relay-direct` works there, `npm test` on the server.

The address in the apps stays `wss://relay.starkllm.com`: moving the server changes one DNS record and nothing in the
apps. Choosing, renting and setting up the server needs the owner (an account and a payment); this line prepares the
kit only and deploys nothing.

### 5.3 The user's home address

What can learn the home network's public IP address, and how the user limits it:

| Who | When | How to avoid |
|---|---|---|
| The relay operator | always while the PC is at the relay | inherent to any server; it is not stored (section 4) |
| The relay's own STUN server (section 5.6), else Cloudflare's | per UDP try | "Try a direct connection first" off: the PC asks no STUN server and offers no direct way; the relay carries everything |
| The paired phone | on a direct way (it connects to the address) | the same switch; the phone is the user's own |
| The internet at large | only with "Open a port on the router" (off by default) | leave it off; even on, the port answers nothing without a valid key |

No DNS name, no public listing and no third party ever gets the home address from StarkLLM as a lasting record. The
help text for "Try a direct connection first" should say this in plain words (texts in all languages; the privacy texts
for the direct way are a draft until the owner agrees, see the roadmap, step 2).

### 5.4 Fallback when the direct way fails (built; kept as it is)

Order on the phone: home addresses → the direct way that worked → relay. Every question goes through a way that is up;
a direct try runs in the background after an answer through the relay, so no question waits for it. A failed or closed
direct way is dropped at once and the request goes through the relay; a new try after two minutes or a network change.
Symmetric NAT (common on mobile networks): the probes find nothing within 6 s, the relay stays. The kill switch turns
the direct ways off within 5 s for every PC; nobody is disconnected.

### 5.5 Tests

Automatic (CI, `relay` job and the desktop tests; no network, no model):

- `relay/e2e.test.js`: the relay way end to end with pinned TLS; with 5.1: a removed phone and a phone whose "away" is
  off are refused at the relay; one phone's id with another phone's token is refused; an older pairing keeps working on
  the shared id, which closes when its last phone leaves.
- `relay/limits.test.js`, `relay/relay-direct.test.js`, `relay/direct.test.js`: limits, kill switch, the simulated
  direct ways with the relay as the fallback.
- `desktop/test/phone-direct.test.js`, `desktop/test/udp-direct.test.js`, `UdpTest.kt`, `DirectTest.kt`, the iOS
  `swift test` packages: wire format (shared fixtures), replay, keys per phone.
- With 5.2: a test that the deployment kit keeps the access log off and the sandbox options on.
- With 5.6: `relay/stun-announce.test.js` (the port in hello and config), `desktop/test/relay-stun.test.js` (the PC's
  list, tries, addresses it may ask, the offer, the network log), the end-to-end test in `relay/direct.test.js` once
  both PRs are in (the relay names its port, both sides ask it, the punch works, the relay never sees the list), and
  `desktop/test/fixtures/offer-stun.json` for the phones.

By hand, on real networks (only through Geek, who reaches the test PC, the Mac and the phones). The job list:

1. Phone on mobile data (IPv4, carrier NAT): first answer through the relay within a few seconds; the top bar says
   "via relay"; a direct try in the background does not delay answers.
2. Phone on another home Wi-Fi behind a common router (FRITZ!Box or similar): UDP direct expected; top bar "direct".
3. Wi-Fi ↔ mobile data while an answer arrives: the answer finishes or is asked again once, never twice.
4. `relay-direct off` on the relay: within 5 s new connections go through the relay; nothing breaks.
5. With 5.1: remove a phone on the PC while it is away: its next request fails at the relay; the other phone keeps
   working; pair it again at home: away works again with its new id.
6. IPv6 on both sides (where the carrier gives it): the IPv6 way.
7. "Open a port on the router" on a router with UPnP: the port appears, and is gone after quitting StarkLLM.

### 5.6 The relay's own STUN server (PR "relay STUN" and PR "PC asks the relay's STUN"; phones: Lines E and F)

Why: with Cloudflare's STUN server, a third party sees the public address of PC and phone on every UDP try. When the
relay runs its own small STUN responder, that party is the relay operator, who already sees the PC's and the phone's
addresses for the relay way (section 4). On a rented EU server (5.2) Cloudflare then sees nothing of a UDP try.

How:

- The server: `relay/deploy/stun-server.js` as its own systemd service (`install.sh --stun`), UDP 3478. It answers
  only binding requests, never to a low source port, with a limit per address (per /64 for IPv6) and in total. It
  writes nothing to disk; the addresses for the limits are in memory and forgotten after a minute unseen.
- The relay names only a port, never a host: `"stun": <port>` in `hello` and `config`, from `RELAY_STUN_PORT`, which
  `install.sh --stun` sets in a drop-in (and removes without `--stun`). The PC and the phone take the host from the
  relay address they already use, so a relay cannot point them at a third server.
- The PC's list: the relay's name and that port first, then Cloudflare's; `STARKLLM_STUN` and the `stun` option still
  win. Each name is looked up when it is tried, and only a public address is asked; two tries for every server but
  the last, three for the last, 0.7 s apart, within one overall time limit (2.1 s with one server, 3.5 s with
  two). The network log names the relay's server in its own words.
- The offer to the phone carries the same list as names and ports (at most three), inside the pinned TLS. The phones
  read it by the rules in `desktop/test/fixtures/offer-stun.json`; until they do, they keep asking Cloudflare's.
- Off by default in practice: without `--stun` the relay names no port and everything stays as before.

What the operator can learn in addition is in section 3 ("The relay operator, when the relay runs its own STUN
server"). The switch "Try a direct connection first" still turns every STUN request off.

## 6. Order of work

1. This document.
2. 5.1, relay ids per phone: done (#991, #1115; phones #1167, #1144).
3. 5.2, the deployment kit for the EU server: #993. Deployment only with the owner and Geek.
4. The job list of 5.5 for Geek, run when a phone and the test PC are free.
5. 5.6, the relay's own STUN server: the relay and PC side after #993, then the phones (Lines E/F).
6. Later, with Lines E/F: the IPv6 way and the NAT64 check on iOS.
7. After 2.11: approving an agent step from the phone (section 7).

## 7. Later use case: approve an agent step from the phone (after 2.11)

Agreed with the coordinator on 25 Dec 2026, for a version after 2.11 (2.11 brings the safe agent's permissions page,
activity log, confirm card and morning brief; Line I, [safe-agent.md](safe-agent.md), draft #985). Answering a card on
the phone is the same question on a trusted device, not steering a job; steering from the phone stays out. Other apps offer this only with an account of their own; StarkLLM needs none: the phone answers over the
link it already has (home network, direct or relay), inside the pinned TLS, with its device token. The relay sees
encrypted bytes as for every other request. The confirm card itself (`AgentConfirm`, safe-agent.md 4.2) stays Line I's; it gets a
stable `id`, `rev` and `factsHash` already in 2.11, so that the phone can use it later without changing it.

**Who may.** Only a phone at the level "manage", and only after the user turned on "May answer Lucy's questions" for
that phone on the PC (off by default; turning it on is a loosening and needs the dialog of the app, safe-agent.md 5.2).
Away from home only for a phone that is allowed away from home. Removing the phone or turning the switch off takes
effect at once, also for cards that are open.

**What the phone may answer** (agreed with Line I). "Do not allow" and "Stop the job" always (they only tighten).
"Allow once" only for a card that the PC marks `phoneMay: true`. Never `phoneMay`:

- a card with a red line (`notInTask`, `notInPlan`, `pageToAI`), so any card that needs the tick "I have checked what is
  sent" (that tick means the user looked at it on the PC);
- the verbs `pay`, `buy` and `delete`;
- an exec, send or delete tool of a connection (the system dialog on the PC, `native-confirm.js`, follows the card);
- loosening a permission (only in a dialog of the app on the PC).

Routines and unattended runs show no cards at all (they prepare waiting items, safe-agent.md 8), so there is nothing to
answer on the phone for them. Every other card says on the phone "Answer this on the PC" and shows its facts.

**Messages** (phone link, JSON; texts are app texts chosen on the phone from keys, values are shown isolated as on the
PC):

```
GET  /phone/v1/agent/cards          -> { cards: [ { id, rev, facts, factsHash, phoneMay, expiresAt } ] }
                                       facts: the AgentConfirm fields (cls, verb, where, label, sends, from, notInTask,
                                       notInPlan, readOutside, pageToAI, modelSays), never a secret field's value
POST /phone/v1/agent/answer         { id, rev, factsHash, answer: 'allow' | 'deny', checked: bool }
                                    -> 200 { done: true } | 409 { error: 'already-answered' | 'changed' | 'expired' }
                                       | 403 { error: 'answer-on-pc' | 'not-allowed' }
POST /phone/v1/agent/stop           { job }  -> 200
```

- One card, one answer: the first answer from the PC or from any phone counts; later ones get `already-answered`.
- The answer names `factsHash` and `rev`: a card whose facts changed in between is refused (`changed`), so a yes is
  never given to something the user did not see. `rev` rises when any fact changes; `factsHash` is the SHA-256 (hex) of
  `JSON.stringify` of the fact fields with sorted keys and no secret values (protected fields only as "filled by you"),
  computed the same way by the desktop and the app window (Line I, #985 and #1012). The phone checks the hash of what it
  shows before it sends a yes.
- A card nobody answers is a no after its time (safe-agent.md 4.4), on the phone as on the PC.
- The activity log records the answer with "who: phone <name>" and the way (home, direct, relay).

**Being told.** No push service: Google's and Apple's push servers would learn when the PC needs the user, and they
need accounts and keys of ours. The phone asks for open cards while the app is open and with the background runs it
already has (Android reminders, iOS background fetch); a content-free push may be studied later as an option, off by
default.

**Tests.** Phone link tests: level and switch, `phoneMay`, `already-answered` from PC and phone at once, `changed`,
`expired`, removal while a card is open; the same requests through the relay in `relay/e2e.test.js` (the relay sees no
card text); Android and iOS show "Answer this on the PC" for a card without `phoneMay`.

## 8. Not planned

- A TURN server, WebRTC or QUIC (reasons in [phone-away.md](../phone-away.md), "Why a stream of its own"). The relay
  already carries what a TURN server would; our own STUN server is section 5.6.
- Pairing from outside the home network.
- Accounts on the relay, or anything that ties a relay id to a person.
- A relay that can read or store content, also "for debugging".

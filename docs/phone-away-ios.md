# Phones away from home on iOS: the direct UDP way

A note for the coming "away direct" path (`docs/phone-away.md`, section "Direct over UDP", on `feat/away-direct-path`,
#468): STUN to learn each side's public address and port (`stun.cloudflare.com:3478`, or StarkLLM's own reflector), the
introduction inside the pinned TLS through the relay, UDP hole punching with `SLU` probes, a small reliable stream over
the bound path, then the same 68-byte preamble and pinned TLS as the other direct ways; the relay when that fails.
Written 9 Dec 2026 as a study; built on 10 Dec 2026 (see "Built" at the end).

## Where it fits

The iPhone app already has the ways of the phone link in `Packages/StarkLink` (SwiftNIO): `HomeTransport` (TCP at home),
`DirectTransport` (TCP to a router port, with the 68-byte `PreambleHandler`), `RelayTransport` (WebSocket to the
relay), each returning a NIO `Channel` on which `PinnedTLS` (NIOSSL, the certificate pinned at pairing) and HTTP run.
The UDP way is one more `Transport`: a channel whose bytes go over the UDP stream. Everything above it (preamble,
pinned TLS, device token, levels, `pair-at-home`) stays as it is, which is the point of the design.

## APIs

| Need | iOS API | Note |
|---|---|---|
| One UDP port for STUN, probes and the stream | `DatagramBootstrap` (NIOPosix), one unconnected socket | Already a dependency. One socket can send to the reflector and to up to 4 candidates and read from any of them, which punching needs (the other side may answer from another port). |
| (alternative) | Network.framework `NWConnection(…, using: .udp)` with `NWParameters.requiredLocalEndpoint` and `allowLocalEndpointReuse`, plus an `NWListener` on the same port for answers from an unexpected port | Works, but one `NWConnection` per remote address and a listener for the rest; more moving parts than one socket, and it does not plug into the NIO pipeline the transports share. Worth it only if the NIO socket hits the NAT64 problem below. |
| STUN binding request and answer (RFC 8489, `XOR-MAPPED-ADDRESS`) | own code, about 60 lines, a NIO handler | Same bytes as `stunRequest`/`stunParse` in `desktop/udp-direct.js`; share test vectors as the answer-direction cases are shared (`frontend/tests/fixtures`). |
| HMAC-SHA256 tags, session key | CryptoKit `HMAC<SHA256>`, `HKDF<SHA256>` | iOS 13+; the app targets 17. |
| Random session id, nonces | `SystemRandomNumberGenerator` / `SecRandomCopyBytes` | |
| Reliable ordered stream (sequence numbers, ACKs, retransmission, window) | own code, a NIO `ChannelDuplexHandler` between the datagram socket and `PreambleHandler`/NIOSSL; timers with `EventLoop.scheduleTask` | A port of `Udp.kt` (about 300 lines); the same packet bytes, checked against shared fixtures. 1200-byte payloads keep packets under 1280 bytes (fine on IPv6 paths too). |
| Wi-Fi ↔ mobile data | Network.framework `NWPathMonitor` | The counterpart of Android's `ConnectivityManager`: a change forgets the direct way and tries the home addresses first, as on Android. |
| Which interface the socket uses | default route; `NWPathMonitor` tells which one | No per-interface binding needed for a first version. |

No new entitlement, capability or Info.plist key: unicast UDP to public addresses needs none (the multicast
entitlement is for multicast and broadcast only), App Transport Security does not apply to sockets, and the Local
Network prompt is not triggered because every candidate is a public address (home-network addresses are refused by the
candidate rules anyway). iCloud Private Relay does not touch an app's UDP.

## What needs care on iOS

- **IPv6-only mobile networks (NAT64).** Several carriers give the phone only IPv6 and reach IPv4 through NAT64.
  Candidates are IPv4 literals; a BSD socket cannot send to an IPv4 literal there. Each literal must go through
  `getaddrinfo` (which synthesizes the NAT64 address) before sending; Network.framework does this by itself. Apple's
  review tests apps on an IPv6-only network, so this must not break the relay or home ways either. Punching through
  NAT64 will mostly fail (it behaves like a symmetric NAT); the relay takes over, as designed.
- **Carrier NAT on mobile data.** Often symmetric: the 6 s of probes find nothing and the phone stays on the relay.
  Same as Android; the try runs after an answer through the relay, so no question waits.

## What does not work on iOS (background)

- **No stream while the app is in the background.** iOS suspends the app a few seconds after it leaves the screen
  (`beginBackgroundTask` gives up to about 30 s to finish an answer). A suspended app sends no keep-alive, so the
  routers forget the UDP mapping (30 s or more) and the stream is gone; after resuming, the socket may report errors
  (closed or not connected) and must be treated as "gone": open a new punch on demand, as Android does after 45 s of
  silence.
- **No keeping it alive.** There is no background mode for this: the VoIP push / CallKit way is only for calls and
  apps that misuse it are rejected; `UIBackgroundModes: fetch` (already used for deadline reminders) gives short,
  system-timed runs. Those runs should use the home addresses or the relay, never punching: 6 s of probes plus a
  handshake is too much of a short run that iOS may also cut.
- **Share extension and widget.** Short-lived, with tight memory: home or relay only, no punching.
- **Network changes while suspended** are not seen; on return to the foreground the path is checked once
  (`NWPathMonitor` reports the current path when started) and the direct way is tried again from scratch.

## Privacy note

With `stun.cloudflare.com` the phone's public IP address and the fact that it asks for one go to Cloudflare once per
try (no address, key or session of the PC; nothing ties the two). The app's network transparency and its App Store
privacy details should name that destination; `SOFTWARE` in the request should not say "StarkLLM" when the
reflector is a third party's. With StarkLLM's own reflector this point goes away.

## Testing (Simulator only)

- `swift test` in `Packages/StarkLink` on macOS: the STUN bytes, the probe and stream packets against shared fixtures,
  loss and reordering through a lossy fake socket, the pinned TLS over the stream to `relay/server.js`'s reflector and a
  PC on the same machine (as `RelayTests` does with Node today).
- The Simulator uses the Mac's network stack, so the app can run the whole UDP way against a PC and reflector on the Mac;
  the NAT lab (`relay/lab/nat`) can sit between them.
- Only a real iPhone shows: carrier NAT and NAT64 on mobile data, suspension in the background ending the stream, and
  Wi-Fi ↔ mobile data while an answer arrives.

## Order of work

1. STUN and packet code with shared fixtures (`swift test`).
2. The reliable stream as a NIO handler, with loss tests.
3. `UDPTransport` behind the existing `Transport` protocol; the route order as on Android (home, the direct way that
   worked, relay), the try in the background after a relay answer.
4. `NWPathMonitor` for network changes; foreground/background handling.
5. NAT64 check on an IPv6-only network (Mac's Internet Sharing "Create NAT64 Network" can stand in for a carrier).

## Built (10 Dec 2026)

- `StarkCore/Udp.swift`: the `SLU` packets, the session key, the STUN request (20 bytes, no attribute) and its answer
  (`XOR-MAPPED-ADDRESS` only). Its bytes are checked against `desktop/test/fixtures/udp-wire.json`, which the PC's
  `udp-direct.test.js` and Android's `UdpTest.kt` read too.
- `StarkCore/UdpStream.swift`: the reliable stream without I/O (the time is passed in), tested on a lossy virtual link;
  `StarkLink/UdpStreamHandler.swift` runs it in NIO.
- `StarkLink/UDPTransport.swift`: STUN only to `stun.cloudflare.com:3478` over IPv4, the candidates swapped through the
  relay (`POST /phone/v1/direct/udp`), the probes (6 s), then the preamble. The pinned TLS runs over a local socket pair
  joined to the stream (no port is opened).
- `PhoneLink`: after an answer through the relay it asks for the offer (again after two minutes, or after a network
  change) and tries the router port, then UDP; a way counts only when the PC's hello says `direct`. A PC that says
  `direct-off` (the relay's switch) offers none. The UDP way keeps its idle connection for the next request (up to 25 s,
  the PC keeps it 30 s). The app drops the direct way when it leaves the screen and looks again when it comes back.
- Tested end to end against the real PC and relay on the Mac (`UdpDirectTests`, a STUN stand-in on 127.0.0.1),
  including the relay's switch. Not built: the IPv6 punch (an IPv6-only network keeps the relay), and the NAT64 check.

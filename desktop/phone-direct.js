// Phones away from home, the direct way (docs/phone-away.md, "Direct connection"): the StarkLLM relay introduces the
// phone and this PC, and then the two try to reach each other without it. The relay stays the fallback.
//
//  * The phone asks for a direct way through a connection it already has (the relay, TLS from end to end): the PC
//    answers with a short-lived key for this phone only and the ways it can offer. Addresses and keys are therefore
//    never seen by the relay.
//  * Ways: (1) IPv6: both sides connect to each other at the same moment (TCP simultaneous open); the outgoing attempt
//    opens the firewall of the home router for exactly this phone address and port, no port is opened for others.
//    (2) A port on the home router (UPnP / NAT-PMP, port-map.js), only when the user turned it on.
//  * Before TLS, the phone shows that it holds the key: "SLD1", key id, time, a random nonce and an HMAC-SHA256 over
//    them (68 bytes). A nonce is accepted once, the time may differ by two minutes, a key lives 15 minutes and belongs
//    to one phone. Anything else is closed without an answer. The PC answers one byte (0x01) and only then does the
//    phone start TLS, so not a byte of TLS is read here.
//  * After that the connection is the same as at home: TLS with the PC's own certificate that the phone pinned at
//    pairing, the device token, the levels, the account. phonelink.js refuses a token of another phone on it.
//
// No Electron here: the network layer and the socket functions are passed in, so CI tests all of it.
'use strict';
const net = require('net');
const dgram = require('dgram');
const crypto = require('crypto');
const os = require('os');
const { classify } = require('./netguard');
const udp = require('./udp-direct');

const MAGIC = Buffer.from('SLD1', 'ascii');
const PREAMBLE = 4 + 8 + 8 + 16 + 32;     // magic, key id, time (ms), nonce, HMAC-SHA256
const ACK = 0x01;
const KEY_MS = 15 * 60 * 1000;            // a key the phone got with an offer
const KEYS_PER_DEVICE = 2;                // the one in use and the next one
const SKEW_MS = 2 * 60 * 1000;            // clocks of phone and PC may differ this much
const PREAMBLE_MS = 5000;                 // a connection has this long to show its key
const MAX_PENDING = 32;                   // connections that have not shown a key yet
const MAX_NONCES = 8192;
const PUNCH_MS = 8000;                    // how long the PC keeps trying for one phone connection
const PUNCH_TRY_MS = 1500;                // one attempt
const PUNCH_GAP_MS = 200;
const PUNCHES_PER_MINUTE = 30;            // per phone
const PUNCHES_AT_ONCE = 4;                // per phone
const PROBE_LOG_MS = 10 * 60 * 1000;
const VIRTUAL = /^(docker|br-|veth|virbr|vmnet|vboxnet|lxc|lxd|cni|flannel|podman|tailscale|zt|wg|tun|tap|utun)|vEthernet|VirtualBox|VMware|Hyper-V|WSL|Loopback|Bluetooth|Teredo|isatap/i;

const hmac = (key, data) => crypto.createHmac('sha256', key).update(data).digest();

/** The 68 bytes a phone sends first on a direct connection (the Android app builds the same, Direct.kt) */
function preamble(keyId, key, time = Date.now(), nonce = crypto.randomBytes(16)) {
  const head = Buffer.alloc(36);
  MAGIC.copy(head, 0);
  Buffer.from(keyId).copy(head, 4, 0, 8);
  head.writeBigUInt64BE(BigInt(time), 12);
  Buffer.from(nonce).copy(head, 20, 0, 16);
  return Buffer.concat([head, hmac(Buffer.from(key), head)]);
}

/** A global unicast IPv6 address (2000::/3), not documentation, 6to4 or Teredo */
function isGlobalV6(address) {
  const a = String(address || '').toLowerCase();
  if (net.isIP(a) !== 6 || a.includes('.')) return false;
  const first = parseInt(a.split(':')[0] || '0', 16);
  if ((first & 0xe000) !== 0x2000) return false;
  if (/^2001:0?db8:/.test(a) || /^2002:/.test(a) || /^2001:0{0,4}:/.test(a)) return false;
  return true;
}

/** A public IPv4 address (not private, carrier NAT 100.64/10, loopback, link-local, multicast or reserved) */
function isPublicV4(address) {
  const a = String(address || '');
  if (net.isIP(a) !== 4) return false;
  const [x, y] = a.split('.').map(Number);
  if (x === 0 || x === 10 || x === 127 || x >= 224) return false;
  if (x === 100 && y >= 64 && y <= 127) return false;
  if (x === 169 && y === 254) return false;
  if (x === 172 && y >= 16 && y <= 31) return false;
  if (x === 192 && y === 168) return false;
  return classify(a) === 'internet';
}

/** The PC's global IPv6 addresses on real adapters (no virtual machines, containers or VPNs) */
function globalV6Addresses(interfaces = os.networkInterfaces()) {
  const out = [];
  for (const [name, list] of Object.entries(interfaces || {})) {
    if (VIRTUAL.test(name)) continue;
    for (const a of list || []) {
      const v6 = a.family === 'IPv6' || a.family === 6;
      if (v6 && !a.internal && isGlobalV6(a.address) && !out.includes(a.address)) out.push(a.address);
    }
  }
  return out;
}

// The address this PC would send from to reach the phone: a UDP socket is "connected" (nothing is sent) and asked for
// its own address. Falls back to the first global address of a real adapter.
function sourceFor(address, interfaces = () => os.networkInterfaces()) {
  return new Promise((resolve) => {
    const fallback = () => resolve(globalV6Addresses(interfaces())[0] || null);
    let s;
    try {
      s = dgram.createSocket('udp6');
    } catch (e) {
      fallback();
      return;
    }
    const done = (a) => { try { s.close(); } catch (e) { /* closed */ } if (isGlobalV6(a)) resolve(a); else fallback(); };
    s.on('error', () => done(null));
    try {
      s.connect(9, address, () => {
        let a = null;
        try { a = s.address().address; } catch (e) { /* none */ }
        done(a);
      });
    } catch (e) {
      done(null);
    }
  });
}

/**
 * guard: the network layer (feature "phone_direct"); onSocket(socket, { deviceId, kind }): a connection that showed a
 * valid key (phonelink.js hands it to its TLS server); relayStun(): { url, port } when the relay announced a STUN
 * server of its own (relay/server.js, install.sh --stun), else null; peerAllowed(address): where the PC may connect to for a phone
 * (global IPv6 only; tests: loopback); connectImpl: net.connect (tests: fakes); source(address): this PC's address
 * for that phone.
 */
function createDirect({ guard, log = () => {}, now = () => Date.now(), onSocket, peerAllowed = isGlobalV6, connectImpl = net.connect,
  source = (address) => sourceFor(address), interfaces = () => os.networkInterfaces(), random = crypto.randomBytes,
  setTimer = setTimeout, clearTimer = clearTimeout, stun = null, udpPeerAllowed = undefined, createUdp = null, allowed = () => true,
  relayStun = () => null }) {
  const keys = new Map();      // key id (hex) -> { key, deviceId, expires }
  const nonces = new Map();    // nonce (hex) -> when it may be forgotten
  const punches = new Map();   // device id -> { times: [], running }
  const udpAsked = new Set();   // UDP session ids between the question and the start of punching
  const pending = new Set();   // connections that have not shown a key yet
  const outgoing = new Set();  // punch attempts in progress
  let listener = null;
  let stopped = false;
  let lastProbeLog = 0;

  function prune() {
    const t = now();
    for (const [id, k] of keys) if (k.expires < t) keys.delete(id);
    for (const [n, until] of nonces) if (until < t) nonces.delete(n);
  }

  // a connection without a valid key: listed once per 10 minutes, without its address (the list is about this PC)
  function refused(kind) {
    const t = now();
    if (t - lastProbeLog < PROBE_LOG_MS) return;
    lastProbeLog = t;
    try {
      guard.record({ feature: 'phone_direct', host: kind === 'mapped' ? 'router port (no valid key)' : 'direct connection (no valid key)',
        purpose: 'A connection without a valid key of a paired phone was closed before anything was read', method: 'IN', outcome: 'blocked', error: 'no key' });
    } catch (e) {
      // the list is not essential here
    }
  }

  /** a new key for this phone; the oldest of its keys goes when it has more than two */
  function issue(deviceId) {
    prune();
    const mine = [...keys].filter(([, k]) => k.deviceId === deviceId).sort((a, b) => a[1].expires - b[1].expires);
    while (mine.length >= KEYS_PER_DEVICE) keys.delete(mine.shift()[0]);
    const id = random(8);
    const key = random(32);
    keys.set(id.toString('hex'), { key, deviceId, expires: now() + KEY_MS });
    return { key_id: id.toString('base64url'), key: key.toString('base64url'), expires_in: Math.round(KEY_MS / 1000) };
  }

  function revoke(deviceId) {
    for (const [id, k] of keys) if (k.deviceId === deviceId) keys.delete(id);
  }

  /** the device the 68 bytes belong to, or null; a nonce counts once */
  function verify(buf) {
    if (!Buffer.isBuffer(buf) || buf.length !== PREAMBLE || !buf.subarray(0, 4).equals(MAGIC)) return null;
    prune();
    const k = keys.get(buf.subarray(4, 12).toString('hex'));
    if (!k) return null;
    const time = Number(buf.readBigUInt64BE(12));
    if (Math.abs(now() - time) > SKEW_MS) return null;
    const expected = hmac(k.key, buf.subarray(0, 36));
    if (!crypto.timingSafeEqual(expected, buf.subarray(36))) return null;
    const nonce = buf.subarray(20, 36).toString('hex');
    if (nonces.has(nonce)) return null;          // the same bytes again: a replay
    if (nonces.size >= MAX_NONCES) nonces.delete(nonces.keys().next().value);
    nonces.set(nonce, now() + 2 * SKEW_MS + 1000);
    return k.deviceId;
  }

  // The first 68 bytes of a connection, then one byte back; nothing of TLS is read here. A phone that sends more before
  // the answer breaks the protocol and is closed.
  function gate(socket, kind) {
    // allowed(): the relay's switch for direct connections (relay/relay-direct); when off, no new one starts
    if (stopped || guard.isOffline() || !allowed() || pending.size >= MAX_PENDING) {
      socket.destroy();
      return;
    }
    pending.add(socket);
    let done = false;
    let timer = null;
    const finish = () => {
      done = true;
      clearTimer(timer);
      pending.delete(socket);
      socket.removeListener('readable', onReadable);
      socket.removeListener('close', fail);
    };
    const fail = () => {
      if (done) return;
      finish();
      socket.destroy();
    };
    const onReadable = () => {
      if (done) return;
      if (socket.readableLength < PREAMBLE) {
        // nothing yet, or a part: read() with a size leaves the bytes in the buffer until all 68 are there
        if (socket.readableLength === 0) socket.read(0);
        return;
      }
      const buf = socket.read(PREAMBLE);
      if (!buf) return;
      const extra = socket.readableLength > 0;
      finish();
      const deviceId = extra ? null : verify(buf);
      if (!deviceId) {
        refused(kind);
        socket.destroy();
        return;
      }
      socket.setTimeout(0);
      socket.write(Buffer.from([ACK]));
      onSocket(socket, { deviceId, kind });
    };
    timer = setTimer(fail, PREAMBLE_MS);
    socket.on('error', fail);
    socket.on('close', fail);
    socket.on('readable', onReadable);
  }

  // One phone connection over IPv6: the PC connects to the phone's address and port from a port of its own while the
  // phone connects to that port (TCP simultaneous open). Returns this PC's address and port at once; the attempts run
  // for up to 8 seconds.
  async function punch(deviceId, address, port) {
    if (stopped || guard.isOffline()) return { error: 'offline' };
    const p = Number(port);
    if (!peerAllowed(String(address || '')) || !Number.isInteger(p) || p < 1024 || p > 65535) return { error: 'bad-address' };
    const t = now();
    const mine = punches.get(deviceId) || { times: [], running: 0 };
    mine.times = mine.times.filter((x) => t - x < 60000);
    if (mine.times.length >= PUNCHES_PER_MINUTE || mine.running >= PUNCHES_AT_ONCE) return { error: 'busy' };
    const local = await source(address);
    if (!local) return { error: 'no-ipv6' };
    mine.times.push(t);
    mine.running += 1;
    punches.set(deviceId, mine);
    const localPort = 20000 + (random(2).readUInt16BE(0) % 40000);
    const deadline = now() + PUNCH_MS;
    let finished = false;
    const end = () => {
      if (finished) return;
      finished = true;
      mine.running = Math.max(0, mine.running - 1);
    };
    // recorded once per phone connection, without the phone's address (it changes with every network)
    guard.record({ feature: 'phone_direct', host: 'paired phone (IPv6, direct)', purpose: 'Phones away from home: this PC connects to a paired phone directly (encrypted end to end, the phone shows its key first)', scheme: 'tcp', method: 'OUT' });
    const attempt = () => {
      if (stopped || finished || now() > deadline || guard.isOffline()) { end(); return; }
      let settled = false;
      let s;
      try {
        s = connectImpl({ host: address, port: p, localAddress: local, localPort, family: 6 });
      } catch (e) {
        end();
        return;
      }
      outgoing.add(s);
      const timer = setTimer(() => again(), PUNCH_TRY_MS);
      function again(e) {
        if (settled) return;
        settled = true;
        clearTimer(timer);
        outgoing.delete(s);
        try { s.destroy(); } catch (x) { /* closed */ }
        if (e && (e.code === 'EADDRINUSE' || e.code === 'EADDRNOTAVAIL')) { end(); return; }
        setTimer(attempt, PUNCH_GAP_MS);
      }
      s.once('error', again);
      s.once('connect', () => {
        if (settled) return;
        settled = true;
        clearTimer(timer);
        outgoing.delete(s);
        s.removeListener('error', again);
        end();
        gate(s, 'ipv6');
      });
    };
    attempt();
    return { host: local, port: localPort, expires_in: Math.round(PUNCH_MS / 1000) };
  }

  // ---- IPv4 through NAT over UDP (udp-direct.js) ----
  // One UDP socket for all phones, opened at the first request. The phone names a session, the key id of its offer and
  // its candidates (inside the pinned TLS through the relay); this PC learns its own public address from the STUN server,
  // answers its candidates and sends probes to the phone's at once. A stream that comes up shows the same 68 bytes as
  // the other ways (gate) and then carries the same TLS.
  // the STUN servers: the stun option, else STARKLLM_STUN ("host:port,host:port"), else the relay's own (when it
  // announced one: its name, the port it named) and then Cloudflare's (udp.DEFAULT_STUN). Read at each request, so a
  // later hello from the relay counts.
  const fromEnv = udp.parseStun(process.env.STARKLLM_STUN);
  const fixed = stun || (fromEnv.length ? fromEnv : null);
  const fromRelay = () => {
    const r = relayStun();
    if (!r || !Number.isInteger(r.port) || r.port < 1 || r.port > 65535) return null;
    try { return { host: new URL(r.url).hostname, port: r.port }; } catch (e) { return null; }
  };
  const same = (a, b) => a.host.toLowerCase() === b.host.toLowerCase() && a.port === b.port;
  const stunList = () => {
    if (fixed) return fixed;
    const own = fromRelay();
    return own ? [own, ...udp.DEFAULT_STUN.filter((d) => !same(d, own))] : udp.DEFAULT_STUN;
  };
  const isRelayStun = (server) => { const own = fromRelay(); return Boolean(own && same(own, server)); };
  let endpoint = null;
  let stunLogged = 0;
  function udpEndpoint() {
    if (endpoint) return endpoint;
    const make = createUdp || udp.createUdpEndpoint;
    endpoint = make({ role: 'pc', stun: stunList, log, now, interfaces,
      ...(udpPeerAllowed ? { peerAllowed: udpPeerAllowed } : {}),
      record: (server) => {
        // once per 10 minutes in the list: the STUN server sees this PC's public address (as any website would), nothing else
        const t = now();
        if (t - stunLogged < PROBE_LOG_MS) return;
        stunLogged = t;
        try {
          guard.record({ feature: 'phone_direct', host: server.host, port: server.port, scheme: 'udp', method: 'OUT',
            purpose: isRelayStun(server)
              ? 'Phones away from home: asks the relay\'s own STUN server how the internet sees this PC (address and port only), for a direct connection over UDP'
              : 'Phones away from home: asks a public STUN server (Cloudflare) how the internet sees this PC (address and port only), for a direct connection over UDP' });
        } catch (e) { /* the list is not essential here */ }
      },
      onStream: (stream, info) => {
        if (stopped || guard.isOffline()) { stream.destroy(); return; }
        stream.once('close', () => {
          const mine = punches.get(info.deviceId);
          if (mine && info.counted) { info.counted = false; mine.running = Math.max(0, mine.running - 1); }
        });
        gate(stream, 'udp');
      } });
    return endpoint;
  }

  async function udpPunch(deviceId, { keyId, session, candidates }) {
    if (stopped || guard.isOffline()) return { error: 'offline' };
    if (typeof session !== 'string' || !/^[0-9a-f]{16}$/.test(session)) return { error: 'bad-session' };
    let idHex;
    try { idHex = Buffer.from(String(keyId || ''), 'base64url').toString('hex'); } catch (e) { return { error: 'bad-key' }; }
    prune();
    const k = keys.get(idHex);
    if (!k || k.deviceId !== deviceId) return { error: 'bad-key' };
    let theirs = udp.cleanCandidates(candidates, udpPeerAllowed || udp.isPublicV4);
    if (!theirs.length) return { error: 'bad-address' };
    // a session id is used once: a second ask with it would leave the first attempt (and its count) behind
    if (udpAsked.has(session) || (endpoint && endpoint.taken(session))) return { error: 'bad-session' };
    const t = now();
    const mine = punches.get(deviceId) || { times: [], running: 0 };
    mine.times = mine.times.filter((x) => t - x < 60000);
    if (mine.times.length >= PUNCHES_PER_MINUTE || mine.running >= PUNCHES_AT_ONCE) return { error: 'busy' };
    mine.times.push(t);
    mine.running += 1;
    punches.set(deviceId, mine);
    udpAsked.add(session);
    const ep = udpEndpoint();
    let ours = [];
    try {
      ours = await ep.candidates();
    } catch (e) {
      log(`phone direct: udp (${e.message})`);
    }
    // never this PC's own addresses as the phone's: the PC would send its probes to itself
    theirs = theirs.filter((c) => !ours.some((o) => o.host === c.host && o.port === c.port));
    const refuse = stopped ? 'offline' : !ours.length ? 'no-address' : !theirs.length ? 'bad-address' : ep.taken(session) ? 'bad-session' : null;
    if (refuse) {
      udpAsked.delete(session);
      mine.running = Math.max(0, mine.running - 1);
      return { error: refuse === 'offline' ? 'no-address' : refuse };
    }
    guard.record({ feature: 'phone_direct', host: 'paired phone (UDP, direct)', purpose: 'Phones away from home: this PC and a paired phone send each other a few UDP packets to open a direct way (encrypted end to end, the phone shows its key first)', scheme: 'udp', method: 'OUT' });
    const info = { deviceId, kind: 'udp', counted: true };
    const started = ep.expect(session, { key: k.key, candidates: theirs, info });
    udpAsked.delete(session);
    started.then((stream) => {
      if (!stream && info.counted) { info.counted = false; mine.running = Math.max(0, mine.running - 1); }
    }, () => {});
    return { candidates: ours, expires_in: Math.round(udp.PUNCH_MS / 1000) };
  }

  // the port on the home router (UPnP / NAT-PMP) leads here; only while the user turned it on
  function listen(port = 0, host = '0.0.0.0') {
    if (listener) return Promise.resolve(listener.address().port);
    return new Promise((resolve, reject) => {
      const s = net.createServer((socket) => gate(socket, 'mapped'));
      s.maxConnections = 64;
      s.once('error', reject);
      s.listen(port, host, () => {
        s.removeListener('error', reject);
        s.on('error', (e) => log(`phone direct: ${e.message}`));
        listener = s;
        resolve(s.address().port);
      });
    });
  }

  function unlisten() {
    if (!listener) return;
    listener.close();
    listener = null;
  }

  return {
    issue,
    revoke,
    verify,
    gate,
    punch,
    udpPunch,
    // the UDP way is offered when a STUN server is configured (the phone needs one as much as the PC)
    udpAvailable: () => stunList().length > 0,
    // the STUN servers for the phone, in the offer (inside the pinned TLS): names and ports, never resolved addresses
    udpStun: () => stunList().slice(0, 3).map((x) => ({ host: x.host, port: x.port })),
    listen,
    unlisten,
    listening: () => Boolean(listener),
    listenPort: () => (listener ? listener.address().port : null),
    hasIpv6: () => globalV6Addresses(interfaces()).length > 0,
    stop() {
      stopped = true;
      unlisten();
      if (endpoint) { endpoint.stop(); endpoint = null; }
      for (const s of [...pending, ...outgoing]) { try { s.destroy(); } catch (e) { /* closed */ } }
      pending.clear();
      outgoing.clear();
      keys.clear();
      nonces.clear();
    }
  };
}

module.exports = { createDirect, preamble, isGlobalV6, isPublicV4, globalV6Addresses, sourceFor, PREAMBLE, ACK, KEY_MS, SKEW_MS };

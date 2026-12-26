// Phones away from home, directly over IPv4 through NAT (docs/phone-away.md, "Direct over UDP"): the phone and this PC
// learn their public address and port from a public STUN server (a plain binding request, RFC 8489; by default
// Cloudflare's stun.cloudflare.com:3478), swap them inside the
// pinned TLS they already share through the relay, and send each other authenticated UDP probes at the same moment
// ("hole punching"). Each side's probe opens its own router for exactly the other side's address and port. When both
// sides heard each other, a small reliable stream runs over that UDP path, and on it the same 68 bytes and the same
// pinned TLS as on the other direct ways (phone-direct.js). Where the routers do not allow it (carrier NAT, symmetric
// NAT) nothing arrives in time and the phone stays on the relay.
//
// The Android app has the same protocol (mobile/android/.../data/Udp.kt); the test vectors in
// desktop/test/udp-direct.test.js and UdpTest.kt are the same bytes.
//
// Packets ("SLU", type, 8-byte session id, body, 16-byte tag):
//   PROBE (1) / PROBE_ACK (2)   role (0 phone, 1 PC), 8 random bytes; tag = HMAC-SHA256(direct key)[0..16]
//   DATA (16)                   flags (1 = FIN), seq u32, ack u32, payload (<= 1200 bytes); tag with the session key
//   ACK (17)                    ack u32, sack u32 (bit i: packet ack+1+i arrived); tag with the session key
//   RST (19)                    tag with the session key
// The session key is HMAC-SHA256(direct key, "SLU1 data" | session id). A packet with a wrong tag, an unknown session or
// from another address than the one the session is bound to is dropped without an answer, so the UDP port says nothing
// to a scanner, and nothing can be injected into a stream without the key (the TLS inside protects it a second time).
//
// No Electron here: CI tests all of it, and the lab (relay/lab/nat) runs it between two NATed networks.
'use strict';
const dgram = require('dgram');
const dns = require('dns');
const crypto = require('crypto');
const net = require('net');
const os = require('os');
const { Duplex } = require('stream');

const MAGIC = Buffer.from('SLU', 'ascii');
const T = { PROBE: 1, PROBE_ACK: 2, DATA: 16, ACK: 17, RST: 19 };
const HEAD = 12;                 // magic, type, session id
const TAG = 16;
const MSS = 1200;                // payload of one DATA packet: 1200 + 37 + 28 bytes of IP/UDP stay under 1280
const ROLE = { phone: 0, pc: 1 };

const STUN_COOKIE = 0x2112a442;
const STUN_TRY_MS = 700;
const STUN_TRIES = 3;        // for the last server in the list
const STUN_TRIES_EARLY = 2;  // for each server before it, so a silent first server costs 1.4 s, not 2.1 s

const PROBE_FAST_MS = 100;       // a probe to each candidate this often in the first second
const PROBE_SLOW_MS = 250;       // then this often
const PUNCH_MS = 6000;           // how long both sides try
const MAX_CANDIDATES = 4;

const MAX_WINDOW = 512;          // packets in flight at most
const START_WINDOW = 16;
const MAX_OOO = 1024;            // packets kept ahead of a gap
const MIN_RTO = 200;
const MAX_RTO = 4000;
const MAX_TRIES = 9;             // a packet sent this often without an answer ends the stream
const TICK_MS = 50;
const KEEPALIVE_MS = 15000;      // an ACK when nothing was sent for this long (keeps both routers' mappings)
const DEAD_MS = 45000;           // nothing heard for this long: the path is gone
const LINGER_MS = 10000;         // a closed session still acknowledges the peer's last packets
const CLOSE_WAIT_MS = 1000;      // stop(): the longest wait for queued packets before the socket closes
const BUFFER_LIMIT = 1024 * 1024; // bytes waiting to be sent before write() waits
const READ_LIMIT = 1024 * 1024;   // bytes delivered but not read yet before the stream stops acknowledging

const hmac = (key, ...parts) => { const h = crypto.createHmac('sha256', key); for (const p of parts) h.update(p); return h.digest(); };
const sessionKey = (key, session) => hmac(key, Buffer.from('SLU1 data', 'ascii'), session);

// ---------- STUN (binding request and answer only) ----------

/** a plain binding request (20 bytes, no attributes): it names no app, so the server learns only an address and port */
function stunRequest(tid = crypto.randomBytes(12)) {
  const b = Buffer.alloc(20);
  b.writeUInt16BE(0x0001, 0);
  b.writeUInt16BE(0, 2);
  b.writeUInt32BE(STUN_COOKIE, 4);
  Buffer.from(tid).copy(b, 8, 0, 12);
  return b;
}

const isStun = (b) => b.length >= 20 && (b[0] & 0xc0) === 0 && b.readUInt32BE(4) === STUN_COOKIE;

/** The IPv4 address and port of the XOR-MAPPED-ADDRESS in a binding success answer to the transaction tid, or null
 * (MAPPED-ADDRESS alone is not taken: a middlebox may rewrite it) */
function stunParse(b, tid) {
  if (!isStun(b) || b.readUInt16BE(0) !== 0x0101) return null;
  if (tid && !b.subarray(8, 20).equals(Buffer.from(tid))) return null;
  const len = b.readUInt16BE(2);
  if (20 + len > b.length) return null;
  let i = 20;
  let mapped = null;
  while (i + 4 <= 20 + len) {
    const type = b.readUInt16BE(i);
    const alen = b.readUInt16BE(i + 2);
    const v = b.subarray(i + 4, i + 4 + alen);
    if (v.length < alen) return null;
    if (type === 0x0020 && alen === 8 && v[1] === 0x01 && !mapped) {
      const port = v.readUInt16BE(2) ^ (STUN_COOKIE >>> 16);
      const a = (v.readUInt32BE(4) ^ STUN_COOKIE) >>> 0;
      mapped = { address: [a >>> 24, (a >>> 16) & 255, (a >>> 8) & 255, a & 255].join('.'), port };
    }
    i += 4 + alen + ((4 - (alen % 4)) % 4);
  }
  return mapped;
}

// ---------- addresses ----------

/** A public IPv4 address (not a home network, carrier NAT 100.64/10, loopback, link-local, multicast or reserved) */
function isPublicV4(address) {
  const a = String(address || '');
  if (net.isIP(a) !== 4) return false;
  const [x, y, z] = a.split('.').map(Number);
  if (x === 0 || x === 10 || x === 127 || x >= 224) return false;
  if (x === 100 && y >= 64 && y <= 127) return false;
  if (x === 169 && y === 254) return false;
  if (x === 172 && y >= 16 && y <= 31) return false;
  if (x === 192 && y === 168) return false;
  if (x === 192 && y === 0 && (z === 0 || z === 2)) return false;
  if (x === 198 && (y === 18 || y === 19)) return false;
  if ((x === 198 && y === 51 && z === 100) || (x === 203 && y === 0 && z === 113)) return false;
  return true;
}

/** A candidate from the other side, or null: a literal public IPv4 address (never a name) and a port from 1024 on (no
 * well-known service port: a NAT mapping or an ephemeral port never is one) */
function cleanCandidate(c, allowed = isPublicV4) {
  if (!c || typeof c !== 'object') return null;
  const host = String(c.host || '');
  const port = Number(c.port);
  if (!allowed(host) || !Number.isInteger(port) || port < 1024 || port > 65535) return null;
  return { host, port };
}

function cleanCandidates(list, allowed = isPublicV4) {
  const out = [];
  for (const c of Array.isArray(list) ? list : []) {
    const x = cleanCandidate(c, allowed);
    if (x && !out.some((o) => o.host === x.host && o.port === x.port)) out.push(x);
    if (out.length >= MAX_CANDIDATES) break;
  }
  return out;
}

/** This machine's own public IPv4 addresses (a PC or phone without NAT): host candidates */
function hostCandidates(port, interfaces = os.networkInterfaces(), allowed = isPublicV4) {
  const out = [];
  for (const list of Object.values(interfaces || {})) {
    for (const a of list || []) {
      const v4 = a.family === 'IPv4' || a.family === 4;
      if (v4 && !a.internal && allowed(a.address) && !out.some((o) => o.host === a.address)) out.push({ host: a.address, port });
    }
  }
  return out;
}

// ---------- packets ----------

function packet(type, session, key, body = Buffer.alloc(0)) {
  const head = Buffer.alloc(HEAD);
  MAGIC.copy(head, 0);
  head[3] = type;
  Buffer.from(session).copy(head, 4, 0, 8);
  const tag = hmac(key, head, body).subarray(0, TAG);
  return Buffer.concat([head, body, tag]);
}

/** { type, session (hex), body } of a packet that starts with "SLU", or null; the tag is checked by open() */
function peek(b) {
  if (b.length < HEAD + TAG || !b.subarray(0, 3).equals(MAGIC)) return null;
  return { type: b[3], session: b.subarray(4, 12).toString('hex') };
}

/** the body when the tag is right, else null */
function open(b, key) {
  const head = b.subarray(0, HEAD);
  const body = b.subarray(HEAD, b.length - TAG);
  const tag = hmac(key, head, body).subarray(0, TAG);
  return crypto.timingSafeEqual(tag, b.subarray(b.length - TAG)) ? body : null;
}

const probeBody = (role, nonce = crypto.randomBytes(8)) => Buffer.concat([Buffer.from([role]), Buffer.from(nonce).subarray(0, 8)]);

function dataBody(seq, ack, payload, fin) {
  const b = Buffer.alloc(9 + payload.length);
  b[0] = fin ? 1 : 0;
  b.writeUInt32BE(seq >>> 0, 1);
  b.writeUInt32BE(ack >>> 0, 5);
  payload.copy(b, 9);
  return b;
}

const ackBody = (ack, sack = 0) => { const b = Buffer.alloc(8); b.writeUInt32BE(ack >>> 0, 0); b.writeUInt32BE(sack >>> 0, 4); return b; };

// ---------- the reliable stream ----------

/**
 * One reliable, ordered byte stream over a bound UDP path. send(buf) puts one packet on the wire. Retransmission on a
 * timeout (RTT measured as in RFC 6298) and when three later packets were acknowledged selectively; a window that grows
 * like TCP's and halves on loss.
 */
class UdpStream extends Duplex {
  constructor({ session, key, send, peer, now = () => Date.now(), idleMs = 0, setTimer = setInterval, clearTimer = clearInterval }) {
    super({ allowHalfOpen: false });
    this.session = Buffer.from(session);
    this.skey = sessionKey(key, this.session);
    this.sendRaw = send;
    this.now = now;
    this.remoteAddress = peer ? peer.host : undefined;
    this.remotePort = peer ? peer.port : undefined;
    this.idleMs = idleMs;
    this.nextSeq = 0;          // next sequence number to give out
    this.queue = [];           // { seq, payload, fin } not sent yet
    this.queuedBytes = 0;
    this.inflight = new Map(); // seq -> { payload, fin, sentAt, tries, retransmitted }
    this.flightBytes = 0;
    this.lastAck = 0;
    this.recoveryUntil = 0;
    this.cwnd = START_WINDOW;
    this.ssthresh = MAX_WINDOW;
    this.srtt = 0;
    this.rttvar = 0;
    this.rto = 1000;
    this.expected = 0;         // next sequence number to deliver
    this.ooo = new Map();
    this.finSeq = -1;          // our FIN's sequence number
    this.finCb = null;
    this.writeCb = null;
    this.lastSent = now();
    this.lastHeard = now();
    this.lastData = now();
    this.gotRst = false;
    this.paused = false;       // the reader is behind: nothing more is delivered or acknowledged until _read()
    this.timer = setTimer(() => this.tick(), TICK_MS);   // cleared when the stream ends
    this.clearTimer = clearTimer;
  }

  setTimeout() { return this; }    // the gate (phone-direct.js) calls it on sockets
  setNoDelay() { return this; }
  setKeepAlive() { return this; }

  out(type, body) {
    this.lastSent = this.now();
    try { this.sendRaw(packet(type, this.session, this.skey, body)); } catch { /* the socket is gone; the timer ends it */ }
  }

  _write(chunk, _enc, cb) {
    for (let i = 0; i < chunk.length; i += MSS) {
      const payload = chunk.subarray(i, Math.min(chunk.length, i + MSS));
      this.queue.push({ seq: this.nextSeq++, payload, fin: false });
      this.queuedBytes += payload.length;
    }
    this.lastData = this.now();
    this.pump();
    if (this.queuedBytes + this.flightBytes < BUFFER_LIMIT) cb();
    else this.writeCb = cb;
  }

  _final(cb) {
    this.finSeq = this.nextSeq++;
    this.queue.push({ seq: this.finSeq, payload: Buffer.alloc(0), fin: true });
    this.finCb = cb;
    this.pump();
  }

  _read() {
    if (!this.paused || this.destroyed) return;
    this.paused = false;
    this.deliver();
    if (!this.paused) this.out(T.ACK, ackBody(this.expected, this.sackOf()));
  }

  // hands the packets that are in order to the reader; stops while READ_LIMIT bytes wait unread, so the other side
  // sees no acknowledgement and slows down instead of this side buffering without end
  deliver() {
    while (this.ooo.has(this.expected)) {
      if (this.readableLength > READ_LIMIT) { this.paused = true; return; }
      const p = this.ooo.get(this.expected);
      this.ooo.delete(this.expected);
      this.expected += 1;
      if (p.payload.length) this.push(p.payload);
      if (p.fin) this.push(null);
    }
  }

  pump() {
    while (this.queue.length && this.inflight.size < Math.floor(this.cwnd)) {
      const p = this.queue.shift();
      this.queuedBytes -= p.payload.length;
      this.flightBytes += p.payload.length;
      this.inflight.set(p.seq, { payload: p.payload, fin: p.fin, sentAt: this.now(), tries: 1, retransmitted: false });
      this.out(T.DATA, dataBody(p.seq, this.expected, p.payload, p.fin));
    }
    if (this.writeCb && this.queuedBytes + this.flightBytes < BUFFER_LIMIT / 2) {
      const cb = this.writeCb;
      this.writeCb = null;
      cb();
    }
  }

  resend(seq, e) {
    e.sentAt = this.now();
    e.tries += 1;
    e.retransmitted = true;
    this.out(T.DATA, dataBody(seq, this.expected, e.payload, e.fin));
  }

  grow() {
    this.cwnd = this.cwnd < this.ssthresh ? this.cwnd + 1 : this.cwnd + 1 / this.cwnd;
    if (this.cwnd > MAX_WINDOW) this.cwnd = MAX_WINDOW;
  }

  // ack: the next packet the other side waits for; sack: bit i = packet ack + 1 + i arrived (selective ACK)
  acked(ack, sack) {
    if (ack > this.nextSeq) return;      // acknowledges what was never sent: ignored
    const t = this.now();
    let progress = false;
    const done = (seq, e) => {
      if (!e.retransmitted) this.sample(t - e.sentAt);
      this.flightBytes -= e.payload.length;
      this.inflight.delete(seq);
      this.grow();
      progress = true;
    };
    for (const [seq, e] of this.inflight) if (seq < ack) done(seq, e);
    let highest = -1;
    for (let i = 0; i < 32; i += 1) {
      if (((sack >>> i) & 1) === 0) continue;
      const seq = ack + 1 + i;
      highest = seq;
      const e = this.inflight.get(seq);
      if (e) done(seq, e);
    }
    if (ack > this.lastAck) {
      this.lastAck = ack;
      if (this.finCb && this.finSeq >= 0 && ack > this.finSeq) {
        const cb = this.finCb;
        this.finCb = null;
        cb();
      }
    }
    // a packet three or more behind one that arrived is lost: sent again (at most once per round trip)
    if (highest >= 0) {
      let lost = false;
      for (const [seq, e] of this.inflight) {
        if (seq > highest - 3) break;
        if (t - e.sentAt < Math.max(this.srtt, 20)) continue;
        this.resend(seq, e);
        lost = true;
      }
      if (lost && t >= this.recoveryUntil) {
        this.ssthresh = Math.max(4, Math.floor(this.cwnd / 2));
        this.cwnd = this.ssthresh;
        this.recoveryUntil = t + (this.srtt || 100);
      }
    }
    if (progress) this.pump();
  }

  sackOf() {
    let sack = 0;
    for (let i = 0; i < 32; i += 1) if (this.ooo.has(this.expected + 1 + i)) sack |= (1 << i);
    return sack >>> 0;
  }

  sample(rtt) {
    if (!this.srtt) { this.srtt = rtt; this.rttvar = rtt / 2; } else {
      this.rttvar = 0.75 * this.rttvar + 0.25 * Math.abs(this.srtt - rtt);
      this.srtt = 0.875 * this.srtt + 0.125 * rtt;
    }
    this.rto = Math.min(MAX_RTO, Math.max(MIN_RTO, this.srtt + 4 * this.rttvar));
  }

  /** a packet of this session that passed its tag; type and body as on the wire */
  receive(type, body) {
    if (this.destroyed) return;
    this.lastHeard = this.now();
    if (type === T.RST) { this.gotRst = true; this.destroy(Object.assign(new Error('closed by the other side'), { code: 'ECONNRESET' })); return; }
    if (type === T.ACK && body.length === 8) { this.acked(body.readUInt32BE(0), body.readUInt32BE(4)); return; }
    if (type !== T.DATA || body.length < 9) return;
    const fin = (body[0] & 1) === 1;
    const seq = body.readUInt32BE(1);
    this.acked(body.readUInt32BE(5), 0);
    const payload = body.subarray(9);
    if (payload.length) this.lastData = this.now();
    if (seq >= this.expected && seq < this.expected + MAX_OOO && !this.ooo.has(seq)) this.ooo.set(seq, { payload: Buffer.from(payload), fin });
    this.deliver();
    if (!this.paused) this.out(T.ACK, ackBody(this.expected, this.sackOf()));
  }

  tick() {
    if (this.destroyed) return;
    const t = this.now();
    if (t - this.lastHeard > DEAD_MS) { this.destroy(Object.assign(new Error('the direct path is gone'), { code: 'ETIMEDOUT' })); return; }
    if (this.idleMs && t - this.lastData > this.idleMs && !this.writableEnded && this.inflight.size === 0) { this.end(); return; }
    let lost = false;
    for (const [seq, e] of this.inflight) {
      if (t - e.sentAt < this.rto) continue;
      if (e.tries >= MAX_TRIES) { this.destroy(Object.assign(new Error('no answer on the direct path'), { code: 'ETIMEDOUT' })); return; }
      lost = true;
      this.resend(seq, e);
    }
    if (lost) {
      this.ssthresh = Math.max(4, Math.floor(this.cwnd / 2));
      this.cwnd = START_WINDOW / 4;
      this.rto = Math.min(MAX_RTO, this.rto * 2);
    }
    if (t - this.lastSent > KEEPALIVE_MS && !this.paused) this.out(T.ACK, ackBody(this.expected, this.sackOf()));
  }

  _destroy(err, cb) {
    this.clearTimer(this.timer);
    const clean = this.writableFinished && this.readableEnded;
    if (!clean && !this.gotRst) this.out(T.RST, Buffer.alloc(0));
    if (this.finCb) { const f = this.finCb; this.finCb = null; f(err || new Error('closed')); }
    if (this.writeCb) { const w = this.writeCb; this.writeCb = null; w(err || new Error('closed')); }
    if (this.onGone) this.onGone(this);
    cb(err);
  }
}

// ---------- the endpoint: one UDP socket, the STUN request, punching and the streams on it ----------

/**
 * role: 'pc' or 'phone'. stun: [{ host, port }], or a function giving that list, read at each request (each name is
 * looked up right before it is asked; only IPv4). peerAllowed(host): where probes and STUN requests may go (public IPv4;
 * tests: loopback). onStream(stream, info): a stream the other side opened (PC).
 * record(what): the network log (guard.record on the PC).
 */
function createUdpEndpoint({ role = 'pc', stun = [], peerAllowed = isPublicV4, onStream = () => {}, log = () => {}, record = () => {},
  now = () => Date.now(), lookup = dns.lookup, interfaces = () => os.networkInterfaces(), bindAddress = '0.0.0.0', bindPort = 0,
  createSocket = () => dgram.createSocket({ type: 'udp4' }), idleMs = 0, punchMs = PUNCH_MS } = {}) {
  let socket = null;
  let bound = null;
  let stopped = false;
  const sessions = new Map();     // session (hex) -> { key, skey, session, candidates, peer, stream, info, timer, resolve, reject, until }
  const lingering = new Map();    // session (hex) -> { skey, session, peer, expected, until }
  const stunWaits = new Map();    // tid (hex) -> { server: { host, port } asked, done(mapped) }

  function onMessage(b, rinfo) {
    if (stopped) return;
    const from = { host: String(rinfo.address).replace(/^::ffff:/, ''), port: rinfo.port };
    if (isStun(b)) {
      // only the answer to a transaction of ours, and only from the server it was sent to
      const tid = b.subarray(8, 20).toString('hex');
      const w = stunWaits.get(tid);
      if (w && same(from, w.server)) { const m = stunParse(b, b.subarray(8, 20)); if (m) w.done(m); }
      return;
    }
    const p = peek(b);
    if (!p) return;
    const s = sessions.get(p.session);
    if (!s) {
      const l = lingering.get(p.session);
      if (l && l.until > now() && same(from, l.peer) && p.type === T.DATA && open(b, l.skey)) send(packet(T.ACK, l.session, l.skey, ackBody(l.expected)), l.peer);
      return;
    }
    if (p.type === T.PROBE || p.type === T.PROBE_ACK) {
      const body = open(b, s.key);
      if (!body || body.length !== 9 || body[0] === ROLE[role]) return;
      if (!bindable(s, from)) return;
      if (p.type === T.PROBE) send(packet(T.PROBE_ACK, s.session, s.key, probeBody(ROLE[role])), from);
      establish(s, from);
      return;
    }
    const body = open(b, s.skey);
    if (!body) return;
    if (!s.peer) { if (!bindable(s, from)) return; establish(s, from); }
    if (!same(from, s.peer)) return;
    if (s.stream) s.stream.receive(p.type, body);
  }

  const same = (a, b) => Boolean(a && b) && a.host === b.host && a.port === b.port;

  // the first address heard from is kept; it must be one of the candidates, or the same address with another port (a
  // router that gives each destination a port of its own); once bound, nothing else is listened to
  function bindable(s, from) {
    if (s.peer) return same(from, s.peer);
    return s.candidates.some((c) => c.host === from.host);
  }

  function establish(s, from) {
    if (s.peer) return;
    s.peer = from;
    clearTimeout(s.timer);
    const stream = new UdpStream({ session: s.session, key: s.key, peer: from, now, idleMs, send: (buf) => send(buf, from) });
    s.stream = stream;
    stream.onGone = () => {
      if (sessions.get(s.id) === s) sessions.delete(s.id);
      lingering.set(s.id, { skey: stream.skey, session: s.session, peer: from, expected: stream.expected, until: now() + LINGER_MS });
      for (const [k, l] of lingering) if (l.until < now()) lingering.delete(k);
    };
    if (s.resolve) { const r = s.resolve; s.resolve = null; r(stream); }
  }

  // packets handed to the socket and not yet sent: the socket is closed only after them, because on Windows a packet
  // still queued when its socket closes is dropped (the other side would never hear a stream's last packets or reset)
  let queued = 0;
  let closing = null;   // { socket, timer } while stop() waits for the queue
  function closeNow() {
    if (!closing) return;
    const c = closing;
    closing = null;
    clearTimeout(c.timer);
    try { c.socket.close(); } catch { /* closed */ }
  }

  function send(buf, to) {
    if (!socket || stopped) return;
    queued += 1;
    socket.send(buf, to.port, to.host, () => { queued -= 1; if (closing && queued <= 0) closeNow(); });
  }

  function ensure() {
    if (socket) return bound;
    socket = createSocket();
    bound = new Promise((resolve, reject) => {
      socket.once('error', reject);
      socket.bind(bindPort, bindAddress, () => {
        socket.removeListener('error', reject);
        socket.on('error', (e) => log(`udp direct: ${e.message}`));
        resolve(socket.address().port);
      });
    });
    socket.on('message', onMessage);
    return bound;
  }

  // a name that does not resolve before the deadline counts as a server that does not answer
  function resolveHost(host, until) {
    if (net.isIP(host) === 4) return Promise.resolve(host);
    return new Promise((resolve) => {
      const timer = setTimeout(() => resolve(null), Math.max(0, until - now()));
      lookup(host, { family: 4 }, (e, a) => { clearTimeout(timer); resolve(e ? null : a); });
    });
  }

  /** this side's address and port as the first STUN server that answers sees them, or null */
  async function reflexive() {
    await ensure();
    const list = (typeof stun === 'function' ? stun() : stun) || [];
    // one budget for the whole question: 2 tries for each server but the last, 3 for the last
    const until = now() + STUN_TRY_MS * (STUN_TRIES_EARLY * Math.max(0, list.length - 1) + STUN_TRIES);
    for (const [n, server] of list.entries()) {
      if (stopped || now() >= until) break;
      const host = await resolveHost(server.host, until);
      if (!host || !peerAllowed(host)) continue;   // never a private, loopback or shared address (tests: loopback)
      record({ host: server.host, port: server.port });
      const tries = n === list.length - 1 ? STUN_TRIES : STUN_TRIES_EARLY;
      for (let i = 0; i < tries && !stopped && now() < until; i += 1) {
        const req = stunRequest();
        const tid = req.subarray(8, 20).toString('hex');
        const got = await new Promise((resolve) => {
          const timer = setTimeout(() => { stunWaits.delete(tid); resolve(null); }, STUN_TRY_MS);
          stunWaits.set(tid, { server: { host, port: server.port }, done: (m) => { clearTimeout(timer); stunWaits.delete(tid); resolve(m); } });
          send(req, { host, port: server.port });
        });
        if (got) return { host: got.address, port: got.port };
      }
    }
    return null;
  }

  /** this side's candidates: the reflexive address, then its own public addresses (no NAT) */
  async function candidates() {
    const port = await ensure();
    const out = [];
    const r = await reflexive();
    if (r && peerAllowed(r.host)) out.push(r);
    for (const h of hostCandidates(port, interfaces(), peerAllowed)) if (!out.some((o) => o.host === h.host && o.port === h.port)) out.push(h);
    return out.slice(0, MAX_CANDIDATES);
  }

  /** a session id that is running or closed less than LINGER_MS ago: never given to a second attempt */
  function taken(sessionHex) {
    if (sessions.has(sessionHex)) return true;
    const l = lingering.get(sessionHex);
    return Boolean(l && l.until > now());
  }

  // probes to every candidate of the other side until a packet of it arrives, then the stream; null after punchMs
  function punch(sessionHex, { key, candidates: theirs, info = null }) {
    if (taken(sessionHex)) return Promise.resolve(null);
    const s = { id: sessionHex, session: Buffer.from(sessionHex, 'hex'), key: Buffer.from(key), candidates: cleanCandidates(theirs, peerAllowed),
      peer: null, stream: null, info, timer: null, resolve: null };
    s.skey = sessionKey(s.key, s.session);
    sessions.set(sessionHex, s);
    const started = now();
    const done = new Promise((resolve) => { s.resolve = resolve; });
    const fire = () => {
      if (s.peer || stopped || sessions.get(sessionHex) !== s) return;
      if (now() - started > punchMs) {
        sessions.delete(sessionHex);
        if (s.resolve) { const r = s.resolve; s.resolve = null; r(null); }
        return;
      }
      for (const c of s.candidates) send(packet(T.PROBE, s.session, s.key, probeBody(ROLE[role])), c);
      s.timer = setTimeout(fire, now() - started < 1000 ? PROBE_FAST_MS : PROBE_SLOW_MS);
    };
    if (!s.candidates.length) { sessions.delete(sessionHex); return Promise.resolve(null); }
    fire();
    return done;
  }

  return {
    ensure,
    reflexive,
    candidates,
    /** PC: the phone named its session, key and candidates; the stream it opens goes to onStream(stream, info) */
    expect: (sessionHex, opts) => punch(sessionHex, opts).then((stream) => {
      if (stream) onStream(stream, opts.info);
      return stream;
    }),
    /** phone: resolves with the stream, or null when nothing came through in time */
    connect: (sessionHex, opts) => punch(sessionHex, opts),
    port: () => (socket ? socket.address().port : null),
    taken,
    sessions: () => sessions.size,
    stop() {
      if (stopped) return;
      // the streams first, while the socket still sends: each tells its other side with a reset
      for (const s of sessions.values()) { clearTimeout(s.timer); if (s.stream) s.stream.destroy(); if (s.resolve) s.resolve(null); }
      stopped = true;
      sessions.clear();
      lingering.clear();
      if (!socket) return;
      closing = { socket, timer: setTimeout(closeNow, CLOSE_WAIT_MS) };
      if (closing.timer.unref) closing.timer.unref();
      socket = null;
      if (queued <= 0) closeNow();
    }
  };
}

// Cloudflare's public STUN server (Cloudflare, Inc. already carries the relay's traffic): it sees the public address
// and port of the request, nothing else. No second server: when it does not answer, the relay is used as before.
const DEFAULT_STUN = [{ host: 'stun.cloudflare.com', port: 3478 }];

/** "host:port,host:port" (STARKLLM_STUN) -> [{ host, port }] */
function parseStun(text) {
  const out = [];
  for (const part of String(text || '').split(',')) {
    const m = part.trim().match(/^([a-z0-9.-]{1,253}):(\d{1,5})$/i);
    if (m && Number(m[2]) > 0 && Number(m[2]) < 65536) out.push({ host: m[1], port: Number(m[2]) });
  }
  return out;
}

module.exports = {
  createUdpEndpoint, UdpStream, stunRequest, stunParse, isStun, isPublicV4, cleanCandidates, hostCandidates, packet, peek, open,
  probeBody, dataBody, ackBody, sessionKey, parseStun, DEFAULT_STUN, T, MSS, PUNCH_MS, ROLE
};

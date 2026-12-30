// StarkLLM relay (docs/phone-away.md): lets a paired phone reach its PC when it is not in the home network.
//
// The relay only introduces the two and passes bytes on. The phone's connection to the PC is TLS from end to end with
// the PC's own certificate, which the phone checks against the fingerprint it scanned when pairing (as at home): the
// relay sees encrypted bytes only, never a question, an answer, a document or a device token. It keeps no content and
// writes no log of content.
//
//   PC     -> WebSocket /v1/pc?id=<pc id>          first message {"type":"auth","key":<secret>}
//             (then the relay sends {"type":"open","sid":...} for each phone)
//   PC     -> WebSocket /v1/pc-stream?id=<id>&sid= first message {"type":"auth","key":<secret>}, then the bytes
//   phone  -> WebSocket /v1/phone?id=<pc id>                                       (the bytes; TLS to the PC inside)
//
// An id is a random 128-bit value the PC makes (it is in the pairing QR code). The first PC that registers an id keeps
// it: the relay stores a SHA-256 of its secret, later registrations must show the same secret.
//
// Limits (review of 23 Nov 2026): everything is counted per PC; a phone of an unknown or offline PC is refused before
// any state is made; registrations, unauthenticated connections and buffered bytes have caps; a PC record is dropped
// when nothing uses it; errors in a handler never stop the relay.
// Registrations are counted per address (IPv4 address or IPv6 /64), per day and per wider network (IPv4 /24, IPv6 /48),
// so one caller cannot use up what everybody needs. A new id is confirmed once its PC has come back later or stayed
// connected; until then it is forgotten after a day. A confirmed id is forgotten when its PC has not been seen for
// unseenMs. A PC whose id was forgotten registers it again by itself: the id and the secret are the PC's own.
// Totals (open connections, phone streams, bytes per minute) have caps for the whole relay, so many PCs together cannot
// use up the server; the per-PC and per-address caps are far above what a home with a few PCs and phones needs.
// Close codes a PC sees: 4403 another PC has this id (or a wrong secret), 4430 try again later (a limit was reached).
'use strict';
const http = require('http');
const net = require('net');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { WebSocketServer } = require('ws');

const ID = /^[A-Za-z0-9_-]{22,64}$/;
const SECRET = /^[A-Za-z0-9_-]{32,128}$/;
const LIMITS = {
  streamsPerPc: 16,          // phone connections at the same time for one PC
  waitingPerPc: 8,           // phones waiting for their PC to answer, per PC
  waitingTotal: 2000,        // the same for all PCs together
  openPerMinute: 60,         // new phone connections per PC and minute
  pcWaitMs: 10000,           // the PC has this long to open the stream of a phone
  idleMs: 6 * 60 * 1000,     // a stream without any traffic (data or ping) is closed; longer than the phone's read timeout
  maxFrame: 1024 * 1024,     // bytes per WebSocket message
  maxBuffered: 8 * 1024 * 1024, // bytes waiting for a slow receiver before the stream is closed
  bytesPerMinute: 200 * 1024 * 1024, // per PC, both directions together
  registrationsPerAddress: 5,  // new PC ids per minute from one address
  registrationsPerMinute: 300, // new PC ids per minute, for all callers together
  maxPcs: 100000,            // registered PC ids
  unconfirmedMs: 24 * 3600 * 1000, // a new id whose PC never came back is forgotten after this
  confirmMs: 10 * 60 * 1000, // a PC that comes back or is still connected after this confirms its id
  authPending: 500,          // connections that have not shown their secret yet
  authPendingPerAddress: 20, // ... from one address
  preAuthBytes: 16 * 1024,   // bytes a connection may send before its secret is checked (the auth message is ~150)
  registrationsPerAddressDay: 30,  // new PC ids per day from one address
  registrationsPerNetworkDay: 100, // new PC ids per day from one IPv4 /24 or IPv6 /48
  unseenMs: 90 * 24 * 3600 * 1000, // a confirmed id whose PC has not connected for this long is forgotten
  connectionsTotal: 10000,   // open WebSocket connections of the whole relay
  streamsTotal: 3000,        // phone connections (waiting or streaming) of the whole relay
  pcsOnlinePerAddress: 50,   // PCs online at the same time from one address
  phonesPerAddress: 64,      // phone connections at the same time from one address (mobile networks share addresses)
  bytesPerMinuteTotal: 3 * 1024 * 1024 * 1024, // the whole relay, both directions together
  saveDelayMs: 10000,        // pcs.json is written at most this often, in the background (a lost write: the PC registers again)
};

function hash(s) {
  return crypto.createHash('sha256').update(String(s)).digest('hex');
}

function sameHash(a, b) {
  const x = Buffer.from(String(a));
  const y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

// Who is calling. Behind a proxy the address is in a header the proxy sets. It is read only from a proxy that is named:
//   RELAY_PROXIES        addresses the proxy connects from, comma separated (192.0.2.7, 172.18.0.0/16, fd00::/8); without
//                        it: loopback (a tunnel on this PC)
//   RELAY_CLIENT_HEADER  the header it sets; without it: cf-connecting-ip (Cloudflare tunnel). x-forwarded-for: its last
//                        entry. "none": no proxy, always the address of the connection
// A setting that cannot be read stops the relay with a message.
const LOOPBACK = '127.0.0.1,::1';

// "192.0.2.7:80", "[2001:db8::1]:443", "::ffff:192.0.2.7" -> the bare address, or ''
function bareAddress(text) {
  let a = String(text || '').trim().toLowerCase();
  const m = /^\[([^\]]+)\](:\d{1,5})?$/.exec(a) || /^(\d+\.\d+\.\d+\.\d+)(:\d{1,5})?$/.exec(a);
  if (m) a = m[1];
  if (!net.isIP(a) || a.includes('%')) return '';
  if (net.isIP(a) === 4) return a;
  // one form for each IPv6 address; an IPv4 address inside one ("::ffff:192.0.2.7", "::ffff:c000:207") is that address
  const six = new URL(`http://[${a}]/`).hostname.slice(1, -1);
  const m4 = /^::ffff:([0-9a-f]{1,4}):([0-9a-f]{1,4})$/.exec(six);
  if (!m4) return six;
  const [hi, lo] = [parseInt(m4[1], 16), parseInt(m4[2], 16)];
  return [hi >> 8, hi & 255, lo >> 8, lo & 255].join('.');
}

function proxySettings(env = process.env) {
  const proxies = new net.BlockList();
  const items = String(env.RELAY_PROXIES || LOOPBACK).split(',').map((x) => x.trim()).filter(Boolean);
  if (!items.length) throw new Error(`RELAY_PROXIES: "${env.RELAY_PROXIES}" names no address`);
  for (const item of items) {
    const [head, bits, more] = item.split('/');
    const a = bareAddress(head);
    const family = net.isIP(a) === 6 ? 'ipv6' : 'ipv4';
    const max = family === 'ipv6' ? 128 : 32;
    if (!a || more !== undefined || (bits !== undefined && (!/^\d{1,3}$/.test(bits) || Number(bits) > max || Number(bits) === 0))) {
      throw new Error(`RELAY_PROXIES: "${item}" is not an address (192.0.2.7) or a network (172.18.0.0/16)`);
    }
    if (bits === undefined) proxies.addAddress(a, family); else proxies.addSubnet(a, Number(bits), family);
  }
  const header = String(env.RELAY_CLIENT_HEADER || 'cf-connecting-ip').trim().toLowerCase();
  if (!/^[a-z0-9-]{1,64}$/.test(header)) throw new Error(`RELAY_CLIENT_HEADER: "${header}" is not the name of a header`);
  return { isProxy: (a) => net.isIP(a) !== 0 && proxies.check(a, net.isIP(a) === 6 ? 'ipv6' : 'ipv4'), header };
}

// The wider network of an address from addressOf: IPv4 /24, IPv6 /48.
function networkOf(address) {
  const a = String(address || '');
  if (a.includes(':')) return a.split(':').slice(0, 3).join(':') + '::/48';
  return a.split('.').slice(0, 3).join('.') + '.0/24';
}

// IPv6: one home is a /64.
function addressOf(req, settings = proxySettings()) {
  const peer = String(req.socket.remoteAddress || '');
  let a = bareAddress(peer) || peer.toLowerCase();
  if (settings.header !== 'none' && settings.isProxy(a)) a = bareAddress(String(req.headers[settings.header] || '').split(',').pop()) || a;
  if (!a.includes(':')) return a;
  const [head, tail] = a.toLowerCase().split('::');
  const left = head ? head.split(':') : [];
  const right = tail ? tail.split(':') : [];
  const full = a.includes('::') ? [...left, ...Array(Math.max(0, 8 - left.length - right.length)).fill('0'), ...right] : left;
  return full.slice(0, 4).map((x) => x.replace(/^0+(?=.)/, '')).join(':');
}

// the UDP port of the STUN responder on this server (deploy/stun-server.js), from RELAY_STUN_PORT; anything but a port
// number means none. Only a port is announced, never a host: the apps ask the relay's own name, so a relay can never
// send them to another server.
function stunPortOf(v) {
  const n = Number(v);
  return Number.isInteger(n) && n >= 1 && n <= 65535 ? n : null;
}

function createRelay({ dataDir = path.join(__dirname, 'data'), log = () => {}, now = () => Date.now(), heartbeatMs = 30000, sweepMs = 10 * 60 * 1000, proxy = proxySettings(),
  directCheckMs = 5000, stunPort = stunPortOf(process.env.RELAY_STUN_PORT) } = {}) {
  fs.mkdirSync(dataDir, { recursive: true });
  // the switch for direct connections (relay-direct off|on): the file direct-off in the data folder. PCs hear it in their
  // hello and, when it changes, in a config message; a PC that is told "off" offers no direct way, and its phones use
  // the relay. Nobody is disconnected.
  const directOffPath = path.join(dataDir, 'direct-off');
  const directAllowed = () => !fs.existsSync(directOffPath);
  let directNow = directAllowed();
  // hello and config name the STUN port only when this server runs one (install.sh --stun); unset, they stay as before
  const stunField = stunPortOf(stunPort) ? { stun: stunPortOf(stunPort) } : {};
  const keysPath = path.join(dataDir, 'pcs.json');
  let keys = {};
  if (fs.existsSync(keysPath)) {
    // a damaged file must not free every id for anyone: the relay does not start (the file was written atomically)
    keys = JSON.parse(fs.readFileSync(keysPath, 'utf8'));
  }
  // last day a PC was seen (YYYY-MM-DD: changes at most once a day per PC, so it costs few writes). Ids of an older
  // relay have none: they count as seen today.
  const dayOf = (t) => new Date(t).toISOString().slice(0, 10);
  for (const k of Object.values(keys)) if (k && !k.seen) k.seen = dayOf(now());

  // pcs.json is written atomically (temporary file, then rename) in the background, at most every saveDelayMs; a burst
  // of registrations is one write. On close and on SIGTERM what is left is written (after a write that is under way).
  // A failed write is tried again.
  const tmpPath = `${keysPath}.${process.pid}.tmp`;
  let dirty = false;
  let saveTimer = null;
  let saving = null;
  const writeNow = () => {
    clearTimeout(saveTimer);
    saveTimer = null;
    if (!dirty) return;
    dirty = false;
    fs.writeFileSync(tmpPath, JSON.stringify(keys));
    fs.renameSync(tmpPath, keysPath);
  };
  const later = () => {
    if (saveTimer || saving) return;
    saveTimer = setTimeout(() => { flush().catch(() => {}); }, LIMITS.saveDelayMs);
    saveTimer.unref();
  };
  async function flush() {
    clearTimeout(saveTimer);
    saveTimer = null;
    while (saving) await saving;
    if (!dirty) return;
    dirty = false;
    const data = JSON.stringify(keys);
    saving = fs.promises.writeFile(tmpPath, data)
      .then(() => fs.promises.rename(tmpPath, keysPath))
      .catch((e) => { dirty = true; log(`saving ids failed: ${e.message}`); })
      .finally(() => { saving = null; if (dirty) later(); });
    await saving;
  }
  const saveKeys = () => { dirty = true; later(); };
  // the last write before the process ends
  async function finish() {
    while (saving) await saving;
    writeNow();
  }

  const pcs = new Map();      // id -> { control, streams: Map(sid -> stream), waiting: Set(sid), opened: [times], bytes, minute }
  const waiting = new Map();  // sid -> { id, phone, timer }
  let registrations = [];     // { t, address } of the last minute
  let regDay = '';            // registrations of today: address -> n, network -> n (memory only, no address is stored)
  let regByAddress = new Map();
  let regByNetwork = new Map();
  let authPending = 0;
  const pendingOf = new Map(); // address -> connections that have not shown their secret yet
  let open = 0;               // open WebSocket connections
  let streamsOpen = 0;        // phone streams being piped
  const pcsOnlineOf = new Map(); // address -> PCs online
  const phonesOf = new Map();    // address -> phone connections
  const total = { minute: 0, bytes: 0 };
  const add = (map, key, n) => { const v = (map.get(key) || 0) + n; if (v > 0) map.set(key, v); else map.delete(key); };

  function pcOf(id) {
    let p = pcs.get(id);
    if (!p) { p = { control: null, streams: new Map(), waiting: new Set(), opened: [], bytes: 0, minute: 0 }; pcs.set(id, p); }
    return p;
  }
  function dropIfUnused(id) {
    const p = pcs.get(id);
    if (p && !p.control && p.streams.size === 0 && p.waiting.size === 0) pcs.delete(id);
  }

  // the PC's secret: the first one registers the id (within the caps), later ones must match.
  // Returns 0 (allowed) or the close code: 4403 not this PC's id, 4430 a limit was reached, try again later.
  function refusal(id, secret, address, mayRegister) {
    if (!ID.test(id || '') || !SECRET.test(secret || '')) return 4403;
    const h = hash(secret);
    const t = now();
    if (keys[id]) {
      if (!sameHash(keys[id].key, h)) return 4403;
      confirm(id, t);
      seen(id, t);
      return 0;
    }
    if (!mayRegister) return 4403;
    registrations = registrations.filter((x) => t - x.t < 60000);
    if (regDay !== dayOf(t)) { regDay = dayOf(t); regByAddress = new Map(); regByNetwork = new Map(); }
    const network = networkOf(address);
    if (registrations.length >= LIMITS.registrationsPerMinute
        || registrations.filter((x) => x.address === address).length >= LIMITS.registrationsPerAddress
        || (regByAddress.get(address) || 0) >= LIMITS.registrationsPerAddressDay
        || (regByNetwork.get(network) || 0) >= LIMITS.registrationsPerNetworkDay) return 4430;
    if (Object.keys(keys).length >= LIMITS.maxPcs) {
      forgetUnconfirmed();
      if (Object.keys(keys).length >= LIMITS.maxPcs) return 4430;
    }
    registrations.push({ t, address });
    add(regByAddress, address, 1);
    add(regByNetwork, network, 1);
    keys[id] = { key: h, since: new Date(t).toISOString(), unconfirmed: true, seen: dayOf(t) };
    saveKeys();
    return 0;
  }

  function seen(id, t) {
    const k = keys[id];
    if (!k || k.seen === dayOf(t)) return;
    k.seen = dayOf(t);
    saveKeys();
  }

  // an id registered before 1.1.0 has no mark: it counts as confirmed
  function confirm(id, t) {
    const k = keys[id];
    if (!k || !k.unconfirmed || t - Date.parse(k.since) < LIMITS.confirmMs) return;
    delete k.unconfirmed;
    saveKeys();
  }

  function forgetUnconfirmed() {
    const t = now();
    let gone = 0;
    for (const [id, k] of Object.entries(keys)) {
      const p = pcs.get(id);
      if (p && p.control) { confirm(id, t); seen(id, t); continue; }
      if (k.unconfirmed ? t - Date.parse(k.since) > LIMITS.unconfirmedMs
        : t - Date.parse(k.seen || dayOf(t)) > LIMITS.unseenMs) { delete keys[id]; gone += 1; }
    }
    if (gone) { saveKeys(); log(`${gone} unused id(s) forgotten`); }
    return gone;
  }

  function count(p, n) {
    const m = Math.floor(now() / 60000);
    if (p.minute !== m) { p.minute = m; p.bytes = 0; }
    if (total.minute !== m) { total.minute = m; total.bytes = 0; }
    p.bytes += n;
    total.bytes += n;
    return p.bytes <= LIMITS.bytesPerMinute && total.bytes <= LIMITS.bytesPerMinuteTotal;
  }

  function pipe(id, sid, phone, pcWs) {
    const p = pcOf(id);
    const s = { phone, pc: pcWs, timer: null };
    p.streams.set(sid, s);
    streamsOpen += 1;
    let ended = false;
    const end = (code) => {
      if (ended) return;
      ended = true;
      streamsOpen -= 1;
      clearTimeout(s.timer);
      p.streams.delete(sid);
      for (const ws of [phone, pcWs]) { try { ws.close(code); } catch { /* closed */ } }
      dropIfUnused(id);
    };
    // a frame that arrives while the stream closes does not start a new timer for a stream that has ended
    const idle = () => { clearTimeout(s.timer); if (!ended) s.timer = setTimeout(() => end(1000), LIMITS.idleMs); };
    const forward = (from, to) => (data, binary) => {
      if (!binary) return;
      if (!count(p, data.length)) return end(4429);
      // a receiver that does not read: the stream is closed instead of keeping its bytes here
      if (to.bufferedAmount > LIMITS.maxBuffered) return end(4413);
      idle();
      if (to.readyState === 1) to.send(data, { binary: true });
      return undefined;
    };
    idle();
    phone.on('message', forward(phone, pcWs));
    pcWs.on('message', forward(pcWs, phone));
    // pings keep a stream alive while the PC thinks (a large model can take minutes before its first word)
    for (const ws of [phone, pcWs]) {
      ws.on('ping', idle);
      ws.on('pong', idle);
      ws.on('close', () => end(1000));
      ws.on('error', () => end(1011));
    }
    // the phone may now start its TLS handshake
    phone.send(JSON.stringify({ type: 'ready' }));
  }

  const server = http.createServer((req, res) => {
    if (req.url === '/health') { res.writeHead(200, { 'content-type': 'text/plain' }); return res.end('ok'); }
    res.writeHead(404, { 'content-type': 'text/plain' });
    res.end('StarkLLM relay: nothing here');
  });
  const wss = new WebSocketServer({ noServer: true, maxPayload: LIMITS.maxFrame, perMessageDeflate: false });
  // connections that died without closing (a PC that went to sleep, a phone that lost its network) are found by a
  // ping every 30 s: whoever has not answered the last one is closed, so a PC is not shown online when it is gone
  wss.on('connection', (ws) => {
    open += 1;
    ws.once('close', () => { open -= 1; });
    ws.alive = true;
    ws.on('pong', () => { ws.alive = true; });
  });
  const beat = setInterval(() => {
    for (const ws of wss.clients) {
      if (!ws.alive) { ws.terminate(); continue; }
      ws.alive = false;
      try { ws.ping(); } catch { /* closed */ }
    }
  }, heartbeatMs);
  beat.unref();
  const sweep = setInterval(() => {
    try { forgetUnconfirmed(); } catch (e) { log(`sweep failed: ${e.message}`); }
  }, sweepMs);
  sweep.unref();
  const directWatch = setInterval(() => {
    const on = directAllowed();
    if (on === directNow) return;
    directNow = on;
    log(`direct connections ${on ? 'allowed' : 'turned off'} (relay-direct)`);
    for (const p of pcs.values()) { if (p.control) { try { p.control.send(JSON.stringify({ type: 'config', direct: on, ...stunField })); } catch { /* closed */ } } }
  }, directCheckMs);
  directWatch.unref();
  server.on('close', () => {
    clearInterval(beat); clearInterval(sweep); clearInterval(directWatch);
    finish().catch((e) => log(`saving ids failed: ${e.message}`));
  });

  function handleUpgrade(req, socket, head) {
    let url;
    try { url = new URL(req.url, 'http://relay'); } catch { return socket.destroy(); }
    const id = url.searchParams.get('id') || '';
    const reject = (status) => { socket.write(`HTTP/1.1 ${status}\r\nConnection: close\r\n\r\n`); socket.destroy(); };
    if (!ID.test(id)) return reject('400 Bad Request');
    if (open >= LIMITS.connectionsTotal) return reject('503 Service Unavailable');

    if (url.pathname === '/v1/pc' || url.pathname === '/v1/pc-stream') {
      const address = addressOf(req, proxy);
      const pending = pendingOf.get(address) || 0;
      if (authPending >= LIMITS.authPending || pending >= LIMITS.authPendingPerAddress) return reject('503 Service Unavailable');
      authPending += 1;
      pendingOf.set(address, pending + 1);
      let counted = true;
      const done = () => {
        if (!counted) return;
        counted = false;
        authPending -= 1;
        const n = (pendingOf.get(address) || 1) - 1;
        if (n > 0) pendingOf.set(address, n); else pendingOf.delete(address);
      };
      socket.once('close', done);   // also when the upgrade itself fails
      // the PC shows its secret in its first message (WebSocket clients cannot always send headers)
      return wss.handleUpgrade(req, socket, head, (ws) => {
        wss.emit('connection', ws, req); // the heartbeat watches it (noServer mode does not emit this by itself)
        const timer = setTimeout(() => { done(); ws.close(4401); }, 5000);
        // before the secret is checked only a small first message is taken (the frame limit is for the data streams)
        let early = 0;
        const watch = (b) => { early += b.length; if (early > LIMITS.preAuthBytes) { clearTimeout(timer); done(); socket.destroy(); } };
        socket.on('data', watch);
        ws.on('close', done);
        ws.once('message', (data, binary) => {
          clearTimeout(timer);
          socket.off('data', watch);
          done();
          try {
            let m = null;
            try { m = binary ? null : JSON.parse(String(data)); } catch { m = null; }
            if (!m || m.type !== 'auth') return ws.close(4403);
            const code = refusal(id, m.key, address, url.pathname === '/v1/pc');
            if (code) return ws.close(code);
            return pcConnected(ws, url, id, address);
          } catch (e) {
            log(`auth failed: ${e.message}`);
            try { ws.close(1011); } catch { /* closed */ }
            return undefined;
          }
        });
      });
    }

    if (url.pathname === '/v1/phone') {
      const p = pcs.get(id);
      if (!p || !p.control) return reject('404 Not Found');      // the PC is not online (or not allowed away from home)
      const t = now();
      p.opened = p.opened.filter((x) => t - x < 60000);
      const address = addressOf(req, proxy);
      if (p.opened.length >= LIMITS.openPerMinute || p.streams.size >= LIMITS.streamsPerPc
          || p.waiting.size >= LIMITS.waitingPerPc || waiting.size >= LIMITS.waitingTotal
          || (phonesOf.get(address) || 0) >= LIMITS.phonesPerAddress) return reject('429 Too Many Requests');
      if (waiting.size + streamsOpen >= LIMITS.streamsTotal) return reject('503 Service Unavailable');
      p.opened.push(t);
      add(phonesOf, address, 1);
      let counted = true;
      const uncount = () => { if (counted) { counted = false; add(phonesOf, address, -1); } };
      socket.once('close', uncount);
      return wss.handleUpgrade(req, socket, head, (phone) => {
        wss.emit('connection', phone, req);
        phone.once('close', uncount);
        const sid = crypto.randomBytes(16).toString('base64url');
        const forget = () => { if (waiting.delete(sid)) { p.waiting.delete(sid); dropIfUnused(id); } };
        const timer = setTimeout(() => { forget(); try { phone.close(4504); } catch { /* closed */ } }, LIMITS.pcWaitMs);
        waiting.set(sid, { id, phone, timer });
        p.waiting.add(sid);
        phone.on('close', () => { clearTimeout(timer); forget(); });
        // bytes of the phone before "ready" would be lost: the phone waits for "ready" before its TLS handshake
        try { p.control.send(JSON.stringify({ type: 'open', sid })); } catch { phone.close(4404); }
      });
    }
    return reject('404 Not Found');
  }

  function pcConnected(ws, url, id, address) {
    const p = pcOf(id);
    if (url.pathname === '/v1/pc') {
      if (!p.control && (pcsOnlineOf.get(address) || 0) >= LIMITS.pcsOnlinePerAddress) { dropIfUnused(id); return ws.close(4430); }
      if (p.control) { try { p.control.close(4000, 'replaced'); } catch { /* closed */ } }
      p.control = ws;
      add(pcsOnlineOf, address, 1);
      ws.on('close', () => {
        add(pcsOnlineOf, address, -1);
        if (p.control === ws) { p.control = null; log(`pc offline (${id.slice(0, 6)}…)`); }
        dropIfUnused(id);
      });
      // a PC's ping is answered: so it notices a connection that died without closing (its WebSocket does not show the
      // relay's own pings to the app)
      ws.on('message', (data, binary) => {
        if (!binary && ws.readyState === 1 && ws.bufferedAmount < 4096 && String(data) === '{"type":"ping"}') ws.send('{"type":"pong"}');
      });
      directNow = directAllowed();
      ws.send(JSON.stringify({ type: 'hello', direct: directNow, ...stunField, pong: true }));
      log(`pc online (${id.slice(0, 6)}…)`);
      return undefined;
    }
    const sid = url.searchParams.get('sid') || '';
    const w = waiting.get(sid);
    if (!w || w.id !== id) { ws.close(4404); dropIfUnused(id); return undefined; }
    waiting.delete(sid);
    p.waiting.delete(sid);
    clearTimeout(w.timer);
    return pipe(id, sid, w.phone, ws);
  }

  server.on('upgrade', (req, socket, head) => {
    try {
      handleUpgrade(req, socket, head);
    } catch (e) {
      log(`upgrade failed: ${e.message}`);
      try { socket.destroy(); } catch { /* closed */ }
    }
  });

  return { server, forgetUnconfirmed, flush, finish, stats: () => ({ ids: Object.keys(keys).length, pcs: [...pcs.values()].filter((p) => p.control).length, records: pcs.size, waiting: waiting.size, streams: [...pcs.values()].reduce((n, p) => n + p.streams.size, 0), open }) };
}

if (require.main === module) {
  const port = Number(process.env.PORT || 8787);
  const host = process.env.HOST || '127.0.0.1';
  let server;
  let relay;
  try {
    relay = createRelay({ dataDir: process.env.RELAY_DATA || path.join(__dirname, 'data'), log: (m) => console.log(new Date().toISOString(), m) });
    ({ server } = relay);
  } catch (e) {
    console.error(new Date().toISOString(), 'relay not started:', e.message);
    process.exit(1);
  }
  // a port that is taken ends the process (it must not stay alive without listening)
  server.on('error', (e) => { console.error(new Date().toISOString(), 'relay not started:', e.message); process.exit(1); });
  server.listen(port, host, () => console.log(`StarkLLM relay on ${host}:${port}`));
  // a bug in a handler must not take every PC offline
  process.on('uncaughtException', (e) => console.error(new Date().toISOString(), 'uncaught', e && e.message));
  // a stop (systemctl stop/restart) writes the ids that are still waiting for the background write
  for (const sig of ['SIGTERM', 'SIGINT']) {
    process.on(sig, () => {
      relay.finish()
        .catch((e) => console.error(new Date().toISOString(), 'saving ids failed:', e.message))
        .finally(() => process.exit(0));
    });
  }
}

module.exports = { createRelay, LIMITS, addressOf, networkOf, proxySettings, stunPortOf };

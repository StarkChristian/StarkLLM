// The phone link (docs/android-companion.md): the StarkLLM app for Android talks to StarkLLM on this PC over the home
// network. Off until the user turns it on in Settings > Phone; off again while the app is fully offline.
//
//  * The engine keeps listening on 127.0.0.1 only. This module listens on the home addresses (home-listen.js) with TLS and a self-signed
//    certificate (selfcert.js); the phone trusts it because the QR code it scanned holds the certificate's fingerprint.
//  * Pairing: Settings > Phone shows a QR code with the PC's addresses, the port, that fingerprint and a one-time code
//    (5 minutes, single use). The phone trades the code for a device token; only a hash of the token is kept here.
//  * Every request needs a device token and must be on the allow-list (ALLOWED) at the phone's level (LEVELS: ask,
//    work, manage; set per phone in Settings > Phone): chat, workspaces, documents, upload, inbox, deadlines, brief,
//    hints, models, dictation. No engine settings, backup, protection, model downloads, tools or system calls. A phone
//    question stays on the PC: a chat request cannot pick an online provider, web search or one of Ollama's cloud
//    models, and the list of models the phone sees has no cloud models. Phones at "manage" may also run a
//    few actions of the desktop app (PHONE_ACTIONS: back up now, go fully offline).
//  * Only devices of the home network (and this PC) may connect. Every phone connection is recorded by the network
//    layer (netguard.js, feature "phone_link") and refused while the app is fully offline.
//
// No Electron here: the network layer, the engine address and the session are passed in, so CI tests all of it.
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const http = require('http');
const https = require('https');
const net = require('net');
const { idleExpired, sessionDue } = require('./phone-keep');
const { createCertKeeper } = require('./pin-rollover');
const { classify } = require('./netguard');
const { createPairConfirm, matchCode, validNonce } = require('./pair-confirm');
const { homeAddresses } = require('./home-network');
const { createHomeListeners } = require('./home-listen');
const phoneChat = require('./phone-chat');
const { newRelayId, wantedIds, createRelayPool, giveOwnIds, relayCheck, relayTell, renewRefused } = require('./phone-relay-ids');
const { pairingUri } = require('./pairing-uri');
const { isCloudModel } = phoneChat;

const FIRST_PORT = 47615;
const PORT_TRIES = 10;
const PAIR_MS = 5 * 60 * 1000;
const MAX_DEVICES = 10;
const FAILURES_BEFORE_BLOCK = 20;
const BLOCK_MS = 10 * 60 * 1000;
const SMALL_BODY = 1024 * 1024;        // chat questions and pairing requests are read whole; uploads are streamed
const MAX_UPLOAD = 110 * 1024 * 1024;  // a document (the engine refuses more than 100 MB) with its form fields
const MAX_VOICE = 25 * 1024 * 1024;    // a dictation: the engine reads it whole into memory
const LOGIN_WEIGHT = 4;                // a wrong password counts as 4 failures: an address is blocked after 5
const PROBE_LOG_MS = 10 * 60 * 1000;   // a device without a pairing is listed once per 10 minutes and address
const DEVICE_HEADER = 'x-starkllm-device';

// What a phone may do, set per phone in Settings > Phone (owner's plan 2026-11-18, "permission like the Claude app"):
//   ask    - read workspaces, chats, documents, inbox and deadlines; ask questions; dictate; report an answer (the default of a new pairing)
//   work   - also send documents and photos, delete chats, mark deadlines done
//   manage - also run actions on this PC: back up now, go fully offline (PHONE_ACTIONS)
const LEVELS = ['ask', 'work', 'manage'];
const DEFAULT_LEVEL = 'ask';          // a new pairing; a phone paired before levels existed keeps "work"
const atLeast = (level, needed) => LEVELS.indexOf(level) >= LEVELS.indexOf(needed);

// What a paired phone may ask the engine, and the level it needs. Everything else gets 404.
const ALLOWED = [
  ['GET', /^\/api\/v1\/auth\/me$/, 'ask'],
  ['POST', /^\/api\/v1\/auth\/login$/, 'ask'],
  ['GET', /^\/api\/v1\/workspaces\/?$/, 'ask'],
  ['GET', /^\/api\/v1\/chat\/sessions?\/\d+$/, 'ask'], // a workspace's chats, one chat
  ['POST', /^\/api\/v1\/chat\/sessions\/\d+$/, 'ask'],
  ['GET', /^\/api\/v1\/chat\/messages\/\d+$/, 'ask'],
  ['GET', /^\/api\/v1\/chat\/models$/, 'ask'],
  ['POST', /^\/api\/v1\/chat\/?$/, 'ask'],
  ['POST', /^\/api\/v1\/chat\/stop$/, 'ask'], // the phone's own answers only (phone-chat.js)
  ['POST', /^\/api\/v1\/voice\/(transcribe|again|done)$/, 'ask'], // again: in another language; done: the engine drops the sound
  ['GET', /^\/api\/v1\/documents\/\d+$/, 'ask'],
  ['GET', /^\/api\/v1\/documents\/\d+\/documents\/\d+\/status$/, 'ask'],
  ['GET', /^\/api\/v1\/dashboard\/(home|inbox|inbox\/count|deadlines|system-status)$/, 'ask'],
  ['PUT', /^\/api\/v1\/chat\/message\/\d{1,12}\/report$/, 'ask'], // "Report this answer": a mark kept on this PC
  ['DELETE', /^\/api\/v1\/chat\/message\/\d{1,12}\/report$/, 'ask'],
  ['GET', /^\/api\/v1\/(brief(\/ahead)?|hints)$/, 'ask'], // the brief, its next 30 days, the hints: read only
  ['POST', /^\/api\/v1\/chat\/save-partial$/, 'work'],
  ['DELETE', /^\/api\/v1\/chat\/session\/\d+$/, 'work'],
  ['POST', /^\/api\/v1\/documents\/\d+\/upload(-pages)?$/, 'work'], // upload-pages: the photos of one letter as one PDF
  ['POST', /^\/api\/v1\/photo-quality\/check$/, 'work'], // and a small copy of a photo before it
  ['PUT', /^\/api\/v1\/dashboard\/deadlines\/done$/, 'work']
];
// Actions on this PC itself (not the engine), for phones at the level "manage": POST /phone/v1/actions/<name>
const PHONE_ACTIONS = ['backup-now', 'go-offline'];
const CHAT = /^\/api\/v1\/chat\/?$/;
const STOP = /^\/api\/v1\/chat\/stop$/;
const MODELS = /^\/api\/v1\/chat\/models$/;
const LOGIN = /^\/api\/v1\/auth\/login$/;
const UPLOAD = /^\/api\/v1\/documents\/\d+\/upload(-pages)?$/;
const VOICE = /^\/api\/v1\/voice\/transcribe$/;
// the session is the one of this PC for that phone, never one the phone sends; the length is the one of what was read
const FORWARDED_HEADERS = ['content-type', 'accept', 'accept-language', 'x-starkllm-calendar'];
const WITH_BODY = new Set(['POST', 'PUT', 'PATCH']);
const ENGINE_SILENT_MS = Number(process.env.STARKLLM_PHONE_SILENT_MS) || 6 * 60 * 1000;

// An answer the engine breaks off ends the phone's answer too (else the phone waits for its own limit): before the first
// byte as an error, after it by closing the connection, so that it is not taken for a whole answer.
function endWith(up, res) {
  const broken = () => {
    if (up.complete || res.writableEnded) return;
    if (res.headersSent) res.destroy();
    else send(res, 502, { error: 'engine-not-reached' });
  };
  for (const e of ['error', 'aborted', 'close']) up.on(e, broken);
}
const HOP_HEADERS = new Set(['connection', 'keep-alive', 'transfer-encoding', 'upgrade', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailer', 'set-cookie']);

// The level an engine call needs, or null when no phone may make it
const neededLevel = (method, pathname) => ALLOWED.find(([m, re]) => m === method && re.test(pathname))?.[2] ?? null;
const isAllowed = (method, pathname) => neededLevel(method, pathname) !== null;

// The largest body a phone may send with an engine call
function bodyLimit(pathname) {
  if (UPLOAD.test(pathname)) return MAX_UPLOAD;
  if (VOICE.test(pathname)) return MAX_VOICE;
  return SMALL_BODY;
}

const levelOf = (device) => (LEVELS.includes(device && device.level) ? device.level : 'work');

const plainAddress = (a) => String(a || '').replace(/^::ffff:/i, '');
const hash = (s) => crypto.createHash('sha256').update(String(s)).digest();
const sameSecret = (a, b) => crypto.timingSafeEqual(hash(a), hash(b));
const cleanName = (s) => String(s || '').replace(/[\u0000-\u001f\u007f]/g, '').trim().slice(0, 60);

function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (c) => {
      size += c.length;
      if (size > limit) {
        reject(Object.assign(new Error('too large'), { status: 413 }));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

function send(res, status, body) {
  if (res.headersSent) {
    res.destroy();
    return;
  }
  const text = JSON.stringify(body);
  res.writeHead(status, { 'content-type': 'application/json', 'content-length': Buffer.byteLength(text), 'cache-control': 'no-store' });
  res.end(text);
}

/**
 * dir: folder for phone-link.json and the certificate; guard: the network layer (netguard.js);
 * getApi(): { url, token } of the engine on this PC (token: the local user's session, or null when accounts exist);
 * refreshToken(): signs in the local user again (after the engine said 401).
 * sessionFor(user): the session of that account in the PC's window, or null (a phone paired while that account was
 * signed in on the PC uses it); sessionExpired(user): the engine refused it (401). renewSession(session) -> a new one.
 * seal(text) -> string / unseal(string) -> text, or a promise of them: the key store of the computer (safeStorage: DPAPI
 * on Windows, the Keychain on macOS, read off the main thread) for each phone's own session in phone-link.json and the
 * certificate's key; without it the session stays in memory only.
 * relayUrl: the StarkLLM relay for phones away from home (docs/phone-away.md); createRelay: phone-relay.js (tests).
 * createDirect: phone-direct.js (the direct way for phones away from home, the relay stays the fallback); portMapper:
 * port-map.js (a port on the home router, only when the user turns it on); directListenHost: where that port listens.
 * pcStatus(): what the desktop app knows about this PC for the phone (backup, protection); no secrets. locked(): the app lock is on.
 * actions: { name: async () => result } for PHONE_ACTIONS, run for phones at the level "manage". createConfirm: pair-confirm.js (tests).
 */
function createPhoneLink({ dir, guard, getApi, answerHold = () => {}, engineReady = async () => true, locked = () => false, refreshToken = async () => {}, sessionFor = () => null, sessionExpired = () => {}, renewSession = null, seal = null, unseal = null, relayUrl = '', createRelay = null, log = () => {}, version = '', pcName = require('./computer-name').computerName(),
  interfaces = () => os.networkInterfaces(), now = () => Date.now(), firstPort = FIRST_PORT, listenHost = '127.0.0.1',
  remoteAllowed = (address) => ['lan', 'this_pc'].includes(classify(plainAddress(address))), onChange = () => {},
  pcStatus = () => ({}), actions = {}, createDirect = null, portMapper = null, directListenHost = '0.0.0.0', createConfirm = createPairConfirm, createHome = createHomeListeners }) {
  const statePath = path.join(dir, 'phone-link.json');
  let state = { enabled: false, port: null, devices: [] };
  try {
    const saved = JSON.parse(fs.readFileSync(statePath, 'utf8'));
    state = { enabled: saved.enabled === true, port: Number(saved.port) || null, devices: Array.isArray(saved.devices) ? saved.devices : [],
      away: saved.away === true, relay: saved.relay && typeof saved.relay.id === 'string' ? saved.relay : null,
      direct: saved.direct !== false, portMap: saved.portMap === true, directPort: Number(saved.directPort) || null };
  } catch { /* first use: off */ }
  let server = null;
  let port = null;
  let fingerprint = null;
  let lastError = null;
  let pairing = null;            // { code, expires, failures }
  const confirm = createConfirm({ onChange: () => onChange() });   // the click in Settings > Phone (pair-confirm.js)
  const home = createHome ? createHome({ interfaces, log, onChange: () => onChange() }) : null;   // home-listen.js
  const reachable = () => (home ? home.addresses() : homeAddresses(interfaces()));   // where phones at home reach this PC
  const sockets = new Map();     // open TLS connection -> device id (once it showed a token)
  const rawSockets = new Set();  // every open connection, also during the handshake (closed by stop())
  const failures = new Map();    // address -> { count, until }
  const relayedSockets = new WeakMap();   // relayed socket -> the phone whose relay id it came on (phone-relay-ids.js)
  // the relay's switch for direct connections (relay/relay-direct): when off, no new direct way is offered or accepted;
  // connections that are up stay up, and the phones use the relay for everything new, until the relay says otherwise
  let relayAllowsDirect = true;
  const relays = createRelayPool({ createRelay: (o) => createRelay(o), opts: { url: relayUrl, localPort: () => port, guard, log },
    onState: () => onChange(),
    onRegistered: (id) => { const d = state.devices.find((x) => x.relay && x.relay.id === id); if (d && !d.relay.registered) { d.relay.registered = true; save(); } },
    onRefused: (id) => { if (renewRefused(state.devices, id)) { log('phone relay: a phone gets a new relay id'); save(); setTimeout(syncRelay, 0); } },
    onDirect: (on) => {
      if (on === relayAllowsDirect) return;
      relayAllowsDirect = on;
      log(`phone direct: ${on ? 'allowed again by the relay' : 'turned off by the relay (new phone connections go through the relay)'}`);
      onChange();
    } });
  const fromRelay = (socket) => Boolean(socket) && ['127.0.0.1', '::1'].includes(plainAddress(socket.remoteAddress)) && relays.isRelayedPort(socket.remotePort);
  const isRelayed = (socket) => Boolean(socket) && relayedSockets.has(socket);
  const relayOn = () => Boolean(server && state.away && relayUrl && createRelay && !guard.isOffline());
  function syncRelay() {
    const on = relayOn();
    if (on && giveOwnIds(state.devices)) save();
    relays.sync(on ? wantedIds(state.relay, state.devices) : []);
    relays.register(on ? state.devices.filter((d) => d.relay && !d.relay.registered).map((d) => d.relay) : []);
    syncDirect();
  }

  // phones away from home, the direct way (phone-direct.js): connections that showed a valid key of a phone go to the
  // same TLS server as at home; they are told apart by their address and port, like the relayed ones
  let direct = null;
  const directPeers = new Map();        // "address|port" of a raw connection -> { deviceId, kind }
  const directSockets = new WeakMap();  // TLS connection -> { deviceId, kind }
  const gatedRaw = new WeakSet();       // raw connections that showed a valid key (from outside the home network)
  let mapState = 'off';
  let mapping = null;                   // { externalHost, externalPort, protocol }
  let mapJob = Promise.resolve();
  const peerKey = (socket) => `${plainAddress(socket.remoteAddress)}|${socket.remotePort}`;
  const directOf = (socket) => (socket && directSockets.get(socket)) || null;
  const directWanted = () => Boolean(server && createDirect && state.away && state.direct !== false && state.devices.some((d) => d.away) && !guard.isOffline());
  function syncDirect() {
    const wanted = directWanted();
    if (wanted && !direct) {
      direct = createDirect({ guard, log, now, allowed: () => relayAllowsDirect, relayStun: () => (relays.stunPort() ? { url: relayUrl, port: relays.stunPort() } : null),
        onSocket: (raw, info) => {
          if (!server) { raw.destroy(); return; }
          if (info.kind === 'udp') { bridgeUdp(raw, info); return; }
          const key = peerKey(raw);
          directPeers.set(key, info);
          raw.once('close', () => directPeers.delete(key));
          gatedRaw.add(raw);
          server.emit('connection', raw);
        } });
    } else if (!wanted && direct) {
      direct.stop();
      direct = null;
      for (const [socket] of sockets) if (directOf(socket)) socket.destroy();
    }
    syncPortMap();
  }
  // A stream over UDP (udp-direct.js) that showed a valid key reaches the TLS server like the relayed connections do:
  // through a connection of its own to 127.0.0.1, whose port says which phone it belongs to. An end on one side ends the
  // other after its last byte (the stream still delivers what it holds); an error ends both at once.
  function bridgeUdp(stream, info) {
    const b = net.connect({ host: '127.0.0.1', port: server.address().port });
    let key = null;
    let grace = null;
    const forget = () => { if (key) { directPeers.delete(key); key = null; } };
    const fail = () => {
      forget();
      clearTimeout(grace);
      stream.destroy();
      b.destroy();
    };
    b.once('connect', () => {
      key = `127.0.0.1|${b.localPort}`;
      directPeers.set(key, info);
      stream.pipe(b);
      b.pipe(stream);
    });
    b.on('error', fail);
    stream.on('error', fail);
    stream.on('close', () => { forget(); clearTimeout(grace); b.destroy(); });
    // the TLS server closed: the stream sends what is left and its end; a phone that never ends its side is let go
    b.on('close', () => {
      forget();
      grace = setTimeout(() => stream.destroy(), 30000);
      if (grace.unref) grace.unref();
    });
  }
  // the port on the home router: only while the user wants it and the direct way is on
  function syncPortMap() {
    mapJob = mapJob.then(async () => {
      const wanted = Boolean(direct && portMapper && state.portMap);
      if (wanted && !mapping) {
        mapState = 'mapping';
        onChange();
        const d = direct;
        try {
          const p = await d.listen(state.directPort || 0, directListenHost);
          if (state.directPort !== p) { state.directPort = p; save(); }
          const r = await portMapper.map(p, p);
          if (r && !r.error && direct === d && state.portMap) {
            mapping = r;
            mapState = 'mapped';
          } else {
            if (r && !r.error) await portMapper.unmap();
            d.unlisten();
            mapState = (r && r.error) || 'off';
          }
        } catch (e) {
          log(`phone direct: no port on the router (${e.code || e.message})`);
          d.unlisten();
          mapState = 'unavailable';
        }
        onChange();
      } else if (!wanted && (mapping || mapState !== 'off')) {
        const had = mapping;
        mapping = null;
        if (direct) direct.unlisten();
        if (had && portMapper) {
          try { await portMapper.unmap(); } catch { /* the lease ends by itself */ }
        }
        mapState = 'off';
        onChange();
      }
    }).catch((e) => log(`phone direct: ${e.message}`));
    return mapJob;
  }
  const probes = new Map();      // address -> when a device without a pairing from there was last listed

  function save() {
    try {
      fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(statePath, JSON.stringify(state, null, 2));
    } catch (e) {
      log(`phone link: settings not saved (${e.message})`);
    }
  }

  // the key sealed by the key store of the computer where it has one (phone-keep.js); renewed without pairing again (pin-rollover.js)
  const keys = createCertKeeper({ dir, seal, unseal, log, now, devices: () => state.devices, onSwitch: () => { if (server) { stop(); start(); } } });

  const blocked = (address) => {
    const f = failures.get(address);
    return Boolean(f && f.until > now());
  };
  const failed = (address, weight = 1) => {
    const f = failures.get(address) || { count: 0, until: 0 };
    f.count += weight;
    if (f.count >= FAILURES_BEFORE_BLOCK) {
      f.until = now() + BLOCK_MS;
      f.count = 0;
      log(`phone link: ${address} blocked for 10 minutes after repeated wrong codes or passwords`);
    }
    failures.set(address, f);
    // many different keys (random tokens through the relay): the oldest are forgotten
    if (failures.size > 2048) failures.delete(failures.keys().next().value);
  };

  // A device without a pairing (or with a removed one) is listed in Settings > Privacy & network as refused, at most
  // once per 10 minutes and address, so someone trying the port on the home network is visible.
  function probed(address) {
    const t = now();
    if (t - (probes.get(address) || 0) < PROBE_LOG_MS) return;
    if (probes.size > 256) probes.clear();
    probes.set(address, t);
    try {
      guard.record({ feature: 'phone_link', host: address, purpose: 'A device without a pairing tried the phone link', method: 'IN', scheme: 'https', outcome: 'blocked', error: 'not paired' });
    } catch {
      // the list is not essential here
    }
  }

  function deviceFor(token) {
    if (!token) return null;
    const h = hash(token).toString('hex');
    return state.devices.find((d) => d.tokenHash && d.tokenHash.length === h.length && crypto.timingSafeEqual(Buffer.from(d.tokenHash), Buffer.from(h))) || null;
  }

  function seen(device) {
    const t = now();
    if (!device.lastSeen || t - Date.parse(device.lastSeen) > 60 * 1000) {
      device.lastSeen = new Date(t).toISOString();
      save();
    }
  }

  async function pair(req, res, address) {
    let body;
    try {
      body = JSON.parse((await readBody(req, 4096)).toString('utf8') || '{}');
    } catch (e) {
      return send(res, e.status || 400, { error: 'bad-request' });
    }
    if (!pairing || pairing.expires < now()) {
      pairing = null;
      return send(res, 410, { error: 'pairing-closed' });
    }
    // A wrong code blocks only the address that sent it (after 20). It does not close the pairing: with a 128-bit
    // code that would protect nothing, and anyone on the network could close the pairing of the person at the PC.
    if (typeof body.code !== 'string' || !sameSecret(body.code, pairing.code)) {
      failed(address);
      return send(res, 401, { error: 'wrong-code' });
    }
    // the person at the PC allows it first (pair-confirm.js); the phone's request stays open meanwhile
    const held = pairing;
    const nonce = validNonce(body.nonce) ? body.nonce : '';
    const outcome = await confirm.ask({ name: cleanName(body.name) || 'Phone', match: nonce ? matchCode(held.code, fingerprint, nonce) : '', res });
    if (outcome === 'busy') return send(res, 409, { error: 'pairing-busy' });
    if (outcome === 'gone' || res.destroyed) return undefined;           // the phone left: nothing is stored, the code stays
    if (pairing === held) pairing = null;
    if (outcome !== 'allow') return send(res, outcome === 'timeout' ? 410 : 403, { error: `pairing-${outcome === 'timeout' ? 'timeout' : 'refused'}` });
    const user = held.user || '';
    const session = held.session || '';
    const relayId = held.relay;
    const replacing = typeof body.replaces === 'string' && typeof body.replaces_token === 'string' && deviceFor(body.replaces_token);
    if (state.devices.length >= MAX_DEVICES && !(replacing && replacing.id === body.replaces)) {
      onChange();
      return send(res, 409, { error: 'too-many-devices' });
    }
    // the same phone pairing again: it proves its earlier pairing with that pairing's token, and the new entry replaces it
    const earlier = typeof body.replaces === 'string' && typeof body.replaces_token === 'string' ? deviceFor(body.replaces_token) : null;
    const replaced = earlier && earlier.id === body.replaces && (earlier.user || '') === user ? earlier : null;
    const token = crypto.randomBytes(32).toString('base64url');
    const at = new Date(now()).toISOString();
    const device = { id: crypto.randomBytes(8).toString('hex'), name: cleanName(body.name) || 'Phone', created: at, lastSeen: at,
      tokenHash: hash(token).toString('hex'), level: replaced ? levelOf(replaced) : DEFAULT_LEVEL, ...(user ? { user } : {}),
      ...(replaced && replaced.away ? { away: true } : {}), ...(relayId ? { relay: relayId } : {}) };
    keepSession(device, session);
    if (replaced) {
      state.devices = state.devices.filter((d) => d.id !== replaced.id);
      memorySessions.delete(replaced.id);
      for (const [socket, deviceId] of sockets) if (deviceId === replaced.id) socket.destroy();
    }
    state.devices.push(device);
    save();
    syncRelay();
    log(`phone link: "${device.name}" paired${replaced ? ' again (replaces its earlier pairing)' : ''}`);
    onChange();
    return send(res, 200, { device_id: device.id, token, pc_name: pcName, version, level: device.level });
  }

  // POST /phone/v1/actions/<name>: an action on this PC (level "manage"). The answer comes before the action takes
  // effect where the action closes the link itself (going fully offline).
  async function runAction(res, name, device) {
    const fn = PHONE_ACTIONS.includes(name) ? actions[name] : null;
    if (!fn) return send(res, 404, { error: 'not-available-on-phone' });
    log(`phone link: "${device.name}" asked for "${name}"`);
    if (name === 'go-offline') {
      send(res, 202, { ok: true, action: name });
      setTimeout(() => Promise.resolve().then(fn).catch((e) => log(`phone link: ${name} failed (${e.message})`)), 300);
      return undefined;
    }
    try {
      const result = await fn();
      return send(res, 200, { ok: !(result && result.ok === false), action: name, result: result || null });
    } catch (e) {
      log(`phone link: ${name} failed (${e.message})`);
      return send(res, 500, { error: 'action-failed', message: String(e.message || e).slice(0, 200) });
    }
  }

  // the engine session for this phone: its own account's (paired while that account was signed in on the PC), else the
  // local user's (one account on the PC). Never another account's.
  // each phone's own session (POST /auth/phone-session): sealed in phone-link.json, or in memory without the
  // key store of the computer; it outlives restarts and closed windows until the account signs out here or its password changes
  const memorySessions = new Map();
  // in memory at once; sealed into phone-link.json as soon as the key store has sealed it (a moment later on a Mac)
  function keepSession(device, session) {
    if (!session) return;
    device.sessionAt = new Date(now()).toISOString();
    memorySessions.set(device.id, session);
    if (!seal) return log("phone link: the phone keeps its own session in memory only (until StarkLLM closes)");
    Promise.resolve().then(() => seal(session)).then((sealed) => {
      if (memorySessions.get(device.id) !== session || !state.devices.includes(device)) return; // replaced or removed meanwhile
      device.session = sealed;
      save();
      log("phone link: the phone keeps its own session, sealed by the key store of this computer");
    }, (e) => log(`phone link: the session is kept in memory only (${e.message})`));
  }
  // the sealed sessions are opened before the link listens (openSessions); one the key store could not open then is
  // tried again in the background, for the next request
  const opening = new Map();
  function openSession(device) {
    if (memorySessions.has(device.id) || !device.session || !unseal) return Promise.resolve();
    if (!opening.has(device.id)) {
      const sealed = device.session; // signed out meanwhile: what it opens is not used
      opening.set(device.id, Promise.resolve().then(() => unseal(sealed)).then((s) => { if (device.session === sealed && !memorySessions.has(device.id)) memorySessions.set(device.id, s); },
        (e) => log(`phone link: a sealed session could not be read (${e.message})`)).finally(() => opening.delete(device.id)));
    }
    return opening.get(device.id);
  }
  function deviceSession(device) {
    if (!memorySessions.has(device.id)) openSession(device);
    return memorySessions.get(device.id) || null;
  }
  // the phone's own session is renewed while the phone is used, one renewal at a time (phone-keep.js, sessionDue)
  const renewing = new Set();
  function renew(device) {
    const old = renewSession && !renewing.has(device.id) && sessionDue(device, now()) ? deviceSession(device) : null;
    if (!old) return;
    renewing.add(device.id);
    Promise.resolve().then(() => renewSession(old)).then((fresh) => {
      if (fresh && state.devices.includes(device)) { memorySessions.delete(device.id); keepSession(device, fresh); save(); }
    }, () => {}).finally(() => renewing.delete(device.id));
  }
  function dropSession(device) {
    memorySessions.delete(device.id);
    if (device.session) {
      delete device.session;
      save();
    }
  }

  function apiFor(device) {
    const api = getApi() || {};
    if (!device || !device.user) return api;
    const mine = deviceSession(device);
    const own = mine || sessionFor(device.user);
    return { url: api.url, token: own || (device.user === 'local' ? api.token : null), user: device.user, own: Boolean(own), mine: Boolean(mine), device };
  }

  async function forward(req, res, url, address, device) {
    const api = apiFor(device);
    // a phone's session goes to our own engine only (engine-trust.js)
    if (!api.url || !(await engineReady())) return send(res, 503, { error: 'engine-not-ready' });
    const limit = bodyLimit(url.pathname);
    if (Number(req.headers['content-length']) > limit) return send(res, 413, { error: 'too-large' });
    // what the phone sends is read whole and sent on with its length: how it was framed by the phone never reaches the engine
    const hasBody = req.headers['transfer-encoding'] !== undefined || Number(req.headers['content-length'] || 0) !== 0;
    if (hasBody && !WITH_BODY.has(req.method)) {
      send(res, 400, { error: 'bad-request' });
      return req.destroy();
    }
    const target = new URL(api.url);
    // the engine answers a phone's question only with a model on this PC (backend/app/core/netguard.py, check_model): the
    // name alone does not say where a model runs, and a question without a model uses the account's default
    const headers = { 'x-starkllm-phone': '1' };
    for (const h of FORWARDED_HEADERS) if (req.headers[h] !== undefined) headers[h] = req.headers[h];
    const injected = Boolean(api.token);
    if (injected) headers.authorization = `Bearer ${api.token}`;
    let body = null;
    let model = null;
    if (req.method === 'POST' && CHAT.test(url.pathname)) {
      try {
        const data = phoneChat.question(device, await readBody(req, SMALL_BODY));
        model = data.model;
        body = Buffer.from(JSON.stringify(data));
      } catch (e) {
        return send(res, e.status || 400, { error: 'bad-request' });
      }
      if (isCloudModel(model)) return send(res, 403, { error: 'cloud-model-not-on-phone' });
      headers['content-type'] = 'application/json'; answerHold(res);   // 2.11: awake while this answer is written (answer-hold.js)
    } else if (req.method === 'POST' && STOP.test(url.pathname)) {
      try {
        body = Buffer.from(JSON.stringify(phoneChat.stop(device, await readBody(req, 4096))));
      } catch (e) {
        return send(res, e.status || 400, { error: 'bad-request' });
      }
      headers['content-type'] = 'application/json';
    } else if (WITH_BODY.has(req.method)) {
      try {
        body = await readBody(req, limit);
      } catch (e) {
        return send(res, e.status || 400, { error: e.status === 413 ? 'too-large' : 'bad-request' });
      }
    }
    if (body) headers['content-length'] = String(body.length);
    const upstream = http.request({
      hostname: target.hostname, port: target.port || 80, method: req.method, path: url.pathname + url.search,
      agent: false, // one connection for one request
      headers: { ...headers, host: target.host, connection: 'close' }
    }, (up) => {
      if (up.statusCode === 401 && injected) {
        if (api.mine) dropSession(api.device);   // a new password: the phone asks to pair again
        else if (api.own) sessionExpired(api.user);
        else refreshToken().catch(() => {});
      }
      if (up.statusCode === 401 && LOGIN.test(url.pathname)) failed(address, LOGIN_WEIGHT);
      if (up.statusCode === 200 && req.method === 'GET' && MODELS.test(url.pathname)) return withoutCloudModels(up, res);
      const out = {};
      for (const [k, v] of Object.entries(up.headers)) if (!HOP_HEADERS.has(k)) out[k] = v;
      res.writeHead(up.statusCode, out);
      endWith(up, res);
      up.pipe(res);
    });
    upstream.on('error', (e) => {
      log(`phone link: engine not reached (${e.code || e.message})`);
      send(res, 502, { error: 'engine-not-reached' });
    });
    // an engine that sends nothing at all any more: longer than a phone waits by itself
    upstream.setTimeout(ENGINE_SILENT_MS, () => upstream.destroy(new Error('the engine sends nothing')));
    res.on('close', () => upstream.destroy());
    upstream.end(body || undefined);
    return undefined;
  }

  // GET /api/v1/chat/models: the list without Ollama's cloud models (a small JSON answer, read whole)
  function withoutCloudModels(up, res) {
    const chunks = [];
    let size = 0;
    up.on('data', (c) => {
      size += c.length;
      if (size <= SMALL_BODY) chunks.push(c);
    });
    up.on('end', () => {
      try {
        if (size > SMALL_BODY) throw new Error('too large');
        const data = JSON.parse(Buffer.concat(chunks).toString('utf8'));
        if (Array.isArray(data.models)) data.models = data.models.filter((m) => !isCloudModel(typeof m === 'string' ? m : m && m.name));
        send(res, 200, data);
      } catch (e) {
        log(`phone link: list of models not read (${e.message})`);
        send(res, 502, { error: 'engine-not-reached' });
      }
    });
    endWith(up, res);
  }

  async function handle(req, res) {
    const viaRelay = isRelayed(req.socket);
    const viaDirect = directOf(req.socket);
    const away = viaRelay || Boolean(viaDirect);
    // wrong tokens through the relay are counted per token (one stranger cannot block every phone away from home); a direct connection belongs to the phone whose key it showed
    const address = viaRelay ? `relay:${hash(String(req.headers[DEVICE_HEADER] || '')).toString('hex').slice(0, 16)}`
      : viaDirect ? `direct:${viaDirect.deviceId}` : plainAddress(req.socket.remoteAddress);
    if (guard.isOffline()) return send(res, 503, { error: 'offline' });
    if (blocked(address)) return send(res, 429, { error: 'try-later' });
    let url;
    try {
      url = new URL(req.url, 'http://127.0.0.1');
    } catch {
      return send(res, 400, { error: 'bad-request' });
    }
    if (req.method === 'POST' && url.pathname === '/phone/v1/pair') {
      if (away) return send(res, 403, { error: 'pair-at-home' });   // pairing only in the home network
      try {
        guard.inbound('phone_link', address, 'A phone asked to pair (Settings > Phone)');
      } catch {
        return send(res, 503, { error: 'offline' });
      }
      return pair(req, res, address);
    }
    const device = deviceFor(req.headers[DEVICE_HEADER]);
    if (!device) {
      failed(address);
      if (!viaDirect) probed(address);
      return send(res, 401, { error: 'not-paired' });
    }
    if (idleExpired(device, now())) return send(res, 401, { error: 'pairing-expired' });   // not used for half a year (phone-keep.js)
    // a direct key and a relay id belong to one phone (phone-relay-ids.js, relayCheck): any other is refused, closed
    const relayed = viaRelay ? relayCheck(device, relayedSockets.get(req.socket)) : null;
    if (relayed === 'moved') { save(); syncRelay(); }
    if ((viaDirect && viaDirect.deviceId !== device.id) || relayed === 'wrong') {
      send(res, 403, { error: 'wrong-device' });
      req.socket.destroy();
      return undefined;
    }
    if (away && !(state.away && device.away)) return send(res, 403, { error: 'away-off' });
    if (viaDirect && !direct) return send(res, 403, { error: 'direct-off' });
    if (!sockets.get(req.socket)) {
      try {
        if (viaDirect) guard.inbound('phone_direct', 'paired phone (direct)', `A paired phone away from home, directly (${{ mapped: 'port on the router', udp: 'UDP through the routers' }[viaDirect.kind] || 'IPv6'}; encrypted end to end)`);
        else guard.inbound('phone_link', viaRelay ? 'StarkLLM relay' : address, viaRelay ? 'A paired phone away from home, through the StarkLLM relay (encrypted end to end)' : 'A paired phone on the home network (Settings > Phone)');
      } catch {
        return send(res, 503, { error: 'offline' });
      }
      sockets.set(req.socket, device.id);
    }
    seen(device);
    renew(device);
    if (locked()) return send(res, 423, { error: 'pc-locked' });   // the app lock (hello-lock.js): unlocked on the PC first
    const level = levelOf(device);
    if (req.method === 'GET' && url.pathname === '/phone/v1/hello') {   // an engine that does not run: not "Connected"
      const api = apiFor(device); if (!api.url || !(await engineReady())) return send(res, 503, { error: 'engine-not-ready', pc_name: pcName, version });
      return send(res, 200, { ...keys.hello(device, req), pc_name: pcName, version, device_id: device.id, signed_in: Boolean(api.token), level, away: Boolean(state.away && device.away),
        via_relay: viaRelay, via: viaDirect ? 'direct' : viaRelay ? 'relay' : 'home', direct: Boolean(direct && relayAllowsDirect && state.away && device.away),
        ...relayTell(device, state.away && device.away, relayUrl),
        features: ['answer_reports'] }); // what this PC offers beyond the first version: "Report this answer"
    }
    // the direct way (phone-direct.js): a key for this phone and the ways this PC offers; asked through a connection the
    // phone already has (the relay, end to end encrypted), so the relay never sees an address or a key
    if (req.method === 'POST' && url.pathname === '/phone/v1/direct/offer') {
      if (!(state.away && device.away)) return send(res, 403, { error: 'away-off' });
      if (!direct || !relayAllowsDirect) return send(res, 409, { error: 'direct-off' });
      const m = mapping && state.portMap ? { host: mapping.externalHost, port: mapping.externalPort } : null;
      return send(res, 200, { ...direct.issue(device.id), ipv6: direct.hasIpv6(), mapped: m, udp: Boolean(direct.udpAvailable && direct.udpAvailable()), stun: direct.udpStun ? direct.udpStun() : [] });
    }
    // IPv4 through NAT over UDP: the phone names a session, the key of its offer and its public address and port (from
    // a public STUN server); the PC answers its own and both send probes now. Through the relay, inside the pinned TLS.
    if (req.method === 'POST' && url.pathname === '/phone/v1/direct/udp') {
      if (!(state.away && device.away)) return send(res, 403, { error: 'away-off' });
      if (!direct || !direct.udpPunch || !relayAllowsDirect) return send(res, 409, { error: 'direct-off' });
      let body;
      try {
        body = JSON.parse((await readBody(req, 4096)).toString('utf8') || '{}');
      } catch (e) {
        return send(res, e.status || 400, { error: 'bad-request' });
      }
      const r = await direct.udpPunch(device.id, { keyId: body.key_id, session: body.session, candidates: body.candidates });
      return send(res, r.error ? (['bad-address', 'bad-session', 'bad-key'].includes(r.error) ? 400 : 409) : 200, r);
    }
    if (req.method === 'POST' && url.pathname === '/phone/v1/direct/punch') {
      if (!(state.away && device.away)) return send(res, 403, { error: 'away-off' });
      if (!direct || !relayAllowsDirect) return send(res, 409, { error: 'direct-off' });
      let body;
      try {
        body = JSON.parse((await readBody(req, 4096)).toString('utf8') || '{}');
      } catch (e) {
        return send(res, e.status || 400, { error: 'bad-request' });
      }
      const r = await direct.punch(device.id, String(body.address || ''), body.port);
      return send(res, r.error ? (r.error === 'bad-address' ? 400 : 409) : 200, r);
    }
    if (req.method === 'GET' && url.pathname === '/phone/v1/status') {
      let pc = {};
      try {
        pc = pcStatus() || {};
      } catch (e) {
        log(`phone link: status (${e.message})`);
      }
      return send(res, 200, { pc_name: pcName, version, level, actions: atLeast(level, 'manage') ? PHONE_ACTIONS : [], ...pc });
    }
    const action = url.pathname.match(/^\/phone\/v1\/actions\/([a-z-]{1,40})$/);
    if (action && req.method === 'POST') {
      if (!atLeast(level, 'manage')) return send(res, 403, { error: 'not-allowed', needs: 'manage', level });
      return runAction(res, action[1], device);
    }
    const needs = neededLevel(req.method, url.pathname);
    if (!needs) return send(res, 404, { error: 'not-available-on-phone' });
    if (!atLeast(level, needs)) return send(res, 403, { error: 'not-allowed', needs, level });
    return forward(req, res, url, address, device);
  }

  function listenOn(p, tls) {
    return new Promise((resolve, reject) => {
      const s = https.createServer({ key: tls.keyPem, cert: tls.certPem, minVersion: 'TLSv1.2' }, (req, res) => {
        handle(req, res).catch((e) => {
          log(`phone link: ${e.message}`);
          send(res, 500, { error: 'failed' });
        });
      });
      s.headersTimeout = 30 * 1000;
      s.requestTimeout = 15 * 60 * 1000;     // uploads of large documents
      s.keepAliveTimeout = 30 * 1000;
      s.maxConnections = 32;
      // before TLS: only the home network and this PC, and nothing while fully offline
      s.on('connection', (raw) => {
        if ((!gatedRaw.has(raw) && !remoteAllowed(raw.remoteAddress)) || guard.isOffline()) {
          raw.destroy();
          return;
        }
        rawSockets.add(raw);
        raw.on('close', () => rawSockets.delete(raw));
      });
      s.on('secureConnection', (socket) => {
        if (fromRelay(socket)) relayedSockets.set(socket, relays.deviceOf(socket.remotePort));
        const viaDirect = directPeers.get(peerKey(socket));
        if (viaDirect) directSockets.set(socket, viaDirect);
        sockets.set(socket, null);
        socket.on('close', () => sockets.delete(socket));
      });
      s.on('tlsClientError', () => {});
      s.once('error', reject);
      s.listen(p, listenHost, () => {
        s.removeListener('error', reject);
        s.on('error', (e) => log(`phone link: ${e.message}`));
        resolve(s);
      });
    });
  }

  async function start() {
    if (!state.enabled || guard.isOffline()) {
      stop();
      lastError = state.enabled ? 'offline' : null;
      return;
    }
    if (server) return;
    let tls;
    try {
      tls = await keys.current();
      await Promise.all(state.devices.map(openSession));
    } catch (e) {
      lastError = 'certificate';
      log(`phone link: no certificate (${e.message})`);
      return;
    }
    const ports = [...new Set([state.port, ...Array.from({ length: PORT_TRIES }, (_, i) => firstPort + i)].filter((p) => p !== null && p !== undefined))];
    for (const p of ports) {
      try {
        server = await listenOn(p, tls);
        port = server.address().port;
        fingerprint = tls.fingerprint;
        lastError = null;
        if (state.port !== port) {
          state.port = port;
          save();
        }
        log(`phone link: listening on port ${port}`);
        if (home) await home.start(server, port, rawSockets);
        syncRelay();
        onChange();
        return;
      } catch (e) {
        if (e.code !== 'EADDRINUSE' && e.code !== 'EACCES') {
          lastError = 'failed';
          log(`phone link: not started (${e.code || e.message})`);
          return;
        }
      }
    }
    lastError = 'port-busy';
    log('phone link: no free port');
  }

  function stop() {
    pairing = null;
    confirm.cancel();
    relays.stop();
    if (direct) { direct.stop(); direct = null; }
    syncPortMap();
    if (home) home.stop();
    if (!server) return;
    const s = server;
    server = null;
    port = null;
    s.close();
    for (const socket of sockets.keys()) socket.destroy();
    for (const raw of rawSockets) raw.destroy();
    sockets.clear();
    rawSockets.clear();
    log('phone link: stopped');
    onChange();
  }

  function status() {
    if (pairing && pairing.expires < now()) pairing = null;
    return {
      enabled: state.enabled,
      listening: Boolean(server),
      port,
      addresses: server ? reachable() : [],
      fingerprint: server ? fingerprint : null,
      pcName,
      offline: guard.isOffline(),
      error: lastError || (server && home && home.problem()) || null,
      pairing: pairing ? { expiresAt: pairing.expires } : null, pairRequest: confirm.current(),
      devices: state.devices.map((d) => ({ id: d.id, name: d.name, created: d.created, lastSeen: d.lastSeen, level: levelOf(d), user: d.user || '', away: Boolean(d.away), expired: idleExpired(d, now()), repair: keys.behind(d) })),
      away: state.away, relay: { available: Boolean(relayUrl && createRelay), state: relays.state() },
      direct: { available: Boolean(createDirect), enabled: state.direct !== false, active: Boolean(direct), ipv6: Boolean(direct && direct.hasIpv6()),
        udp: Boolean(direct && direct.udpAvailable && direct.udpAvailable()), relayAllows: relayAllowsDirect,
        portMap: { available: Boolean(portMapper), enabled: Boolean(state.portMap), state: mapState } }
    };
  }

  return {
    status,
    start,
    stop,
    async setEnabled(on) {
      state.enabled = Boolean(on);
      save();
      if (state.enabled) await start();
      else { stop(); lastError = null; }   // off: an earlier start problem is no longer shown
      return status();
    },
    // The QR code's content; null fields mean it cannot be shown (see error)
    // opts.user: the account signed in on the PC; the phone will belong to it
    startPairing(opts = {}) {
      if (!server) return { error: guard.isOffline() ? 'offline' : 'not-on' };
      const addresses = reachable();
      if (!addresses.length) return { error: (home && home.problem()) || 'no-network' };
      if (state.devices.length >= MAX_DEVICES) return { error: 'too-many-devices' };
      pairing = { code: crypto.randomBytes(16).toString('base64url'), expires: now() + PAIR_MS, user: String(opts.user || '').slice(0, 200),
        session: typeof opts.session === 'string' ? opts.session : '', relay: opts.relay && opts.relay.registered ? opts.relay : null };
      return { uri: pairingUri({ pcName, addresses, port, fingerprint, code: pairing.code, relay: pairing.relay && relayUrl ? { url: relayUrl, id: pairing.relay.id } : null }), expiresAt: pairing.expires, addresses, port };
    },
    // as startPairing, but with "Phones away from home" on the QR code also names a relay id, once the relay keeps it
    async preparePairing(opts = {}) { const r = relayOn() ? newRelayId() : null; return this.startPairing({ ...opts, relay: r && (await relays.registerNow(r)) ? { ...r, registered: true } : null }); },
    cancelPairing() {
      pairing = null;
      confirm.cancel();
      return status();
    },
    answerPairing(id, allow) { return confirm.answer(String(id || ''), Boolean(allow)) ? status() : { error: 'pairing-closed' }; },
    // Settings > Phone: phones away from home at all (through the relay), and per phone
    setAway(on) {
      state.away = Boolean(on);
      save();
      syncRelay();
      log(`phone link: phones away from home ${state.away ? 'allowed' : 'off'}`);
      return status();
    },
    setDeviceAway(id, on) {
      const device = state.devices.find((d) => d.id === id);
      if (!device) return { error: 'bad-request' };
      device.away = Boolean(on);
      save();
      // a phone that may no longer come from outside loses its keys and its open relayed and direct connections at once
      if (!device.away) {
        if (direct) direct.revoke(id);
        for (const [socket, deviceId] of sockets) if ((deviceId === id && isRelayed(socket)) || (directOf(socket) && directOf(socket).deviceId === id)) socket.destroy();
      }
      syncRelay();
      return status();
    },
    // Settings > Phone: try the direct way first (on by default with "away from home"; it opens no port on the router, but once a phone asked for the UDP way the
    // PC keeps one UDP port bound until the feature stops; it answers only packets with a paired phone's key)
    setDirect(on) {
      state.direct = Boolean(on);
      save();
      syncDirect();
      log(`phone link: direct connections for phones away from home ${state.direct ? 'on' : 'off'}`);
      return status();
    },
    // Settings > Phone: a port on the home router (UPnP / NAT-PMP); off until the user turns it on
    async setPortMap(on) {
      state.portMap = Boolean(on);
      save();
      await syncPortMap();
      log(`phone link: port on the router ${state.portMap ? 'on' : 'off'}`);
      return status();
    },
    // StarkLLM quits: the port on the router is removed (main.js waits for it, at most a few seconds)
    async release() {
      if (direct) { direct.stop(); direct = null; }
      await syncPortMap();
    },
    // Settings > Phone: what this phone may do (LEVELS)
    setLevel(id, level) {
      const device = state.devices.find((d) => d.id === id);
      if (!device || !LEVELS.includes(level)) return { error: 'bad-request' };
      if (device.level !== level) {
        device.level = level;
        save();
        log(`phone link: "${device.name}" may now ${level}`);
      }
      return status();
    },
    removeDevice(id) {
      const before = state.devices.length;
      state.devices = state.devices.filter((d) => d.id !== id);
      if (state.devices.length !== before) {
        memorySessions.delete(id);
        if (direct) direct.revoke(id);
        save();
        syncRelay();
        for (const [socket, deviceId] of sockets) if (deviceId === id) socket.destroy();
        log('phone link: a phone was removed');
      }
      return status();
    },
    // the account signed out on this PC: its phones are no longer paired (they pair again after the next sign-in)
    removeDevicesOf(user) {
      if (!user) return status();
      for (const d of state.devices.filter((x) => x.user === user)) this.removeDevice(d.id);
      return status();
    }
  };
}

module.exports = { createPhoneLink, isAllowed, neededLevel, homeAddresses, pairingUri, isCloudModel, bodyLimit, ALLOWED, LEVELS,
  DEFAULT_LEVEL, PHONE_ACTIONS, DEVICE_HEADER, FIRST_PORT };

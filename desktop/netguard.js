// The one place where the desktop app (Electron main process) may reach the network (roadmap phase 3, "provable
// privacy"). It is the counterpart of backend/app/core/netguard.py for the engine.
//
//  * Every outgoing connection of the main process (update check, update download, Ollama installer, engine download,
//    model download) is announced here with begin(feature, url, purpose): it is recorded in the user's profile
//    (network-log.jsonl: time, host, purpose, bytes, feature - never a path or a query) and refused while the
//    "fully offline" switch is on (privacy.json).
//  * The switch has three levels (LEVELS; the privacy switch of the top bar, privacy-level.js): "connected", "offline"
//    (the fully offline switch) and "confidential" (offline, and the app also runs no task in a project folder and
//    writes nothing to the clipboard). One state: offline means "the level is not connected".
//  * attachSession() puts the same rule on every request of the app's window: with the switch on, nothing but this PC
//    can be reached; with it off, requests to other hosts are recorded.
//  * A test (test/netguard.test.js) reads the source files and fails when code opens a connection without this module.
//
// No Electron here: the session is passed in, so CI can test everything with fakes.
const fs = require('fs');
const net = require('net');
const path = require('path');

const FEATURES = {
  mcp: 'A tool server (MCP) on this computer that the user added: the tool calls the user allowed',
  connection_install: 'Download of a connection package the user chose to install (Settings › Connections: npm, PyPI, Python by uv)',
  update_check: 'Check for a newer StarkLLM version (GitHub)',
  update_download: 'Download of a StarkLLM update (GitHub)',
  ollama_install: 'Download of the Ollama installer the user asked for',
  engine_download: 'Download of the StarkLLM engine (Docker images, or the engine package without Docker)',
  engine_build: 'Build of the engine on this computer (Docker downloads packages)',
  model_download: 'Download of an AI model by the local Ollama',
  ui: 'A request of the app window to another host',
  phone_link: 'A paired phone on the home network (Settings > Phone; incoming)',
  phone_relay: 'Phones away from home: the connection to the StarkLLM relay (only encrypted bytes pass)',
  phone_direct: 'Phones away from home, directly: a paired phone and this computer connect without the relay (TLS with the pinned certificate; the phone shows its key first)',
  port_mapping: 'Phones away from home: a port on the home router (UPnP / NAT-PMP), only when the user turned it on',
  web_task: 'StarkLLM\'s browser window: a web task the user started in the chat (the sites of the task, and the local AI model)',
  web_task_local: 'StarkLLM\'s browser window: a tool on this computer that the user allowed in Settings (its own address only)',
  unattributed: 'A connection that did not go through the network layer'
};

const LEVELS = ['connected', 'offline', 'confidential'];

class OfflineError extends Error {
  constructor(host, feature) {
    super(`Fully offline mode is on: the connection to ${host || 'the internet'} was blocked.`);
    this.name = 'OfflineError';
    this.code = 'STARKLLM_OFFLINE';
    this.host = host;
    this.feature = feature;
  }
}

function hostOf(url) {
  try {
    return new URL(url).hostname.replace(/^\[|\]$/g, '').toLowerCase();
  } catch {
    return String(url || '').toLowerCase();
  }
}

// "this_pc": loopback and the PC's own name for itself; "lan": another device on the local network; "internet": the rest.
// Numbers are judged as numbers, names as names: "127.shop.example" and "fcbarcelona.com" are the internet.
const THIS_PC = new net.BlockList();
THIS_PC.addSubnet('127.0.0.0', 8);
THIS_PC.addAddress('0.0.0.0');
THIS_PC.addAddress('::1', 'ipv6');
THIS_PC.addAddress('::', 'ipv6');
const LAN = new net.BlockList();
for (const [a, n] of [['10.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.168.0.0', 16]]) LAN.addSubnet(a, n);
for (const [a, n] of [['fc00::', 7], ['fe80::', 10]]) LAN.addSubnet(a, n, 'ipv6');
// not the home network for the rules of the phone link, but nothing a web page should reach either. 198.18.0.0/15 is not
// here: VPN programs answer every name with such an address.
const NOT_PUBLIC = new net.BlockList();
for (const [a, n] of [['0.0.0.0', 8], ['100.64.0.0', 10], ['192.0.0.0', 24], ['224.0.0.0', 4], ['240.0.0.0', 4]]) NOT_PUBLIC.addSubnet(a, n);
for (const [a, n] of [['fec0::', 10], ['ff00::', 8]]) NOT_PUBLIC.addSubnet(a, n, 'ipv6');
// names of home routers and what they give to devices; a name without a dot is never in the public directory
const LAN_NAME = /(^|\.)(local|lan|internal|intranet|home|localdomain|home\.arpa|fritz\.box|fritz\.nas|speedport\.ip|easy\.box)$/;

// the IPv4 address inside an IPv6 one (::ffff:192.168.1.1, ::192.168.1.1, 64:ff9b::192.168.1.1), or null
function embeddedV4(h) {
  const groups = (text) => text.split(':').filter((x) => x !== '');
  let t = h.split('%')[0];
  const dotted = t.match(/^(.*:)(\d+\.\d+\.\d+\.\d+)$/);
  if (dotted) { const p = dotted[2].split('.').map(Number); t = `${dotted[1]}${((p[0] << 8) | p[1]).toString(16)}:${((p[2] << 8) | p[3]).toString(16)}`; }
  const [head, tail] = t.includes('::') ? t.split('::') : [t, null];
  const a = groups(head);
  const b = tail === null ? [] : groups(tail);
  const g = tail === null ? a : [...a, ...Array(Math.max(0, 8 - a.length - b.length)).fill('0'), ...b];
  if (g.length !== 8) return null;
  const n = g.map((x) => parseInt(x, 16));
  const zero = (k) => n.slice(0, k).every((x) => x === 0);
  if (!((zero(5) && n[5] === 0xffff) || (zero(6) && (n[6] || n[7] > 1)) || (n[0] === 0x64 && n[1] === 0xff9b && n.slice(2, 6).every((x) => x === 0)) || (zero(4) && n[4] === 0xffff && n[5] === 0))) return null;
  return [n[6] >> 8, n[6] & 255, n[7] >> 8, n[7] & 255].join('.');
}

function classify(host) {
  const h = String(host || '').replace(/^\[|\]$/g, '').toLowerCase().replace(/\.+$/, '');
  if (!h) return 'this_pc';
  const v = net.isIP(h);
  if (v === 4) return THIS_PC.check(h) ? 'this_pc' : LAN.check(h) ? 'lan' : 'internet';
  if (v === 6) {
    const bare = h.split('%')[0];
    if (THIS_PC.check(bare, 'ipv6')) return 'this_pc';
    const v4 = embeddedV4(bare);
    if (v4) return classify(v4);
    return LAN.check(bare, 'ipv6') ? 'lan' : 'internet';
  }
  if (h === 'localhost' || h.endsWith('.localhost') || h === 'localhost.localdomain') return 'this_pc';
  if (!h.includes('.') || LAN_NAME.test(h)) return 'lan';
  return 'internet';
}

// For web pages: is this an address of this PC, the home network or another network that is not the internet?
function isLocalTarget(host) {
  const h = String(host || '').replace(/^\[|\]$/g, '').toLowerCase().replace(/\.+$/, '');
  if (classify(h) !== 'internet') return true;
  const v = net.isIP(h);
  if (v === 4) return NOT_PUBLIC.check(h);
  if (v !== 6) return false;
  const v4 = embeddedV4(h);
  return v4 ? isLocalTarget(v4) : NOT_PUBLIC.check(h.split('%')[0], 'ipv6');
}

const CSV_COLUMNS = ['time', 'source', 'feature', 'purpose', 'host', 'port', 'method', 'zone', 'outcome', 'bytes_out', 'bytes_in', 'status', 'error'];
const csvCell = (v) => {
  let s = v === null || v === undefined ? '' : String(v);
  if (/^[=+\-@]/.test(s)) s = "'" + s; // a spreadsheet program would read it as a formula
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

/**
 * dir: the folder for privacy.json and network-log.jsonl (null: keep everything in memory, for tests).
 */
function createGuard({ dir = null, now = () => new Date(), maxBytes = 2 * 1024 * 1024, maxKeep = 3000 } = {}) {
  let offline = false;
  let confidential = false; // the most private level: offline, and more (privacy-level.js)
  let asked = false; // the user has been asked once (first start) whether to go fully offline
  let memory = []; // used when there is no folder
  const localCounts = {};
  const announced = new Map(); // url -> open begin() calls (main-process requests already recorded)
  let nextId = 1;
  // transfers that run (begin()): closing the switch ends them. id -> { feature, controller, done }
  const live = new Map();
  let stoppedLast = [];
  const statePath = dir && path.join(dir, 'privacy.json');

  function watch(feature, host) {
    if (classify(host) === 'this_pc') return null;
    const item = { feature, host, controller: new AbortController(), done: false };
    live.set(nextId++, item);
    // an answer whose body may still be read stays in the list after its headers (done); the oldest of these go first
    if (live.size > 200) for (const [id, i] of live) if (i.done) { live.delete(id); if (live.size <= 200) break; }
    return item;
  }
  // the switch closed: every transfer that leaves this PC ends; -> the features of those that had not finished
  function stopRunning() {
    const stopped = [];
    for (const [id, i] of live) {
      live.delete(id);
      i.controller.abort(new OfflineError(i.host, i.feature));
      if (!i.done) stopped.push(i.feature);
    }
    return [...new Set(stopped)].sort();
  }
  const logPath = dir && path.join(dir, 'network-log.jsonl');

  if (statePath) {
    try {
      const saved = JSON.parse(fs.readFileSync(statePath, 'utf8'));
      if (!saved || typeof saved !== 'object' || typeof saved.offline !== 'boolean') throw new Error('not the state');
      confidential = saved.level === 'confidential';
      offline = saved.offline === true || confidential || saved.level === 'offline';
      asked = saved.asked === true;
    } catch {
      // no file: the first start, online as before. A file that is there and cannot be read (cut off when the power went, an
      // empty one): the user may have turned the switch on, so it is on until the user turns it off
      if (fs.existsSync(statePath)) { offline = true; asked = true; }
    }
  }

  function readAll() {
    if (!logPath) return memory.slice();
    const out = [];
    try {
      for (const line of fs.readFileSync(logPath, 'utf8').split('\n')) {
        if (!line.trim()) continue;
        try {
          out.push(JSON.parse(line));
        } catch {
          // a half-written line
        }
      }
    } catch {
      // no log yet
    }
    return out;
  }

  function append(entry) {
    if (!logPath) {
      memory.push(entry);
      if (memory.length > maxKeep) memory = memory.slice(-maxKeep);
      return;
    }
    try {
      fs.mkdirSync(dir, { recursive: true });
      fs.appendFileSync(logPath, JSON.stringify(entry) + '\n');
      if (fs.statSync(logPath).size > maxBytes) {
        const keep = readAll().slice(-maxKeep);
        fs.writeFileSync(logPath, keep.map((e) => JSON.stringify(e)).join('\n') + '\n');
      }
    } catch {
      // the log must never stop the app
    }
  }

  function saveState() {
    if (!statePath) return;
    try {
      fs.mkdirSync(dir, { recursive: true });
      const tmp = `${statePath}.tmp`;
      const f = fs.openSync(tmp, 'w');
      try {
        fs.writeFileSync(f, JSON.stringify({ offline, asked, level: guard.getLevel() }));
        fs.fsyncSync(f);
      } finally {
        fs.closeSync(f);
      }
      fs.renameSync(tmp, statePath); // the old or the new one, never half of it
    } catch {
      // the disk is full ...: kept in memory for this run; an empty file needs no room and means offline at the next start
      try { if (offline) fs.truncateSync(statePath, 0); } catch { /* no file yet */ }
    }
  }

  const guard = {
    isOffline: () => offline,
    // on: at least offline (a confidential app stays confidential); off: connected
    setOffline(value) {
      offline = Boolean(value);
      if (!offline) confidential = false;
      saveState();
      stoppedLast = offline ? stopRunning() : [];
      return offline;
    },
    getLevel: () => (confidential ? 'confidential' : offline ? 'offline' : 'connected'),
    isConfidential: () => confidential,
    setLevel(level) {
      if (!LEVELS.includes(level)) throw new Error(`unknown privacy level: ${level}`);
      confidential = level === 'confidential';
      offline = level !== 'connected';
      saveState();
      stoppedLast = offline ? stopRunning() : [];
      return guard.getLevel();
    },
    // the features whose running transfers the last change of the switch ended (PrivacyPanel: "Ended just now")
    lastStopped: () => stoppedLast.slice(),
    hasAsked: () => asked,
    markAsked() {
      asked = true;
      saveState();
    },
    classify,
    localCounts: () => ({ ...localCounts }),

    // Throws OfflineError (and records the attempt) when the switch is on and the destination is not this PC.
    check(feature, url, purpose = '') {
      const host = hostOf(url);
      if (offline && classify(host) !== 'this_pc') {
        guard.record({ feature, host, purpose, outcome: 'blocked', error: 'offline mode', scheme: schemeOf(url) });
        throw new OfflineError(host, feature);
      }
      return host;
    },

    record(e) {
      const host = e.host || hostOf(e.url);
      if (classify(host) === 'this_pc') {
        localCounts[e.feature] = (localCounts[e.feature] || 0) + 1;
        return null;
      }
      const entry = {
        id: `d${Date.now().toString(36)}${nextId++}`,
        time: now().toISOString(),
        source: 'app',
        feature: e.feature || 'unattributed',
        purpose: e.purpose || FEATURES[e.feature] || '',
        host,
        port: e.port || null,
        scheme: e.scheme || '',
        method: e.method || '',
        zone: classify(host),
        outcome: e.outcome || 'ok',
        bytes_out: e.bytes_out === undefined ? 0 : e.bytes_out,
        bytes_in: e.bytes_in === undefined ? null : e.bytes_in,
        status: e.status === undefined ? null : e.status,
        error: String(e.error || '').slice(0, 200),
        via: e.via || ''
      };
      append(entry);
      return entry;
    },

    // Announces a connection: refuses it while offline, otherwise records it. finish() / fail() complete the entry.
    begin(feature, url, purpose = '', { method = 'GET', bytesOut = 0, via = '' } = {}) {
      const viaHost = via ? hostOf(via) : '';
      if (viaHost) {
        // a local service (Ollama) contacts the destination for us: that destination is what counts
        if (offline && classify(viaHost) !== 'this_pc') {
          guard.record({ feature, host: viaHost, purpose, outcome: 'blocked', error: 'offline mode' });
          throw new OfflineError(viaHost, feature);
        }
      } else {
        guard.check(feature, url, purpose);
      }
      const host = viaHost || hostOf(url);
      const u = safeUrl(url);
      // the session hook (attachSession) sees this request too: it must not record it a second time
      const key = String(url);
      if (!viaHost) announced.set(key, (announced.get(key) || 0) + 1);
      let released = false;
      const release = () => {
        if (released || viaHost) return;
        released = true;
        const n = (announced.get(key) || 1) - 1;
        if (n > 0) announced.set(key, n); else announced.delete(key);
      };
      const entry = guard.record({ feature, host, purpose, scheme: u.protocol.replace(':', ''), port: u.port ? Number(u.port) : null, method, bytes_out: bytesOut, bytes_in: null, via: via ? 'local Ollama' : '' });
      const item = watch(feature, host);
      const done = (patch) => {
        release();
        if (item) item.done = true;
        if (entry) append({ ...entry, ...patch });
      };
      const cut = () => Boolean(item && item.controller.signal.aborted);
      return {
        entry,
        signal: item ? item.controller.signal : undefined, // aborted when the switch closes
        finish: ({ status = null, bytesIn = null } = {}) => done({ status, bytes_in: bytesIn }),
        // ended by the switch: "cut" in the network log (PrivacyPanel: "Ended by the switch"), not a failure
        fail: (e) => done(cut() ? { outcome: 'cut', error: 'offline mode' } : { outcome: 'error', error: String((e && e.message) || e).slice(0, 200) })
      };
    },

    // A device of the home network connects to the app (the phone link, phonelink.js): refused while fully offline,
    // otherwise recorded like an outgoing connection, with the method "IN".
    inbound(feature, address, purpose = '') {
      const host = String(address || '').replace(/^::ffff:/i, '');
      if (offline) {
        guard.record({ feature, host, purpose, method: 'IN', outcome: 'blocked', error: 'offline mode' });
        throw new OfflineError(host, feature);
      }
      return guard.record({ feature, host, purpose, method: 'IN', scheme: 'https' });
    },

    // fetch(url, opts) -> the same, but announced first. For net.fetch / global fetch.
    wrapFetch(fetchFn, feature, purpose = '') {
      return async (url, opts = {}) => {
        const h = guard.begin(feature, url, purpose, { method: (opts && opts.method) || 'GET', bytesOut: opts && typeof opts.body === 'string' ? opts.body.length : 0 });
        try {
          const signal = h.signal && opts && opts.signal ? AbortSignal.any([h.signal, opts.signal]) : h.signal;
          const res = await fetchFn(url, signal ? { ...opts, signal } : opts);
          h.finish({ status: res.status, bytesIn: Number(res.headers && res.headers.get && res.headers.get('content-length')) || null });
          return res;
        } catch (e) {
          h.fail(e);
          throw e;
        }
      };
    },

    // Newest first; a line written again with the same id (a finished request) replaces the earlier one.
    list(limit = 500) {
      const byId = new Map();
      for (const e of readAll()) byId.set(e.id, e);
      return [...byId.values()].reverse().slice(0, limit);
    },
    clear() {
      memory = [];
      Object.keys(localCounts).forEach((k) => delete localCounts[k]);
      if (logPath) {
        try {
          fs.writeFileSync(logPath, '');
        } catch {
          // nothing to clear
        }
      }
    },
    toCsv(rows = guard.list(5000)) {
      return [CSV_COLUMNS.join(','), ...rows.map((r) => CSV_COLUMNS.map((c) => csvCell(r[c])).join(','))].join('\n') + '\n';
    },

    // The app window: with the switch on, only this PC can be reached; otherwise requests to other hosts are recorded.
    // feature: what the window is for ("ui" = the app's own window, "web_task" = StarkLLM's browser window).
    // blockLocal: web pages of that window must not reach this PC or the home network (the engine, Ollama, a router).
    // gate(details): null, or a promise of true/false for requests that go to the app's own engine (engine-trust.js): the
    // engine has to be ours before the window sends it anything. failed(details): a request ended with an error.
    // With blockLocal the address behind the name counts too: a public name can lead to this PC or the home network.
    // hold(details): null, or a promise of true/false for a request that waits for the user's yes (webtask-effect.js).
    // refuse(details): true for a request that is not made at all. allowLocal(host): a host of a test of this program.
    // found(details, late): a request to this PC or the home network was stopped. late: the address showed only when the
    // answer had begun (a name that leads elsewhere the second time), so the request itself could not be stopped any more.
    // onlyOrigin(details): for the storage of a tool on this PC that the user allowed (local-allow.js). true: the request
    // goes to that tool itself; anything else is not made: no other address of this PC, no home network, no internet,
    // also where a redirect leads. An answer that did not come from this PC is not taken. Never while fully offline.
    attachSession(session, { feature = 'ui', blockLocal = false, gate = () => null, failed = () => {}, hold = () => null, refuse = () => false, allowLocal = () => false, resolve = null, found = () => {}, onlyOrigin = null, headers = null } = {}) {
      const open = new Map();
      let proxied = false;
      const known = new Map(); // host -> { local, until }
      const lookup = resolve || (typeof session.resolveHost === 'function' ? async (host, url) => {
        // behind a proxy the name is looked up there; what the PC says about it does not count
        const proxy = typeof session.resolveProxy === 'function' ? await session.resolveProxy(url) : 'DIRECT';
        proxied = !/^\s*DIRECT/i.test(String(proxy || 'DIRECT'));
        if (proxied) return Object.assign([], { proxied: true });
        const r = await session.resolveHost(host);
        return (r.endpoints || []).map((x) => x.address);
      } : null);
      const isLocal = (host, url) => {
        if (!lookup || net.isIP(host)) return false;
        const k = known.get(host);
        if (k && k.until > Date.now()) return k.local;
        if (known.size > 2000) known.clear();
        const asked = Promise.race([Promise.resolve().then(() => lookup(host, url)), new Promise((r) => { const tm = setTimeout(() => r([]), 10000); if (tm.unref) tm.unref(); })])
          .then((list) => [(list || []).some((a) => isLocalTarget(a)), Boolean(list && list.proxied)], () => [false, false]) // a name that is not found leads nowhere
          .then(([local, via]) => { known.set(host, { local, proxied: via || proxied, until: Date.now() + 30000 }); return local; });
        known.set(host, { local: asked, until: Date.now() + 30000 });
        return asked;
      };
      const localWord = { purpose: 'A web page asked for this computer or the home network', outcome: 'blocked', error: 'local address' };
      const wb = session.webRequest;
      wb.onBeforeRequest({ urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*'] }, (details, callback) => {
        const host = hostOf(details.url);
        const zone = classify(host);
        if (onlyOrigin) {
          if (!offline && onlyOrigin(details) === true) {
            localCounts[feature] = (localCounts[feature] || 0) + 1;
            // a step that sends something waits for the user's yes here too
            const held = hold(details);
            if (!held) return callback({});
            return Promise.resolve(held).then((yes) => callback(yes === true ? {} : { cancel: true }), () => callback({ cancel: true }));
          }
          guard.record({ feature, host, purpose: 'A local tool asked for another address', scheme: schemeOf(details.url), method: details.method, outcome: 'blocked', error: offline ? 'offline mode' : 'not the local tool' });
          found(details, false);
          return callback({ cancel: true });
        }
        if (blockLocal && isLocalTarget(host) && !allowLocal(host)) {
          guard.record({ feature, host, scheme: schemeOf(details.url), method: details.method, ...localWord });
          found(details, false);
          return callback({ cancel: true });
        }
        if (refuse(details)) return callback({ cancel: true });
        if (zone === 'this_pc') {
          localCounts[feature] = (localCounts[feature] || 0) + 1;
          const asked = gate(details);
          if (!asked) return callback({});
          return Promise.resolve(asked).then((ok) => callback(ok === true ? {} : { cancel: true }), () => callback({ cancel: true }));
        }
        if (!blockLocal && announced.has(details.url)) return callback({});   // already recorded by begin()
        if (offline) {
          guard.record({ feature, host, purpose: feature === 'ui' ? 'Blocked request of the app window' : 'Blocked request of the StarkLLM browser window', scheme: schemeOf(details.url), method: details.method, outcome: 'blocked', error: 'offline mode' });
          return callback({ cancel: true });
        }
        const go = (local, yes) => {
          if (local || yes === false || offline) {
            if (local) found(details, false);
            guard.record({ feature, host, scheme: schemeOf(details.url), method: details.method, ...(local ? localWord : offline ? { outcome: 'blocked', error: 'offline mode' } : { purpose: 'Not sent: the user did not allow it', outcome: 'blocked', error: 'not allowed' }) });
            return callback({ cancel: true });
          }
          const entry = guard.record({ feature, host, scheme: schemeOf(details.url), method: details.method, bytes_in: null });
          if (entry) open.set(details.id, entry);
          return callback({});
        };
        const local = blockLocal && !allowLocal(host) ? isLocal(host, details.url) : false;
        const held = local === true ? null : hold(details);
        if (typeof local === 'boolean' && !held) return go(local, true);
        return Promise.resolve(local).then((l) => (l || !held ? [l, true] : Promise.resolve(held).then((y) => [l, y === true]))).then(([l, y]) => go(l, y), () => callback({ cancel: true }));
      });
      // the address the answer really came from: a name that leads elsewhere the second time. It does not depend on what
      // the lookup said (or whether its result is still kept): only a proxy, whose own address this is, is left out.
      const all = { urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*'] };
      const cameFromLocal = (details) => {
        const host = hostOf(details.url);
        if (!details.ip || !lookup || net.isIP(host) || allowLocal(host) || !isLocalTarget(details.ip)) return false;
        const k = known.get(host);
        return !(k && typeof k.local === 'boolean' ? k.proxied : proxied);
      };
      const stopped = (details, late) => {
        guard.record({ feature, host: hostOf(details.url), scheme: schemeOf(details.url), method: details.method, ...localWord });
        found(details, late);
      };
      if (onlyOrigin && typeof wb.onHeadersReceived === 'function') {
        wb.onHeadersReceived(all, (details, callback) => {
          if (!details.ip || classify(details.ip) === 'this_pc') return callback({});
          guard.record({ feature, host: hostOf(details.url), purpose: 'A local tool asked for another address', scheme: schemeOf(details.url), method: details.method, outcome: 'blocked', error: 'not this computer' });
          found(details, false);
          return callback({ cancel: true });
        });
      } else if (blockLocal && typeof wb.onHeadersReceived === 'function') wb.onHeadersReceived(all, (details, callback) => {
        if (!cameFromLocal(details)) return callback(headers ? { responseHeaders: headers(details.responseHeaders) } : {}); // headers: webtask-passkey.js
        stopped(details, false);
        return callback({ cancel: true });
      });
      // once more where nothing can be cancelled (the answer begins, or it sends the page on): the window is told and
      // leaves the page
      for (const at of ['onResponseStarted', 'onBeforeRedirect']) {
        if (blockLocal && typeof wb[at] === 'function') wb[at](all, (details) => { if (cameFromLocal(details)) stopped(details, true); });
      }
      wb.onCompleted({ urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*'] }, (details) => {
        const entry = open.get(details.id);
        if (!entry) return;
        open.delete(details.id);
        const len = details.responseHeaders && (details.responseHeaders['Content-Length'] || details.responseHeaders['content-length']);
        append({ ...entry, status: details.statusCode, bytes_in: len ? Number([].concat(len)[0]) || null : null });
      });
      wb.onErrorOccurred({ urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*'] }, (details) => {
        failed(details);
        const entry = open.get(details.id);
        if (!entry) return;
        open.delete(details.id);
        append({ ...entry, outcome: 'error', error: details.error || '' });
      });
    }
  };
  return guard;
}

function safeUrl(url) {
  try {
    return new URL(url);
  } catch {
    return { protocol: '', port: '' };
  }
}
const schemeOf = (url) => safeUrl(url).protocol.replace(':', '');

// One guard for the whole main process. initShared(userDataDir) is called first thing when the app is ready; before that
// (and in tests of other modules) a guard without a folder is used: it records in memory and never blocks.
let shared = null;
function initShared(dir) {
  shared = createGuard({ dir });
  return shared;
}
function getShared() {
  if (!shared) shared = createGuard({ dir: null });
  return shared;
}

module.exports = { createGuard, initShared, getShared, classify, isLocalTarget, hostOf, OfflineError, FEATURES, CSV_COLUMNS, LEVELS };

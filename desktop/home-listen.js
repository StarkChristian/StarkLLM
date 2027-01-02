'use strict';

// The phone link on the home network: one listener per home address of this computer (never 0.0.0.0), on the same
// port as the TLS server on 127.0.0.1, which the relay and the direct way reach (phonelink.js). Each connection is
// handed to that server, which checks it like any other. Every 30 seconds (and at start) the addresses are read
// again: a listener on an address that went away (another Wi-Fi, a network Windows marks as Public: net-profile.js)
// is closed, and the connections that came in on it end. When the computer wakes up and when its network adapters
// change, the addresses are read again at once and twice more shortly after (Windows may call a network Public for a
// moment while it identifies it again), and the 30-second timer is set anew. The checks shortly after open each
// listener anew (a listener opened while Windows was still bringing the adapter back may no longer take connections,
// without any error), and a listener that ends or fails is dropped, so the next check listens again. Every listen and
// unlisten is logged, and so is each change of the networks Windows marks as Public.

const net = require('net');
const { homeAddresses } = require('./home-network');
const { publicInterfaces } = require('./net-profile');

const SYNC_MS = 30 * 1000;
const WATCH_MS = 5 * 1000;            // the adapters are compared this often; a change is checked at once
const SETTLE_MS = [3000, 15000];      // after waking up or a change of the adapters: checked again after these times
const READ_MS = 20 * 1000;            // the Public networks are read at most this long; then "not known" (no check waits for ever)
const LOOPBACK = ['127.0.0.1', '::1'];
const plain = (a) => String(a || '').replace(/^::ffff:/i, '');
const named = (skip) => (skip === null ? 'not known' : [...skip].sort().join(', ') || 'none');

// Electron's power events in the desktop app (null in tests and outside Electron)
function electronPower() {
  try {
    const e = require('electron');
    return e && typeof e === 'object' && e.powerMonitor && typeof e.powerMonitor.on === 'function' ? e.powerMonitor : null;
  } catch {
    return null;
  }
}

function createHomeListeners({ interfaces, publicNets = publicInterfaces, log = () => {}, onChange = () => {},
  createServer = (fn) => net.createServer(fn), syncMs = SYNC_MS, watchMs = WATCH_MS, settleMs = SETTLE_MS, readMs = READ_MS, power = electronPower,
  timers = { setInterval, clearInterval, setTimeout, clearTimeout } } = {}) {
  const listeners = new Map();   // address -> net.Server
  let skip = null;               // adapters on a Public network, or null (not Windows, or not known)
  let told;                      // the Public networks last written to the log
  let timer = null;
  let settling = [];
  let adapters = '';             // the adapters and their addresses at the last look
  let monitor = null;            // the power events listened to
  let target = null;             // { server, port, rawSockets }
  const unref = (x) => { if (x && x.unref) x.unref(); return x; };
  // the adapters and their addresses; if they cannot be read this time, the last reading (no change seen, the timer stays)
  const seen = () => {
    try {
      return JSON.stringify(Object.entries(interfaces() || {}).map(([n, l]) => [n, (l || []).map((a) => a.address).sort()]).sort());
    } catch {
      return adapters;
    }
  };
  // the Public networks, or null (not known) when the reading takes too long: the checks after it still run
  const readPublic = () => new Promise((resolve) => {
    const late = unref(timers.setTimeout(() => resolve(null), readMs));
    Promise.resolve().then(publicNets).then((v) => v, () => null).then((v) => { timers.clearTimeout(late); resolve(v); });
  });

  // a listener that ends or fails later is dropped: the next check opens a new one on its address
  const drop = (address, l) => {
    if (listeners.get(address) !== l) return;
    listeners.delete(address);
    log(`phone link: no longer listening on ${address}`);
    l.close();
  };
  const listen = (l, port, host) => new Promise((resolve, reject) => {
    l.once('error', reject);
    l.listen(port, host, () => {
      l.removeListener('error', reject);
      l.on('error', (e) => { log(`phone link: ${e.message}`); drop(host, l); });
      l.on('close', () => drop(host, l));
      resolve();
    });
  });

  // one check at a time: two at once could open two listeners on one address
  let queue = Promise.resolve();
  function sync(fresh = false) {
    const once = () => syncOnce(fresh);
    const next = queue.then(once, once);
    queue = next.catch(() => {});
    return next;
  }

  async function syncOnce(fresh) {
    const t = target;
    if (t) {
      skip = await readPublic();
      if (named(skip) !== told) { told = named(skip); log(`phone link: networks Windows marks as Public: ${told}`); }
    }
    const want = new Set(t ? homeAddresses(interfaces(), skip) : []);
    let changed = false;
    for (const [address, l] of listeners) {
      if (want.has(address) && !fresh) continue;
      listeners.delete(address);
      l.close();
      if (want.has(address)) continue;   // opened anew below: its connections stay
      changed = true;
      log(`phone link: no longer listening on ${address}`);
    }
    for (const address of want) {
      if (listeners.has(address) || target !== t) continue;
      const l = createServer((raw) => t.server.emit('connection', raw));
      try {
        await listen(l, t.port, address);
        if (target === t) { listeners.set(address, l); changed = true; log(`phone link: listening on the home network at ${address}`); } else l.close();
      } catch (e) {
        log(`phone link: cannot listen on ${address} (${e.code || e.message})`);
      }
    }
    // connections that came in on an address no longer listened on end now (the relay's and the direct way's are local)
    if (t) {
      for (const raw of t.rawSockets) {
        const local = plain(raw.localAddress);
        if (local && !LOOPBACK.includes(local) && !listeners.has(local)) raw.destroy();
      }
    }
    if (changed) onChange();
    return [...listeners.keys()];
  }

  const run = (fresh = false) => sync(fresh).catch((e) => log(`phone link: ${e.message}`));

  // one timer: the adapters every tick, everything every syncMs
  function arm() {
    adapters = seen();
    timers.clearInterval(timer);
    const tick = Math.min(watchMs, syncMs);
    let waited = 0;
    timer = unref(timers.setInterval(() => {
      waited += tick;
      if (seen() !== adapters) { log('phone link: the network adapters changed; checking again'); recheck(); return; }
      if (waited >= syncMs) { waited = 0; run(); }
    }, tick));
  }

  // now, and again while Windows identifies the network; the timer is set anew (it may not have run in sleep)
  function recheck() {
    if (!target) return Promise.resolve([]);
    for (const x of settling) timers.clearTimeout(x);
    settling = settleMs.map((ms) => unref(timers.setTimeout(() => run(true), ms)));
    arm();
    return run();
  }

  const woke = () => { log('phone link: the computer woke up; checking the home network again'); recheck(); };

  return {
    start(server, port, rawSockets) {
      target = { server, port, rawSockets };
      arm();
      if (!monitor) {
        try { monitor = power && power(); if (monitor) monitor.on('resume', woke); } catch { monitor = null; }
      }
      return sync();
    },
    stop() {
      target = null;
      timers.clearInterval(timer);
      timer = null;
      for (const x of settling) timers.clearTimeout(x);
      settling = [];
      if (monitor) { monitor.removeListener('resume', woke); monitor = null; }
      for (const l of listeners.values()) l.close();
      listeners.clear();
    },
    sync,
    recheck,
    addresses: () => [...listeners.keys()],
    // why there is no address: 'public-network' when the only home networks are marked Public in Windows
    problem: () => (listeners.size === 0 && skip && skip.size && homeAddresses(interfaces()).length ? 'public-network' : null)
  };
}

module.exports = { createHomeListeners, SYNC_MS, WATCH_MS, SETTLE_MS, READ_MS };

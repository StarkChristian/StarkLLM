'use strict';

// The phone link on the home network: one listener per home address of this computer (never 0.0.0.0), on the same
// port as the TLS server on 127.0.0.1, which the relay and the direct way reach (phonelink.js). Each connection is
// handed to that server, which checks it like any other. Every 30 seconds (and at start) the addresses are read
// again: a listener on an address that went away (another Wi-Fi, a network Windows marks as Public: net-profile.js)
// is closed, and the connections that came in on it end.

const net = require('net');
const { homeAddresses } = require('./home-network');
const { publicInterfaces } = require('./net-profile');

const SYNC_MS = 30 * 1000;
const LOOPBACK = ['127.0.0.1', '::1'];
const plain = (a) => String(a || '').replace(/^::ffff:/i, '');

function createHomeListeners({ interfaces, publicNets = publicInterfaces, log = () => {}, onChange = () => {},
  createServer = (fn) => net.createServer(fn), syncMs = SYNC_MS } = {}) {
  const listeners = new Map();   // address -> net.Server
  let skip = null;               // adapters on a Public network, or null (not Windows, or not known)
  let timer = null;
  let target = null;             // { server, port, rawSockets }

  const listen = (l, port, host) => new Promise((resolve, reject) => {
    l.once('error', reject);
    l.listen(port, host, () => { l.removeListener('error', reject); l.on('error', (e) => log(`phone link: ${e.message}`)); resolve(); });
  });

  async function sync() {
    const t = target;
    if (t) skip = await publicNets();
    const want = new Set(t ? homeAddresses(interfaces(), skip) : []);
    let changed = false;
    for (const [address, l] of listeners) {
      if (want.has(address)) continue;
      l.close();
      listeners.delete(address);
      changed = true;
      log(`phone link: no longer listening on ${address}`);
    }
    for (const address of want) {
      if (listeners.has(address) || target !== t) continue;
      const l = createServer((raw) => t.server.emit('connection', raw));
      try {
        await listen(l, t.port, address);
        if (target === t) { listeners.set(address, l); changed = true; } else l.close();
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

  return {
    start(server, port, rawSockets) {
      target = { server, port, rawSockets };
      clearInterval(timer);
      timer = setInterval(() => sync().catch((e) => log(`phone link: ${e.message}`)), syncMs);
      if (timer.unref) timer.unref();
      return sync();
    },
    stop() {
      target = null;
      clearInterval(timer);
      timer = null;
      for (const l of listeners.values()) l.close();
      listeners.clear();
    },
    sync,
    addresses: () => [...listeners.keys()],
    // why there is no address: 'public-network' when the only home networks are marked Public in Windows
    problem: () => (listeners.size === 0 && skip && skip.size && homeAddresses(interfaces()).length ? 'public-network' : null)
  };
}

module.exports = { createHomeListeners, SYNC_MS };

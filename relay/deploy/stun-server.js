// An optional STUN responder for the relay's server (RFC 8489, binding requests only; README.md, install.sh --stun).
// It tells a PC or a phone the public address and port its request came from, and nothing else. It keeps no log and
// stores nothing; to keep it from being used against others it answers only small, well-formed binding requests, at
// most a few per second per address (IPv6: per /64) and a fixed number per second in all, and never to a low source
// port. The firewall (nftables.conf) limits the port as well. Started by starkllm-stun.service.
const dgram = require('dgram');
const net = require('net');

const COOKIE = 0x2112a442;
const LIMITS = {
  perSecond: 5,        // answers per second per address, after a burst of ...
  burst: 20,
  total: 2000,         // answers per second in all
  maxRequest: 548,     // larger datagrams are not binding requests worth answering
  forgetMs: 60 * 1000, // an address unseen for this long is forgotten (memory only)
};

// IPv4 as it is; IPv6 cut to its /64 (one home or one phone network)
function keyOf(address) {
  if (net.isIPv4(address)) return address;
  const v4 = /^::ffff:(\d+\.\d+\.\d+\.\d+)$/i.exec(address);
  if (v4) return v4[1];
  return expand6(address).subarray(0, 8).toString('hex');
}

function expand6(address) {
  const [head, tail = ''] = address.split('::');
  const parts = (s) => (s ? s.split(':') : []);
  const h = parts(head);
  const t = parts(tail);
  const groups = address.includes('::') ? [...h, ...Array(8 - h.length - t.length).fill('0'), ...t] : h;
  const b = Buffer.alloc(16);
  groups.forEach((g, i) => b.writeUInt16BE(parseInt(g, 16) || 0, i * 2));
  return b;
}

/** the binding success answer to request req from address:port, or null when req is not one to answer */
function answer(req, address, port) {
  if (req.length < 20 || req.length > LIMITS.maxRequest) return null;
  if (req.readUInt16BE(0) !== 0x0001 || req.readUInt32BE(4) !== COOKIE) return null;
  const len = req.readUInt16BE(2);
  if (len % 4 !== 0 || 20 + len !== req.length) return null;
  const v4 = net.isIPv4(address) ? address : (/^::ffff:(\d+\.\d+\.\d+\.\d+)$/i.exec(address) || [])[1];
  const value = Buffer.alloc(v4 ? 8 : 20);
  value[1] = v4 ? 0x01 : 0x02;
  value.writeUInt16BE(port ^ (COOKIE >>> 16), 2);
  if (v4) {
    const a = v4.split('.').reduce((n, x) => ((n << 8) | Number(x)) >>> 0, 0);
    value.writeUInt32BE((a ^ COOKIE) >>> 0, 4);
  } else {
    const a = expand6(address);
    const mask = Buffer.concat([req.subarray(4, 8), req.subarray(8, 20)]);
    for (let i = 0; i < 16; i += 1) value[4 + i] = a[i] ^ mask[i];
  }
  const out = Buffer.alloc(20 + 4 + value.length);
  out.writeUInt16BE(0x0101, 0);
  out.writeUInt16BE(4 + value.length, 2);
  req.copy(out, 4, 4, 20);           // cookie and transaction id
  out.writeUInt16BE(0x0020, 20);     // XOR-MAPPED-ADDRESS
  out.writeUInt16BE(value.length, 22);
  value.copy(out, 24);
  return out;
}

/** port: UDP port (0: any); hosts: addresses to listen on. Returns { ready, ports(), reply(req, from), counts, close() } */
function createStun({ port = 3478, hosts = ['0.0.0.0', '::'], limits = {}, now = Date.now } = {}) {
  const L = { ...LIMITS, ...limits };
  const buckets = new Map();   // key -> { tokens, t }
  const counts = { answered: 0, dropped: 0 };
  let second = 0;
  let inSecond = 0;
  const allowed = (key) => {
    const t = now();
    if (Math.floor(t / 1000) !== second) { second = Math.floor(t / 1000); inSecond = 0; }
    if (inSecond >= L.total) return false;
    const b = buckets.get(key) || { tokens: L.burst, t };
    b.tokens = Math.min(L.burst, b.tokens + ((t - b.t) / 1000) * L.perSecond);
    b.t = t;
    buckets.set(key, b);
    if (b.tokens < 1) return false;
    b.tokens -= 1;
    inSecond += 1;
    return true;
  };
  const sweep = setInterval(() => {
    const t = now();
    for (const [k, b] of buckets) if (t - b.t > L.forgetMs) buckets.delete(k);
  }, L.forgetMs);
  sweep.unref();

  // the answer to one datagram, or null: never to a low source port, never past the limits
  const reply = (req, from) => {
    const out = from.port >= 1024 ? answer(req, from.address, from.port) : null;
    if (!out || !allowed(keyOf(from.address))) { counts.dropped += 1; return null; }
    counts.answered += 1;
    return out;
  };
  const sockets = hosts.map((host) => {
    const s = dgram.createSocket({ type: net.isIPv6(host) ? 'udp6' : 'udp4', ipv6Only: net.isIPv6(host) });
    s.on('error', () => {});
    s.on('message', (req, from) => {
      const out = reply(req, from);
      if (out) s.send(out, from.port, from.address);
    });
    return s;
  });
  const ready = Promise.all(sockets.map((s, i) => new Promise((resolve, reject) => {
    s.once('error', reject);
    s.bind(port, hosts[i], () => resolve());
  })));
  return {
    ready,
    counts,
    reply,
    ports: () => sockets.map((s) => s.address().port),
    close: () => { clearInterval(sweep); for (const s of sockets) { try { s.close(); } catch { /* closed */ } } },
  };
}

module.exports = { createStun, answer, keyOf, LIMITS };

if (require.main === module) {
  const stun = createStun({ port: Number(process.env.STUN_PORT || 3478) });
  stun.ready.then(() => console.log(`stun listening on udp ${stun.ports().join(', ')}`), (e) => {
    console.error(`stun: ${e.message}`);
    process.exit(1);
  });
  process.on('SIGTERM', () => { stun.close(); process.exit(0); });
}

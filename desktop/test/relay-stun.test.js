// The relay's own STUN server (relay/server.js "stun" in hello and config, set by relay/deploy/install.sh --stun):
// the PC asks it first and Cloudflare second, offers the phone the same list as names and ports, and never asks an
// address that is not public. Without the field everything stays as before.
const test = require('node:test');
const assert = require('node:assert');
const path = require('path');
const { EventEmitter } = require('events');
const u = require('../udp-direct');
const { createDirect } = require('../phone-direct');
const { createRelayClient } = require('../phone-relay');
const { createGuard } = require('../netguard');
const { createFakeStun } = require(path.join(__dirname, '..', '..', 'relay', 'lab', 'nat', 'fake-stun'));

const loopback = (h) => h === '127.0.0.1';
const CLOUDFLARE = { host: 'stun.cloudflare.com', port: 3478 };

// ---------- phone-relay.js: the port from hello and config ----------

class FakeSocket extends EventEmitter {
  constructor() { super(); FakeSocket.last = this; setImmediate(() => this.emit('open')); }
  addEventListener(type, fn) { this.on(type, fn); }
  send() {}
  close() { this.emit('close', { code: 1000 }); }
  say(m) { this.emit('message', { data: JSON.stringify(m) }); }
}

test('the relay client keeps the STUN port of the latest hello or config, and only a valid port', async () => {
  const c = createRelayClient({ url: 'wss://relay.example.org', id: 'x'.repeat(22), key: 'k'.repeat(43), localPort: () => 1, WebSocketImpl: FakeSocket });
  c.start();
  await new Promise((r) => setImmediate(r));
  const ws = FakeSocket.last;
  assert.strictEqual(c.stunPort(), null);
  ws.say({ type: 'hello', direct: true, pong: true });
  assert.strictEqual(c.stunPort(), null, 'an older relay or one without --stun');
  ws.say({ type: 'hello', direct: true, stun: 3478, pong: true });
  assert.strictEqual(c.stunPort(), 3478);
  ws.say({ type: 'config', direct: false, stun: 3478 });
  assert.strictEqual(c.stunPort(), 3478);
  for (const bad of [0, 65536, '3478', 3478.5, 'stun.example.org', null]) {
    ws.say({ type: 'config', direct: true, stun: bad });
    assert.strictEqual(c.stunPort(), null, JSON.stringify(bad));
  }
  ws.say({ type: 'config', direct: true, stun: 3478 });
  ws.say({ type: 'config', direct: true });
  assert.strictEqual(c.stunPort(), null, 'the relay stopped naming it');
  c.stop();
});

test('the pool of relay clients (one per phone) names the port that any of its clients heard', () => {
  const { createRelayPool } = require('../phone-relay-ids');
  const ports = {};
  const pool = createRelayPool({ opts: {},
    createRelay: (o) => ({ start() {}, stop() {}, stunPort: () => ports[o.id] || null }) });
  const id = (c) => ({ id: c.repeat(22), key: 'k'.repeat(43) });
  assert.strictEqual(pool.stunPort(), null, 'no client');
  pool.sync([id('a'), id('b')]);
  assert.strictEqual(pool.stunPort(), null, 'no hello named one');
  ports['b'.repeat(22)] = 3478;
  assert.strictEqual(pool.stunPort(), 3478);
  pool.sync([id('a')]);
  assert.strictEqual(pool.stunPort(), null, 'the client that heard it ended');
  pool.stop();
});

// ---------- phone-direct.js: the list, the offer, the network list ----------

function directWith(opts) {
  let made = null;
  const records = [];
  const guard = createGuard({ dir: null });
  const realRecord = guard.record.bind(guard);
  guard.record = (r) => { records.push(r); return realRecord(r); };
  const d = createDirect({ guard, onSocket: () => {}, interfaces: () => ({}),
    createUdp: (o) => { made = o; return { stop() {}, ensure: async () => 1, candidates: async () => [], expect: async () => null, taken: () => false }; },
    ...opts });
  return { d, endpoint: () => made, records };
}

test('without the relay\'s STUN server the PC asks Cloudflare, as before', () => {
  const saved = process.env.STARKLLM_STUN;
  delete process.env.STARKLLM_STUN;
  try {
    const { d } = directWith({ relayStun: () => null });
    assert.deepStrictEqual(d.udpStun(), [CLOUDFLARE]);
    assert.strictEqual(d.udpAvailable(), true);
  } finally { if (saved !== undefined) process.env.STARKLLM_STUN = saved; }
});

test('with it, the relay\'s name and port come first and Cloudflare second, for the PC and in the offer', async () => {
  const saved = process.env.STARKLLM_STUN;
  delete process.env.STARKLLM_STUN;
  try {
    let announced = { url: 'wss://relay.starkllm.com', port: 3478 };
    const { d, endpoint, records } = directWith({ relayStun: () => announced, udpPeerAllowed: () => true });
    assert.deepStrictEqual(d.udpStun(), [{ host: 'relay.starkllm.com', port: 3478 }, CLOUDFLARE], 'names and ports, never addresses');
    const offer = d.issue('phone-1');
    const r = await d.udpPunch('phone-1', { keyId: offer.key_id, session: '0123456789abcdef', candidates: [{ host: '203.0.113.5', port: 40000 }] });
    assert.ok(r, JSON.stringify(r));
    const ep = endpoint();
    assert.ok(ep, 'the UDP endpoint was opened');
    assert.strictEqual(typeof ep.stun, 'function', 'read at each request, so a later hello counts');
    assert.deepStrictEqual(ep.stun(), [{ host: 'relay.starkllm.com', port: 3478 }, CLOUDFLARE]);
    ep.record({ host: 'relay.starkllm.com', port: 3478 });
    assert.match(records.at(-1).purpose, /the relay's own STUN server/);
    assert.strictEqual(records.at(-1).host, 'relay.starkllm.com');
    announced = null;   // a later hello without "stun": the next request asks Cloudflare only
    assert.deepStrictEqual(ep.stun(), [CLOUDFLARE]);
    // a relay whose own name is Cloudflare's STUN entry is not listed twice; a bad port or URL is ignored
    announced = { url: 'wss://stun.cloudflare.com', port: 3478 };
    assert.deepStrictEqual(d.udpStun(), [CLOUDFLARE]);
    announced = { url: 'wss://relay.starkllm.com', port: 70000 };
    assert.deepStrictEqual(d.udpStun(), [CLOUDFLARE]);
    announced = { url: 'not a url', port: 3478 };
    assert.deepStrictEqual(d.udpStun(), [CLOUDFLARE]);
  } finally { if (saved !== undefined) process.env.STARKLLM_STUN = saved; }
});

test('the stun option and STARKLLM_STUN still win (tests and labs)', () => {
  const saved = process.env.STARKLLM_STUN;
  try {
    process.env.STARKLLM_STUN = 'stun.lab.example:3479';
    assert.deepStrictEqual(directWith({ relayStun: () => ({ url: 'wss://relay.starkllm.com', port: 3478 }) }).d.udpStun(), [{ host: 'stun.lab.example', port: 3479 }]);
    const own = [{ host: '127.0.0.1', port: 9 }];
    assert.deepStrictEqual(directWith({ stun: own, relayStun: () => ({ url: 'wss://relay.starkllm.com', port: 3478 }) }).d.udpStun(), own);
  } finally { if (saved === undefined) delete process.env.STARKLLM_STUN; else process.env.STARKLLM_STUN = saved; }
});

// ---------- udp-direct.js: asking the list ----------

test('a silent first server costs two tries, then the next one answers; the list is read at each request', async () => {
  const silent = require('dgram').createSocket('udp4');
  await new Promise((r) => silent.bind(0, '127.0.0.1', r));
  let heard = 0;
  silent.on('message', () => { heard += 1; });
  const server = createFakeStun();
  const port = await server.listen(0, '127.0.0.1');
  let list = [{ host: '127.0.0.1', port: silent.address().port }, { host: '127.0.0.1', port }];
  const asked = [];
  const ep = u.createUdpEndpoint({ role: 'pc', stun: () => list, peerAllowed: loopback, bindAddress: '127.0.0.1', interfaces: () => ({}), record: (w) => asked.push(w.port) });
  try {
    const own = await ep.ensure();
    const t0 = Date.now();
    assert.deepStrictEqual(await ep.reflexive(), { host: '127.0.0.1', port: own });
    assert.strictEqual(heard, 2, 'two tries for a server that is not the last');
    assert.ok(Date.now() - t0 < 2000);
    list = [{ host: '127.0.0.1', port }];
    asked.length = 0;
    assert.deepStrictEqual(await ep.reflexive(), { host: '127.0.0.1', port: own });
    assert.deepStrictEqual(asked, [port], 'the changed list counts at once');
  } finally {
    ep.stop();
    silent.close();
    await server.close();
  }
});

test('a name that resolves to an address that is not allowed, or not at all, is skipped without a request', async () => {
  const server = createFakeStun();
  const port = await server.listen(0, '127.0.0.1');
  const names = { 'private.example': '192.168.1.5', 'stun.example': '127.0.0.1' };
  const lookup = (host, opts, cb) => (names[host] ? cb(null, names[host]) : cb(Object.assign(new Error('not found'), { code: 'ENOTFOUND' })));
  const asked = [];
  const ep = u.createUdpEndpoint({ role: 'pc', stun: [{ host: 'private.example', port }, { host: 'gone.example', port }, { host: 'stun.example', port }],
    peerAllowed: loopback, lookup, bindAddress: '127.0.0.1', interfaces: () => ({}), record: (w) => asked.push(w.host) });
  try {
    const own = await ep.ensure();
    assert.deepStrictEqual(await ep.reflexive(), { host: '127.0.0.1', port: own });
    assert.deepStrictEqual(asked, ['stun.example'], 'only the allowed address was asked (and listed)');
    assert.strictEqual(server.requests(), 1);
  } finally {
    ep.stop();
    await server.close();
  }
  // with the default rule (public IPv4 only) a loopback STUN server is never asked
  const ep2 = u.createUdpEndpoint({ role: 'pc', stun: [{ host: '127.0.0.1', port: 9 }], bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try { assert.strictEqual(await ep2.reflexive(), null); } finally { ep2.stop(); }
});

test('a lookup that hangs does not stretch the question past its budget', async () => {
  const ep = u.createUdpEndpoint({ role: 'pc', stun: [{ host: 'slow.example', port: 3478 }], peerAllowed: () => true, lookup: () => {},
    bindAddress: '127.0.0.1', interfaces: () => ({}) });
  try {
    const t0 = Date.now();
    assert.strictEqual(await ep.reflexive(), null);
    assert.ok(Date.now() - t0 < 2600, `${Date.now() - t0} ms`);
  } finally { ep.stop(); }
});

// ---------- the offer's list, as the phones read it (fixtures/offer-stun.json, shared with Android and iOS) ----------
const OFFER = require('./fixtures/offer-stun.json');

// the rules of the fixture, written out: the reference the phone implementations are compared with
function phoneList(offered, builtIn) {
  const valid = (Array.isArray(offered) ? offered : [])
    .filter((e) => e && typeof e === 'object' && !Array.isArray(e) && typeof e.host === 'string' && Number.isInteger(e.port) && e.port >= 1 && e.port <= 65535)
    .map((e) => ({ host: e.host.toLowerCase(), port: e.port }))
    .filter((e) => /^[a-z0-9.-]{1,253}$/.test(e.host))
    .slice(0, 3);
  const out = [];
  for (const e of [...valid, ...builtIn]) if (!out.some((o) => o.host === e.host && o.port === e.port)) out.push(e);
  return out;
}

test('the offer\'s STUN list: every case of the shared fixture', () => {
  assert.deepStrictEqual(OFFER.builtIn, u.DEFAULT_STUN, 'the built-in list is the PC\'s and the phones\' Cloudflare entry');
  assert.ok(OFFER.cases.length >= 10);
  for (const c of OFFER.cases) assert.deepStrictEqual(phoneList(c.offer.stun, OFFER.builtIn), c.use, c.name);
});

test('what the PC offers passes the phones\' rules unchanged', () => {
  const saved = process.env.STARKLLM_STUN;
  delete process.env.STARKLLM_STUN;
  try {
    for (const announced of [null, { url: 'wss://relay.starkllm.com', port: 3478 }, { url: 'wss://Relay.Example.org:8443/x', port: 3479 }]) {
      const offered = directWith({ relayStun: () => announced }).d.udpStun();
      assert.deepStrictEqual(phoneList(offered, OFFER.builtIn), offered, JSON.stringify(announced));
    }
  } finally { if (saved !== undefined) process.env.STARKLLM_STUN = saved; }
});

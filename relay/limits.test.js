// The relay's limits (review of 23 Nov 2026): nothing is made for unknown PCs, waiting phones are counted per PC,
// registrations have a cap, a damaged key file stops the relay instead of freeing every id.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const WebSocket = require('ws');
const { createRelay, LIMITS, addressOf, networkOf, proxySettings } = require('./server');
const { createRelayClient } = require('../desktop/phone-relay');

async function relay(t, opts = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  const r = createRelay({ dataDir: dir, ...opts });
  await new Promise((ok) => r.server.listen(0, '127.0.0.1', ok));
  t.after(() => { r.server.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  return { ...r, port: r.server.address().port, dir };
}

const status = (port, p) => new Promise((resolve) => {
  const ws = new WebSocket(`ws://127.0.0.1:${port}${p}`);
  ws.on('unexpected-response', (_q, res) => resolve(res.statusCode));
  ws.on('open', () => resolve(101));
  ws.on('error', () => {});
});

const pc = (port, id, key, headers = {}) => new Promise((resolve) => {
  const ws = new WebSocket(`ws://127.0.0.1:${port}/v1/pc?id=${id}`, { headers });
  ws.on('open', () => ws.send(JSON.stringify({ type: 'auth', key })));
  ws.on('message', (d) => { if (JSON.parse(String(d)).type === 'hello') resolve(ws); });
  ws.on('close', (code) => resolve(code));
});

test('a phone of an unknown PC is refused and leaves nothing behind', async (t) => {
  const r = await relay(t);
  for (let i = 0; i < 20; i++) assert.strictEqual(await status(r.port, `/v1/phone?id=${'X'.repeat(21)}${String.fromCharCode(65 + i)}`), 404);
  assert.strictEqual(r.stats().records, 0);
});

test('waiting phones are counted per PC: one PC that never answers does not block another', async (t) => {
  const r = await relay(t);
  const silent = await pc(r.port, 'S'.repeat(22), 'k'.repeat(40));   // never opens the streams of its phones
  const other = await pc(r.port, 'O'.repeat(22), 'q'.repeat(40));
  other.on('message', () => {});
  const codes = [];
  for (let i = 0; i < LIMITS.waitingPerPc + 2; i++) codes.push(await status(r.port, `/v1/phone?id=${'S'.repeat(22)}`));
  assert.ok(codes.includes(429), 'the silent PC hits its own cap');
  assert.strictEqual(await status(r.port, `/v1/phone?id=${'O'.repeat(22)}`), 101, 'the other PC is not affected');
  silent.close(); other.close();
});

const regId = (i) => `R${String(i).padStart(21, '0')}`;
const register = async (port, id, headers) => {
  const ws = await pc(port, id, 'k'.repeat(40), headers);
  if (typeof ws === 'number') return ws;
  ws.close();
  return 'ok';
};

test('one address cannot use up the registrations of everybody', async (t) => {
  let clock = 1000000;
  const r = await relay(t, { now: () => clock });
  const results = [];
  for (let i = 0; i < LIMITS.registrationsPerAddress + 3; i++) results.push(await register(r.port, regId(i), { 'cf-connecting-ip': '203.0.113.5' }));
  assert.strictEqual(results.filter((x) => x === 'ok').length, LIMITS.registrationsPerAddress);
  assert.deepStrictEqual(results.slice(-3), [4430, 4430, 4430], 'a limit has its own code, not "another PC has this id"');
  assert.strictEqual(await register(r.port, regId(100), { 'cf-connecting-ip': '203.0.113.6' }), 'ok', 'another address is not affected');
  assert.strictEqual(await register(r.port, regId(0), { 'cf-connecting-ip': '203.0.113.5' }), 'ok', 'a registered PC always comes back');
  clock += 61000;
  assert.strictEqual(await register(r.port, regId(101), { 'cf-connecting-ip': '203.0.113.5' }), 'ok', 'a minute later new ids are taken again');
});

test('registrations of new ids have a cap for all together', async (t) => {
  const r = await relay(t, { now: () => 1000000 });
  const results = [];
  // every caller in its own /24, so only the cap for all together counts
  for (let i = 0; i < LIMITS.registrationsPerMinute + 2; i++) results.push(await register(r.port, regId(i), { 'cf-connecting-ip': `198.${i >> 8}.${i & 255}.1` }));
  assert.strictEqual(results.filter((x) => x === 'ok').length, LIMITS.registrationsPerMinute);
  assert.strictEqual(results.pop(), 4430);
});

test('the address: the header of the tunnel only from this machine; one IPv6 home is one address', () => {
  const at = (remoteAddress, headers = {}) => addressOf({ socket: { remoteAddress }, headers });
  assert.strictEqual(at('127.0.0.1', { 'cf-connecting-ip': '203.0.113.5' }), '203.0.113.5');
  assert.strictEqual(at('::ffff:127.0.0.1', { 'x-forwarded-for': '203.0.113.7' }), '127.0.0.1', 'only the header that is configured');
  assert.strictEqual(at('172.18.0.4', { 'cf-connecting-ip': '1.2.3.4' }), '172.18.0.4', 'only a proxy that is named');
  assert.strictEqual(at('127.0.0.1', { 'cf-connecting-ip': 'not an address' }), '127.0.0.1');
  const set = (env) => (remoteAddress, headers = {}) => addressOf({ socket: { remoteAddress }, headers }, proxySettings(env));
  const nginx = set({ RELAY_PROXIES: '172.18.0.4, 10.0.0.2', RELAY_CLIENT_HEADER: 'X-Forwarded-For' });
  assert.strictEqual(nginx('172.18.0.4', { 'x-forwarded-for': '1.1.1.1, 203.0.113.7', 'cf-connecting-ip': '9.9.9.9' }), '203.0.113.7');
  assert.strictEqual(nginx('::ffff:10.0.0.2', { 'x-forwarded-for': '203.0.113.8' }), '203.0.113.8');
  assert.strictEqual(nginx('127.0.0.1', { 'x-forwarded-for': '203.0.113.7' }), '127.0.0.1', 'a list replaces loopback');
  // networks, long forms and ports
  const nets = set({ RELAY_PROXIES: '172.18.0.0/16, 2001:0db8:0000:0000:0000:0000:0000:0001, [fd00::]/8, 192.0.2.7:8080, ::ffff:198.51.100.4', RELAY_CLIENT_HEADER: 'x-real-ip' });
  const real = { 'x-real-ip': '203.0.113.9:4711' };
  for (const peer of ['172.18.4.5', '::ffff:172.18.9.9', '2001:db8::1', 'fd12::5', '192.0.2.7', '198.51.100.4']) assert.strictEqual(nets(peer, real), '203.0.113.9', peer);
  for (const peer of ['172.19.0.1', '2001:db8::2', '192.0.2.8', '127.0.0.1']) assert.notStrictEqual(nets(peer, real), '203.0.113.9', peer);
  assert.strictEqual(nets('192.0.2.7', { 'x-real-ip': '[2001:db8:1:2::5]:443' }), nets('2001:db8:1:2::9'));
  assert.strictEqual(set({ RELAY_PROXIES: '::ffff:cb00:7105' })('203.0.113.5', { 'cf-connecting-ip': '198.51.100.9' }), '198.51.100.9');
  for (const form of ['::ffff:cb00:7105', '0:0:0:0:0:ffff:cb00:7105', '::FFFF:203.0.113.5', '203.0.113.5']) {
    assert.strictEqual(set({})('127.0.0.1', { 'cf-connecting-ip': form }), '203.0.113.5', form);
    assert.strictEqual(set({})(form), '203.0.113.5', form);
  }
  for (const bad of [',', ' , ,', 'nginx', '172.18.0.0/33', '172.18.0.0/x', '10.0.0.0/8/8', '::/0', '0.0.0.0/0', '1.2.3', '192.0.2.7:abc', 'fe80::1%eth0']) {
    assert.throws(() => proxySettings({ RELAY_PROXIES: bad }), /RELAY_PROXIES: /, bad);
  }
  assert.throws(() => proxySettings({ RELAY_CLIENT_HEADER: 'x real ip' }), /RELAY_CLIENT_HEADER/);
  assert.strictEqual(set({ RELAY_CLIENT_HEADER: 'none' })('127.0.0.1', { 'cf-connecting-ip': '1.2.3.4' }), '127.0.0.1');
  assert.strictEqual(at('203.0.113.9', { 'cf-connecting-ip': '1.2.3.4' }), '203.0.113.9');
  assert.strictEqual(at('127.0.0.1'), '127.0.0.1');
  assert.strictEqual(at('127.0.0.1', { 'cf-connecting-ip': '2001:db8:1:2::77' }), at('127.0.0.1', { 'cf-connecting-ip': '2001:0db8:0001:0002:aaaa:bbbb:cccc:dddd' }));
  assert.notStrictEqual(at('2001:db8:1:2::77'), at('2001:db8:1:3::77'));
});

test('an id whose PC never comes back is forgotten; a confirmed one stays', async (t) => {
  let clock = Date.parse('2026-12-01T00:00:00Z');
  const r = await relay(t, { now: () => clock });
  await register(r.port, regId(1));
  await register(r.port, regId(2));
  clock += LIMITS.confirmMs + 1000;
  assert.strictEqual(await register(r.port, regId(2)), 'ok');       // came back later: confirmed
  const stays = await pc(r.port, regId(3), 'k'.repeat(40));         // stays connected
  clock += LIMITS.unconfirmedMs + 1000;
  assert.strictEqual(r.forgetUnconfirmed(), 1);
  await r.flush();
  const kept = JSON.parse(fs.readFileSync(path.join(r.dir, 'pcs.json'), 'utf8'));
  assert.deepStrictEqual(Object.keys(kept).sort(), [regId(2), regId(3)]);
  assert.ok(!kept[regId(2)].unconfirmed && !kept[regId(3)].unconfirmed);
  assert.strictEqual(await register(r.port, regId(1)), 'ok', 'the PC registers it again by itself');
  stays.close();
});

test('ids of an older relay stay', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  fs.writeFileSync(path.join(dir, 'pcs.json'), JSON.stringify({ [regId(9)]: { key: 'x', since: '2026-11-01T00:00:00.000Z' } }));
  const r = createRelay({ dataDir: dir });
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  assert.strictEqual(r.forgetUnconfirmed(), 0);
  assert.strictEqual(r.stats().ids, 1);
});

test('a stream connection does not register an id', async (t) => {
  const r = await relay(t);
  const code = await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${r.port}/v1/pc-stream?id=${regId(7)}&sid=x`);
    ws.on('open', () => ws.send(JSON.stringify({ type: 'auth', key: 'k'.repeat(40) })));
    ws.on('close', resolve);
  });
  assert.strictEqual(code, 4403);
  assert.strictEqual(r.stats().ids, 0);
});

test('a wrong secret is still 4403', async (t) => {
  const r = await relay(t);
  await register(r.port, regId(1));
  assert.strictEqual(await pc(r.port, regId(1), 'z'.repeat(40)), 4403);
});

test('connections without a secret have a cap per address, and it is given back', async (t) => {
  const r = await relay(t);
  const open = [];
  for (let i = 0; i < LIMITS.authPendingPerAddress; i++) {
    open.push(await new Promise((ok) => { const ws = new WebSocket(`ws://127.0.0.1:${r.port}/v1/pc?id=${regId(i)}`); ws.on('open', () => ok(ws)); }));
  }
  assert.strictEqual(await status(r.port, `/v1/pc?id=${regId(99)}`), 503);
  for (const ws of open) ws.terminate();
  await new Promise((ok) => setTimeout(ok, 200));
  assert.strictEqual(await status(r.port, `/v1/pc?id=${regId(99)}`), 101);
});

test('the PC side: a limit is tried again soon, a refused id later', async () => {
  const timers = [];
  let socket = null;
  class Fake extends EventTarget {
    constructor() { super(); this.readyState = 1; socket = this; }
    send() {}
    close() {}
  }
  const states = [];
  const c = createRelayClient({ url: 'wss://relay.test', id: 'i', key: 'k', localPort: () => 1, guard: null, onState: (s) => states.push(s),
    WebSocketImpl: Fake, setTimer: (fn, ms) => { timers.push({ fn, ms }); return timers.length; }, clearTimer: () => {} });
  const closeWith = (code) => { const ev = new Event('close'); ev.code = code; socket.dispatchEvent(ev); };
  c.start();
  closeWith(4430);
  assert.strictEqual(states.at(-1), 'retrying');
  assert.ok(timers.at(-1).ms <= 2000);
  timers.at(-1).fn();
  closeWith(4403);
  assert.strictEqual(states.at(-1), 'refused');
  assert.ok(timers.at(-1).ms >= 5 * 60000, 'a refused PC does not knock every second');
  timers.at(-1).fn();
  assert.strictEqual(states.at(-1), 'connecting', 'it does not give up for good');
  c.stop();
});

test('a PC that answers pings stays connected across heartbeats', async (t) => {
  const r = await relay(t, { heartbeatMs: 150 });
  const ws = await pc(r.port, 'H'.repeat(22), 'k'.repeat(40));
  let closed = false;
  ws.on('close', () => { closed = true; });
  await new Promise((ok) => setTimeout(ok, 800));
  assert.strictEqual(closed, false, 'the heartbeat must not close a living connection');
  assert.strictEqual(r.stats().pcs, 1);
  ws.close();
});

// a connection that nobody closes but that carries nothing any more (a tunnel or a proxy in between, a network change)
async function silentNetwork(t, relayPort) {
  const pairs = [];
  const n = { silent: false, connections: 0 };
  const server = net.createServer((a) => {
    n.connections += 1;
    a.on('error', () => {});
    if (n.silent) { a.resume(); pairs.push({ a }); return; }
    const b = net.connect(relayPort, '127.0.0.1');
    const p = { a, b, dead: false };
    pairs.push(p);
    b.on('error', () => {});
    a.on('data', (d) => { if (!p.dead) b.write(d); });
    b.on('data', (d) => { if (!p.dead) a.write(d); });
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  t.after(() => { for (const p of pairs) { p.a.destroy(); if (p.b) p.b.destroy(); } server.close(); });
  n.port = server.address().port;
  n.goSilent = () => { n.silent = true; for (const p of pairs) p.dead = true; };
  n.comeBack = () => { n.silent = false; };   // only for new connections, as in a real network
  return n;
}

const within = async (fn, ms) => {
  const end = Date.now() + ms;
  while (Date.now() < end) { if (fn()) return true; await new Promise((ok) => setTimeout(ok, 20)); }
  return false;
};

const pcSide = (t, port, more = {}) => {
  const states = [];
  const c = createRelayClient({ url: `ws://127.0.0.1:${port}`, id: 'N'.repeat(22), key: 'k'.repeat(40), localPort: () => 1, guard: null,
    onState: (s) => states.push(s), WebSocketImpl: WebSocket, setTimer: (fn, ms) => setTimeout(fn, Math.min(ms, 50)), ...more });
  t.after(() => c.stop());
  c.start();
  return { c, states };
};

test('a connection that goes silent: the PC notices it and comes back', async (t) => {
  const r = await relay(t);
  const n = await silentNetwork(t, r.port);
  const { c, states } = pcSide(t, n.port, { pingMs: 100, helloMs: 300 });
  assert.ok(await within(() => c.state() === 'online', 3000));
  await new Promise((ok) => setTimeout(ok, 500));
  assert.strictEqual(n.connections, 1, 'a living connection is kept');
  n.goSilent();
  assert.ok(await within(() => c.state() !== 'online', 3000), 'the PC does not stay "online"');
  // while the network is silent, new connections get no hello: given up and tried again, each time
  const before = n.connections;
  assert.ok(await within(() => n.connections >= before + 2, 5000), 'it keeps trying');
  n.comeBack();
  assert.ok(await within(() => c.state() === 'online', 5000), 'online again');
  assert.ok(states.includes('retrying'));
});

test('a hello that comes after the PC gave up changes nothing', () => {
  const sockets = [];
  class Fake extends EventTarget {
    constructor() { super(); this.readyState = 1; sockets.push(this); }
    send() {}
    close() {}
  }
  const timers = [];
  const c = createRelayClient({ url: 'wss://relay.test', id: 'i', key: 'k', localPort: () => 1, guard: null,
    WebSocketImpl: Fake, setTimer: (fn) => { timers.push(fn); return timers.length; }, clearTimer: () => {} });
  const event = (type, more) => Object.assign(new Event(type), more);
  c.start();
  sockets[0].dispatchEvent(event('close', { code: 1006 }));
  timers.at(-1)();
  assert.strictEqual(sockets.length, 2);
  sockets[0].dispatchEvent(event('message', { data: '{"type":"hello","direct":true}' }));
  assert.strictEqual(c.state(), 'connecting');
  sockets[1].dispatchEvent(event('message', { data: '{"type":"hello","direct":true}' }));
  assert.strictEqual(c.state(), 'online');
  c.stop();
});

test('an older relay answers no ping: the PC keeps the connection', async (t) => {
  let connections = 0;
  const wss = new WebSocket.Server({ port: 0, host: '127.0.0.1' });
  t.after(() => { for (const ws of wss.clients) ws.terminate(); wss.close(); });
  await new Promise((ok) => wss.on('listening', ok));
  wss.on('connection', (ws) => { connections += 1; ws.once('message', () => ws.send(JSON.stringify({ type: 'hello', direct: true }))); });
  const { c } = pcSide(t, wss.address().port, { pingMs: 50, helloMs: 200 });
  assert.ok(await within(() => c.state() === 'online', 3000));
  await new Promise((ok) => setTimeout(ok, 600));
  assert.strictEqual(c.state(), 'online');
  assert.strictEqual(connections, 1);
});

test('a damaged key file stops the relay instead of freeing every id', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  fs.writeFileSync(path.join(dir, 'pcs.json'), '{"broken"');
  assert.throws(() => createRelay({ dataDir: dir }));
  fs.rmSync(dir, { recursive: true, force: true });
});

test('a setting that cannot be read stops the relay with a message', () => {
  const { spawnSync } = require('child_process');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  const r = spawnSync(process.execPath, [path.join(__dirname, 'server.js')], { env: { ...process.env, RELAY_DATA: dir, PORT: '0', RELAY_PROXIES: 'nginx' }, encoding: 'utf8', timeout: 20000 });
  assert.strictEqual(r.status, 1);
  assert.match(r.stderr, /relay not started: RELAY_PROXIES: "nginx" is not an address/);
});

// ---- stricter relay limits (21 Dec 2026) ----

// sets some LIMITS for one test and puts them back afterwards
function withLimits(t, changes) {
  const old = {};
  for (const k of Object.keys(changes)) { old[k] = LIMITS[k]; LIMITS[k] = changes[k]; }
  t.after(() => Object.assign(LIMITS, old));
}

test('registrations have a daily budget per address and per wider network', async (t) => {
  let clock = Date.parse('2026-12-21T08:00:00Z');
  const r = await relay(t, { now: () => clock });
  // one address, a new minute each time: the daily budget ends it
  const one = [];
  for (let i = 0; i < LIMITS.registrationsPerAddressDay + 2; i++) {
    one.push(await register(r.port, regId(i), { 'cf-connecting-ip': '2001:db8:aa:1::1' }));
    clock += 61000;
  }
  assert.strictEqual(one.filter((x) => x === 'ok').length, LIMITS.registrationsPerAddressDay);
  assert.strictEqual(one.pop(), 4430);
  // many /64s of one /48: the network budget ends it
  const many = [];
  for (let i = 0; i < LIMITS.registrationsPerNetworkDay; i++) {
    many.push(await register(r.port, regId(1000 + i), { 'cf-connecting-ip': `2001:db8:aa:${(i + 2).toString(16)}::1` }));
    if (i % 4 === 3) clock += 61000;
  }
  assert.strictEqual(many.filter((x) => x === 'ok').length, LIMITS.registrationsPerNetworkDay - LIMITS.registrationsPerAddressDay);
  assert.strictEqual(await register(r.port, regId(5000), { 'cf-connecting-ip': '2001:db8:bb:1::1' }), 'ok', 'another /48 is not affected');
  assert.strictEqual(await register(r.port, regId(0), { 'cf-connecting-ip': '2001:db8:aa:1::1' }), 'ok', 'a registered PC always comes back');
  clock = Date.parse('2026-12-22T00:00:01Z');
  assert.strictEqual(await register(r.port, regId(6000), { 'cf-connecting-ip': '2001:db8:aa:1::1' }), 'ok', 'the next day new ids are taken again');
  assert.strictEqual(networkOf('203.0.113.5'), '203.0.113.0/24');
  assert.strictEqual(networkOf('2001:db8:aa:1'), '2001:db8:aa::/48');
});

test('a confirmed id whose PC is not seen for a long time is forgotten; a PC that comes back keeps it', async (t) => {
  let clock = Date.parse('2026-09-01T00:00:00Z');
  const r = await relay(t, { now: () => clock });
  await register(r.port, regId(1));
  await register(r.port, regId(2));
  clock += LIMITS.confirmMs + 1000;
  await register(r.port, regId(1));
  await register(r.port, regId(2));                       // both confirmed
  clock += LIMITS.unseenMs - 2 * 24 * 3600 * 1000;
  assert.strictEqual(await register(r.port, regId(2)), 'ok'); // id 2 is seen again
  clock += 3 * 24 * 3600 * 1000;
  assert.strictEqual(r.forgetUnconfirmed(), 1);
  await r.flush();
  const kept = JSON.parse(fs.readFileSync(path.join(r.dir, 'pcs.json'), 'utf8'));
  assert.deepStrictEqual(Object.keys(kept), [regId(2)]);
  assert.ok(kept[regId(2)].seen, 'the record keeps the day it was last seen');
});

test('pcs.json is written in the background, once for a burst, and on close', async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const r = createRelay({ dataDir: dir });
  await new Promise((ok) => r.server.listen(0, '127.0.0.1', ok));
  const port = r.server.address().port;
  const file = path.join(dir, 'pcs.json');
  const writes = [];
  const orig = fs.promises.writeFile;
  fs.promises.writeFile = (...a) => { writes.push(a[0]); return orig.apply(fs.promises, a); };
  t.after(() => { fs.promises.writeFile = orig; });
  for (let i = 0; i < 5; i++) await register(port, regId(i), { 'cf-connecting-ip': `203.0.113.${i}` });
  assert.ok(!fs.existsSync(file), 'not written on the request path');
  await r.flush();
  assert.strictEqual(writes.length, 1, 'one write for the burst');
  assert.strictEqual(Object.keys(JSON.parse(fs.readFileSync(file, 'utf8'))).length, 5);
  await register(port, regId(9), { 'cf-connecting-ip': '203.0.113.9' });
  await new Promise((ok) => r.server.close(ok));
  await r.finish();
  assert.strictEqual(Object.keys(JSON.parse(fs.readFileSync(file, 'utf8'))).length, 6, 'written on close');
  // a new relay on the same folder knows all six
  const again = createRelay({ dataDir: dir });
  assert.strictEqual(again.stats().ids, 6);
});

test('a connection that sends a large first message before its secret is cut off', async (t) => {
  const r = await relay(t);
  const code = await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${r.port}/v1/pc?id=${regId(1)}`);
    ws.on('open', () => ws.send(JSON.stringify({ type: 'auth', key: 'k'.repeat(40), pad: 'x'.repeat(LIMITS.preAuthBytes * 4) })));
    ws.on('close', resolve);
    ws.on('error', () => {});
  });
  assert.strictEqual(code, 1006, 'the socket is closed without a handshake');
  assert.strictEqual(r.stats().ids, 0);
  assert.strictEqual(await register(r.port, regId(2)), 'ok', 'a normal PC still registers');
});

test('PCs online at the same time are capped per address', async (t) => {
  withLimits(t, { pcsOnlinePerAddress: 3 });
  const r = await relay(t);
  const h = { 'cf-connecting-ip': '203.0.113.50' };
  const online = [];
  for (let i = 0; i < 3; i++) online.push(await pc(r.port, regId(i), 'k'.repeat(40), h));
  assert.ok(online.every((x) => typeof x !== 'number'));
  assert.strictEqual(await pc(r.port, regId(3), 'k'.repeat(40), h), 4430);
  const other = await pc(r.port, regId(4), 'k'.repeat(40), { 'cf-connecting-ip': '203.0.113.51' });
  assert.strictEqual(typeof other, 'object', 'another address is not affected');
  const again = await pc(r.port, regId(0), 'k'.repeat(40), h);   // the same PC reconnecting replaces itself
  assert.strictEqual(typeof again, 'object');
  online[1].close();
  await new Promise((ok) => setTimeout(ok, 100));
  const later = await pc(r.port, regId(3), 'k'.repeat(40), h);
  assert.strictEqual(typeof later, 'object', 'a free place is given back');
  for (const ws of [...online, again, later, other]) if (typeof ws === 'object') ws.close();
});

test('phone connections are capped per address and for the whole relay', async (t) => {
  withLimits(t, { phonesPerAddress: 2, streamsTotal: 3, waitingPerPc: 10 });
  const r = await relay(t);
  const id = regId(1);
  const ctl = await pc(r.port, id, 'k'.repeat(40));
  const phone = (ip) => new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${r.port}/v1/phone?id=${id}`, { headers: { 'cf-connecting-ip': ip } });
    ws.on('unexpected-response', (_q, res) => resolve(res.statusCode));
    ws.on('open', () => resolve(ws));
    ws.on('error', () => {});
  });
  const a = [await phone('203.0.113.60'), await phone('203.0.113.60')];
  assert.strictEqual(await phone('203.0.113.60'), 429, 'per address');
  const b = await phone('203.0.113.61');
  assert.strictEqual(typeof b, 'object');
  assert.strictEqual(await phone('203.0.113.62'), 503, 'whole relay');
  a[0].close();
  await new Promise((ok) => setTimeout(ok, 100));
  const c = await phone('203.0.113.60');
  assert.strictEqual(typeof c, 'object', 'a free place is given back');
  for (const ws of [a[1], b, c]) ws.close();
  ctl.close();
});

test('open connections of the whole relay are capped', async (t) => {
  withLimits(t, { connectionsTotal: 2 });
  const r = await relay(t);
  const x = await pc(r.port, regId(1), 'k'.repeat(40), { 'cf-connecting-ip': '203.0.113.70' });
  const y = await pc(r.port, regId(2), 'k'.repeat(40), { 'cf-connecting-ip': '203.0.113.71' });
  assert.strictEqual(await status(r.port, `/v1/pc?id=${regId(3)}`), 503);
  x.close();
  await new Promise((ok) => setTimeout(ok, 100));
  assert.strictEqual(await status(r.port, `/v1/pc?id=${regId(3)}`), 101);
  y.close();
});

test('bytes of the whole relay per minute have a cap', async (t) => {
  withLimits(t, { bytesPerMinuteTotal: 64 * 1024 });
  const r = await relay(t);
  const id = regId(1);
  const key = 'k'.repeat(40);
  const ctl = await pc(r.port, id, key);
  // the PC opens the stream of each phone and sends back what it gets
  ctl.on('message', (d) => {
    const m = JSON.parse(String(d));
    if (m.type !== 'open') return;
    const s = new WebSocket(`ws://127.0.0.1:${r.port}/v1/pc-stream?id=${id}&sid=${m.sid}`);
    s.on('open', () => s.send(JSON.stringify({ type: 'auth', key })));
    s.on('message', (data, bin) => { if (bin && s.readyState === 1) s.send(data, { binary: true }); });
    s.on('error', () => {});
  });
  const code = await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${r.port}/v1/phone?id=${id}`);
    let echoed = 0;
    ws.on('message', (d, bin) => {
      if (!bin) { if (JSON.parse(String(d)).type === 'ready') ws.send(Buffer.alloc(1000), { binary: true }); return; }
      echoed += d.length;
      if (ws.readyState === 1) ws.send(Buffer.alloc(8 * 1024), { binary: true });
    });
    ws.on('close', (c) => resolve({ c, echoed }));
    ws.on('error', () => {});
  });
  assert.strictEqual(code.c, 4429);
  assert.ok(code.echoed > 0 && code.echoed <= LIMITS.bytesPerMinuteTotal, 'data flowed until the cap');
  ctl.close();
});

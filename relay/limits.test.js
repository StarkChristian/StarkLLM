// The relay's limits (review of 23 Nov 2026): nothing is made for unknown PCs, waiting phones are counted per PC,
// registrations have a cap, a damaged key file stops the relay instead of freeing every id.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const WebSocket = require('ws');
const { createRelay, LIMITS, addressOf, proxySettings } = require('./server');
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
  for (let i = 0; i < LIMITS.registrationsPerMinute + 2; i++) results.push(await register(r.port, regId(i), { 'cf-connecting-ip': `198.51.${i >> 8}.${i & 255}` }));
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

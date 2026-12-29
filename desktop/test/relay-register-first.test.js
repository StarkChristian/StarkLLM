'use strict';

// The pairing QR code names a relay id only once the relay keeps it for this PC; an id the relay no longer takes as this
// PC's is replaced, and the phone is told the new one in hello (desktop/phone-relay-ids.js). The way through a real
// relay is in relay/e2e.test.js.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const https = require('https');
const { newRelayId, wantedIds, createRelayPool, relayCheck, relayTell, renewRefused } = require('../phone-relay-ids');
const { createPhoneLink } = require('../phonelink');
const { createGuard } = require('../netguard');

const own = (n) => ({ id: n.repeat(22), key: n.toLowerCase().repeat(43) });

test('registerNow: true once the relay takes the id; false when refused, not answered in time, or not a valid id', async () => {
  const made = [];
  const timers = [];
  const pool = createRelayPool({ opts: {}, createRelay: (o) => { const c = { o, start() {}, stop() { this.stopped = true; } }; made.push(c); return c; },
    setTimer: (fn) => { timers.push(fn); return {}; }, clearTimer: () => {} });
  const a = pool.registerNow(own('A'));
  made[0].o.onState('online');
  assert.strictEqual(await a, true);
  assert.ok(made[0].stopped, 'the short connection closes');
  const b = pool.registerNow(own('B'));
  made[1].o.onState('refused');
  assert.strictEqual(await b, false);
  const c = pool.registerNow(own('C'), 5000);
  timers[timers.length - 1]();
  assert.strictEqual(await c, false);
  assert.strictEqual(await pool.registerNow({ id: 'short', key: 'x' }), false);
  const d = pool.registerNow(own('D'));
  pool.stop();
  assert.strictEqual(await d, false, 'stopped while waiting');
});

test('a lasting connection refused by the relay is reported once per refusal', () => {
  const made = [];
  const refused = [];
  const pool = createRelayPool({ opts: {}, onRefused: (id) => refused.push(id),
    createRelay: (o) => { const c = { o, start() {}, stop() {} }; made.push(c); return c; } });
  pool.sync([{ ...own('A'), device: 'a' }]);
  made[0].o.onState('refused');
  assert.deepStrictEqual(refused, ['A'.repeat(22)]);
  pool.sync([]);
  made[0].o.onState('refused');   // a stopped client is no longer listened to
  assert.deepStrictEqual(refused, ['A'.repeat(22)]);
});

test('renewing a refused id: only a registered one; the new id is told in hello with the relay, the shared id stays closed', () => {
  const shared = own('S');
  const a = { id: 'a', away: true, relay: { ...own('A'), registered: true } };
  const b = { id: 'b', away: true, relay: { ...own('B') } };          // never registered: not renewed again
  assert.strictEqual(renewRefused([a, b], 'B'.repeat(22)), null);
  assert.strictEqual(renewRefused([a, b], 'X'.repeat(22)), null);
  assert.strictEqual(renewRefused([a, b], 'A'.repeat(22)), a);
  assert.notStrictEqual(a.relay.id, 'A'.repeat(22));
  assert.match(a.relay.id, /^[A-Za-z0-9_-]{22,64}$/);
  assert.deepStrictEqual({ moving: a.relay.moving, renewed: a.relay.renewed, registered: a.relay.registered }, { moving: true, renewed: true, registered: undefined });
  assert.strictEqual(renewRefused([a], a.relay.id), null, 'the new id is not registered yet: no endless renewing');
  // its new id is wanted; the shared id is not opened for it
  assert.deepStrictEqual(wantedIds(shared, [a]).map((w) => w.device), ['a']);
  // nothing told before the relay has it; then the id with the relay's address
  assert.deepStrictEqual(relayTell(a, true, 'wss://relay.example'), { relay_id: undefined });
  a.relay.registered = true;
  assert.deepStrictEqual(relayTell(a, true, 'wss://relay.example'), { relay_id: a.relay.id, relay_url: 'wss://relay.example' });
  assert.deepStrictEqual(relayTell(a, false, 'wss://relay.example'), { relay_id: undefined }, 'not while it may not come from outside');
  // the shared id never takes it; its first request on the new id ends the renewal
  assert.strictEqual(relayCheck(a, null), 'wrong');
  assert.strictEqual(relayCheck(a, 'a'), 'moved');
  assert.deepStrictEqual(Object.keys(a.relay).sort(), ['id', 'key', 'registered']);
  assert.deepStrictEqual(relayTell(a, true, 'wss://relay.example'), { relay_id: undefined });
});

// ---------- the phone link with a stand-in relay ----------

function request(port, { method = 'GET', path: p = '/', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port, method, path: p, headers, rejectUnauthorized: false, agent: false }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => resolve({ status: res.statusCode, json: JSON.parse(text || 'null') }));
    });
    req.on('error', reject);
    req.end(body === null ? undefined : JSON.stringify(body));
  });
}

const until = async (fn, ms = 3000) => { const end = Date.now() + ms; while (Date.now() < end) { if (await fn()) return true; await new Promise((r) => setTimeout(r, 10)); } return false; };

async function link(t, relay) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'relay-first-'));
  const l = createPhoneLink({
    dir, guard: createGuard({ dir: null }), getApi: () => ({ url: 'http://127.0.0.1:9', token: 'LOCAL' }), pcName: 'Test-PC', version: '2.10.0',
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }), firstPort: 0, listenHost: '127.0.0.1',
    relayUrl: 'wss://relay.example', createRelay: relay.createRelay,
    createConfirm: () => ({ ask: async () => 'allow', answer: () => false, cancel() {}, current: () => null }), createHome: null
  });
  t.after(() => { l.stop(); fs.rmSync(dir, { recursive: true, force: true }); });
  await l.setEnabled(true);
  return l;
}

// a stand-in relay: every id is taken at once ("online"), except those in refuse
function standInRelay() {
  const refuse = new Set();
  const seen = [];
  const createRelay = (o) => ({
    start() { seen.push(o.id); setImmediate(() => o.onState(refuse.has(o.id) ? 'refused' : 'online')); },
    stop() {}
  });
  return { refuse, seen, createRelay };
}

const pairWith = async (l, uri) => {
  const q = new URL(uri).searchParams;
  return (await request(l.status().port, { method: 'POST', path: '/phone/v1/pair', body: { code: q.get('c'), name: 'Phone A' } })).json;
};

test('the QR code names a relay id only with "Phones away from home" on and once the relay keeps it', async (t) => {
  const relay = standInRelay();
  const l = await link(t, relay);
  // off: no relay in the QR code, and the relay is not contacted
  let q = new URL((await l.preparePairing()).uri).searchParams;
  assert.strictEqual(q.get('i'), null);
  assert.strictEqual(q.get('r'), null);
  assert.deepStrictEqual(relay.seen, []);
  // on: registered first, then named
  l.setAway(true);
  q = new URL((await l.preparePairing()).uri).searchParams;
  assert.strictEqual(q.get('r'), 'wss://relay.example');
  assert.strictEqual(relay.seen[relay.seen.length - 1], q.get('i'));
  // the relay refuses new ids: the QR code is shown without one (the phone learns one later in hello)
  const realCreate = relay.createRelay;
  relay.createRelay = (o) => { relay.refuse.add(o.id); return realCreate(o); };
  const l2 = await link(t, relay);
  l2.setAway(true);
  q = new URL((await l2.preparePairing()).uri).searchParams;
  assert.strictEqual(q.get('i'), null);
  assert.ok(q.get('c'), 'pairing at home still works');
});

test('a phone whose relay id is refused gets a new one, told in hello with the relay; a phone paired without one gets one too', async (t) => {
  const relay = standInRelay();
  const l = await link(t, relay);
  l.setAway(true);
  const { uri } = await l.preparePairing();
  const first = new URL(uri).searchParams.get('i');
  const paired = await pairWith(l, uri);
  const headers = { 'x-starkllm-device': paired.token };
  const hello = async () => (await request(l.status().port, { path: '/phone/v1/hello', headers })).json;
  assert.strictEqual((await hello()).relay_id, undefined, 'its own id, registered: nothing to tell');
  // another PC has its id now: the relay refuses it as this PC's
  relay.refuse.add(first);
  l.setDeviceAway(paired.device_id, true);
  let told;
  assert.ok(await until(async () => { told = await hello(); return Boolean(told.relay_id); }), 'hello names a new id');
  assert.notStrictEqual(told.relay_id, first);
  assert.strictEqual(told.relay_url, 'wss://relay.example');
  assert.ok(relay.seen.includes(told.relay_id), 'the new id was registered before it was told');

  // paired while "Phones away from home" was off: no id in the QR code; one is given and told once the switch is on
  l.setAway(false);
  const plain = await l.preparePairing();
  assert.strictEqual(new URL(plain.uri).searchParams.get('i'), null);
  const p2 = await pairWith(l, plain.uri);
  l.setAway(true);
  l.setDeviceAway(p2.device_id, true);
  const h2 = async () => (await request(l.status().port, { path: '/phone/v1/hello', headers: { 'x-starkllm-device': p2.token } })).json;
  let t2;
  assert.ok(await until(async () => { t2 = await h2(); return Boolean(t2.relay_id); }));
  assert.strictEqual(t2.relay_url, 'wss://relay.example');
});

test('newRelayId stays random', () => { assert.notStrictEqual(newRelayId().id, newRelayId().id); });

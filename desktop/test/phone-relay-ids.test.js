// Relay ids per phone (desktop/phone-relay-ids.js, docs/design/phone-anywhere.md 5.1). The whole way through a real
// relay is in relay/e2e.test.js.
const test = require('node:test');
const assert = require('node:assert');
const { newRelayId, wantedIds, createRelayPool, giveOwnIds, relayCheck, relayIdToTell } = require('../phone-relay-ids');

test('a new relay id is random and fits the relay rules', () => {
  const a = newRelayId();
  const b = newRelayId();
  assert.match(a.id, /^[A-Za-z0-9_-]{22,64}$/);
  assert.match(a.key, /^[A-Za-z0-9_-]{32,128}$/);
  assert.notStrictEqual(a.id, b.id);
  assert.notStrictEqual(a.key, b.key);
});

test('wanted ids: one per phone allowed away, the shared id only for older pairings that are allowed away', () => {
  const shared = { id: 'S'.repeat(22), key: 's'.repeat(43) };
  const own = (n) => ({ id: n.repeat(22), key: n.toLowerCase().repeat(43) });
  const devices = [
    { id: 'a', away: true, relay: own('A') },
    { id: 'b', away: false, relay: own('B') },
    { id: 'c', away: true },                    // paired before ids per phone
    { id: 'd', away: false },
  ];
  assert.deepStrictEqual(wantedIds(shared, devices), [
    { id: 'A'.repeat(22), key: 'a'.repeat(43), device: 'a' },
    { id: 'S'.repeat(22), key: 's'.repeat(43), device: null },
  ]);
  // no older phone away from home: the shared id is not used
  assert.deepStrictEqual(wantedIds(shared, devices.filter((d) => d.id !== 'c')).map((w) => w.device), ['a']);
  // no shared id at all (a PC that never had one): older phones get nothing, nothing breaks
  assert.deepStrictEqual(wantedIds(null, devices).map((w) => w.device), ['a']);
  // a damaged entry counts as an older pairing; so does one that does not fit the relay's rules
  assert.deepStrictEqual(wantedIds(shared, [{ id: 'e', away: true, relay: { id: 1 } }]).map((w) => w.device), [null]);
  for (const relay of [{ id: '', key: '' }, { id: 'short', key: 'k'.repeat(43) }, { id: 'A'.repeat(22), key: 'k'.repeat(10) },
    { id: 'A'.repeat(21) + '/', key: 'k'.repeat(43) }, { id: 'A'.repeat(65), key: 'k'.repeat(43) }]) {
    assert.deepStrictEqual(wantedIds(shared, [{ id: 'e', away: true, relay }]).map((w) => w.device), [null], JSON.stringify(relay));
  }
  // a shared id that does not fit is not used either
  assert.deepStrictEqual(wantedIds({ id: 'x', key: 'y' }, [{ id: 'c', away: true }]), []);
  assert.deepStrictEqual(wantedIds(shared, []), []);
});

function fakeRelays() {
  const made = [];
  const createRelay = (o) => {
    const c = { o, started: false, stopped: false, start() { this.started = true; }, stop() { this.stopped = true; } };
    made.push(c);
    return c;
  };
  return { made, createRelay };
}

test('the pool starts one client per id, stops those no longer wanted, and tells which phone a relayed port is for', () => {
  const { made, createRelay } = fakeRelays();
  const states = [];
  const direct = [];
  const pool = createRelayPool({ createRelay, opts: { url: 'wss://relay.example', guard: null }, onState: (s) => states.push(s), onDirect: (d) => direct.push(d) });
  const A = { id: 'A'.repeat(22), key: 'a'.repeat(43), device: 'a' };
  const S = { id: 'S'.repeat(22), key: 's'.repeat(43), device: null };
  pool.sync([A, S]);
  assert.strictEqual(made.length, 2);
  assert.ok(made.every((c) => c.started && c.o.url === 'wss://relay.example'));
  assert.deepStrictEqual(made.map((c) => [c.o.id, c.o.key]), [[A.id, A.key], [S.id, S.key]]);
  assert.strictEqual(pool.state(), 'off');

  // the state shown is the best of all clients
  made[0].o.onState('retrying');
  made[1].o.onState('online');
  assert.strictEqual(pool.state(), 'online');
  made[1].o.onState('connecting');
  assert.strictEqual(pool.state(), 'connecting');
  assert.deepStrictEqual(states, ['retrying', 'online', 'connecting']);

  // relayed local ports belong to the id they came on
  made[0].o.onRelayed(50001, true);
  made[1].o.onRelayed(50002, true);
  assert.strictEqual(pool.deviceOf(50001), 'a');
  assert.strictEqual(pool.deviceOf(50002), null);
  assert.strictEqual(pool.deviceOf(50003), undefined);
  assert.ok(pool.isRelayedPort(50002) && !pool.isRelayedPort(50003));
  made[1].o.onRelayed(50002, false);
  assert.ok(!pool.isRelayedPort(50002));

  // the relay's switch is passed on
  made[0].o.onDirect(false);
  assert.deepStrictEqual(direct, [false]);

  // the same list again changes nothing; a phone that leaves loses its client and its ports at once
  pool.sync([A, S]);
  assert.strictEqual(made.length, 2);
  pool.sync([S]);
  assert.ok(made[0].stopped && !made[1].stopped);
  assert.strictEqual(pool.deviceOf(50001), undefined);
  assert.strictEqual(pool.size(), 1);
  assert.strictEqual(pool.state(), 'connecting');

  // a stopped client that still reports something is not listened to
  made[0].o.onRelayed(50009, true);
  made[0].o.onState('online');
  assert.strictEqual(pool.deviceOf(50009), undefined);
  assert.strictEqual(pool.state(), 'connecting');

  pool.stop();
  assert.ok(made[1].stopped);
  assert.strictEqual(pool.size(), 0);
  assert.strictEqual(pool.state(), 'off');
});

test('a pairing\'s id is registered with a short connection that ends once the relay took it (or refused, or after a while)', () => {
  const { made, createRelay } = fakeRelays();
  const registered = [];
  const timers = [];
  const pool = createRelayPool({ createRelay, opts: { url: 'wss://relay.example' }, onRegistered: (id) => registered.push(id),
    setTimer: (fn) => { timers.push(fn); return { unref() {} }; }, clearTimer: () => {} });
  const A = { id: 'A'.repeat(22), key: 'a'.repeat(43) };
  const B = { id: 'B'.repeat(22), key: 'b'.repeat(43) };
  const C = { id: 'C'.repeat(22), key: 'c'.repeat(43) };
  pool.register([A, B, C]);
  pool.register([A, B, C]);                    // already under way: no second connection
  assert.strictEqual(made.length, 3);
  assert.ok(made.every((c) => c.started));
  assert.deepStrictEqual(made.map((c) => c.o.id), [A.id, B.id, C.id]);
  made[0].o.onState('connecting');
  made[0].o.onState('online');                 // the relay took it: done, the connection closes
  assert.deepStrictEqual(registered, [A.id]);
  assert.ok(made[0].stopped);
  made[1].o.onState('refused');                // not taken: closed, not marked
  assert.ok(made[1].stopped);
  timers[2]();                                 // no answer in time: closed, tried again at the next sync
  assert.ok(made[2].stopped);
  assert.deepStrictEqual(registered, [A.id]);
  assert.strictEqual(pool.size(), 0, 'registering connections are not the ones that carry phones');
  assert.strictEqual(pool.state(), 'off');

  // an id that gets its lasting connection needs no registering one; its first "online" counts as registered too
  pool.register([B]);
  pool.sync([{ ...B, device: 'b' }]);
  assert.ok(made[3].stopped, 'the registering connection gave way');
  made[4].o.onState('online');
  assert.deepStrictEqual(registered, [A.id, B.id]);
  pool.register([B]);
  assert.strictEqual(made.length, 5);
  pool.stop();
});

test('an id listed twice stays with its first phone, also when it is the shared id', () => {
  const shared = { id: 'S'.repeat(22), key: 's'.repeat(43) };
  const A = { id: 'A'.repeat(22), key: 'a'.repeat(43) };
  assert.deepStrictEqual(wantedIds(shared, [{ id: 'a', away: true, relay: A }, { id: 'b', away: true, relay: { ...A } }]),
    [{ ...A, device: 'a' }]);
  // a phone whose own id equals the shared one keeps it; older phones are then refused on it rather than mixed in
  assert.deepStrictEqual(wantedIds(shared, [{ id: 'a', away: true, relay: { ...shared } }, { id: 'c', away: true }]),
    [{ ...shared, device: 'a' }]);
});

test('a registration ends at once when its id is no longer to be registered (phone removed, switch off, offline)', () => {
  const { made, createRelay } = fakeRelays();
  const registered = [];
  const pool = createRelayPool({ createRelay, opts: { url: 'wss://relay.example' }, onRegistered: (id) => registered.push(id),
    setTimer: () => ({}), clearTimer: () => {} });
  const A = { id: 'A'.repeat(22), key: 'a'.repeat(43) };
  const B = { id: 'B'.repeat(22), key: 'b'.repeat(43) };
  pool.register([A, B]);
  assert.strictEqual(pool.registering(), 2);
  pool.register([B]);                          // phone A removed while its id was being registered
  assert.ok(made[0].stopped && !made[1].stopped);
  assert.strictEqual(pool.registering(), 1);
  made[0].o.onState('online');                 // a late answer on the closed connection marks nothing
  assert.deepStrictEqual(registered, []);
  pool.register([]);                           // switch off or offline: nothing stays open
  assert.ok(made[1].stopped);
  assert.strictEqual(pool.registering(), 0);
  // entries that do not fit the relay's rules are not sent
  pool.register([{ id: 'short', key: 'k' }]);
  assert.strictEqual(made.length, 2);
});

test('older pairings move to an id of their own: given, registered, told in hello, ended on the first request with it', () => {
  const shared = { id: 'S'.repeat(22), key: 's'.repeat(43) };
  const own = { id: 'A'.repeat(22), key: 'a'.repeat(43) };
  const devices = [{ id: 'a', away: true, relay: { ...own } }, { id: 'c', away: true }, { id: 'e', away: false, relay: { id: 1 } }];
  assert.strictEqual(giveOwnIds(devices), true);
  assert.deepStrictEqual(devices[0].relay, own, 'a phone with an id keeps it');
  const c = devices[1];
  assert.match(c.relay.id, /^[A-Za-z0-9_-]{22,64}$/);
  assert.strictEqual(c.relay.moving, true);
  assert.strictEqual(devices[2].relay.moving, true, 'a damaged entry gets a new id too');
  assert.strictEqual(giveOwnIds(devices), false, 'nothing to do the second time');
  // while c moves, both its own id and the shared one are open
  assert.deepStrictEqual(wantedIds(shared, devices).map((w) => w.device), ['a', 'c', null]);

  // told in hello only once the relay has the id
  assert.strictEqual(relayIdToTell(c), undefined);
  c.relay.registered = true;
  assert.strictEqual(relayIdToTell(c), c.relay.id);
  assert.strictEqual(relayIdToTell(devices[0]), undefined, 'not moving: nothing to tell');

  // on the shared id: a moving phone yes, a phone with its own id no; another phone's id: never
  assert.strictEqual(relayCheck(c, null), null);
  assert.strictEqual(relayCheck(devices[0], null), 'wrong');
  assert.strictEqual(relayCheck(c, 'a'), 'wrong');
  assert.strictEqual(relayCheck({ id: 'old' }, null), null, 'a phone without any id: the shared id');
  assert.strictEqual(relayCheck({ id: 'old' }, 'old'), null);
  // the first request on its own id ends the move; then the shared id takes it no more and closes
  assert.strictEqual(relayCheck(c, 'c'), 'moved');
  assert.strictEqual(c.relay.moving, undefined);
  assert.strictEqual(relayCheck(c, 'c'), null);
  assert.strictEqual(relayCheck(c, null), 'wrong');
  assert.strictEqual(relayIdToTell(c), undefined);
  assert.deepStrictEqual(wantedIds(shared, devices.slice(0, 2)).map((w) => w.device), ['a', 'c']);
});

// ---------- the move as the phones do it (fixtures/relay-id-move.json, shared with Android and iOS) ----------
const MOVE = require('./fixtures/relay-id-move.json');
const RELAY_ID = /^[A-Za-z0-9_-]{22,64}$/;

// the rules of the fixture, written out: the reference the phone implementations are compared with
// the app's own check for relay addresses (Android Relay.validUrl)
const validRelayUrl = (u) => typeof u === 'string' && u.startsWith('wss://') && u.length <= 200
  && ((h) => h.includes('.') && !/^(10|127|192\.168|172\.(1[6-9]|2\d|3[01]))\.[\d.]+$/.test(h) && /^[A-Za-z0-9.-]+$/.test(h))(u.slice(6).split('/')[0].split(':')[0]);

function phoneHello(link, hello) {
  const told = hello.relay_id;
  if (typeof told !== 'string' || !RELAY_ID.test(told)) return { ...link };
  if (!link.relayUrl) return validRelayUrl(hello.relay_url) ? { ...link, relayUrl: hello.relay_url, relayId: told, oldRelayId: null } : { ...link };
  if (told === link.relayId || told === link.oldRelayId) return { ...link };
  return { ...link, relayId: told, oldRelayId: link.oldRelayId === null ? link.relayId : link.oldRelayId };
}

function phoneConnect(link, answer) {
  const tried = [link.relayId];
  let result = answer(link.relayId);
  let next = { ...link };
  if (result === '200') next.oldRelayId = null;
  if (result === '404' && link.oldRelayId !== null) {
    tried.push(link.oldRelayId);
    result = answer(link.oldRelayId);
    if (result === '403') next.oldRelayId = null;
  }
  return { tried, link: next };
}

test('the move as the phones do it: every case of the shared fixture', () => {
  assert.ok(MOVE.hello.length >= 10 && MOVE.connect.length >= 6);
  for (const c of MOVE.hello) assert.deepStrictEqual(phoneHello(c.link, c.hello), c.then, c.name);
  for (const c of MOVE.connect) {
    const asked = [];
    const out = phoneConnect(c.link, (id) => { asked.push(id); assert.ok(id in c.answers, `${c.name}: ${id} has no answer`); return c.answers[id]; });
    assert.deepStrictEqual(out, { tried: c.tried, link: c.then }, c.name);
    assert.deepStrictEqual(asked, c.tried, c.name);
    for (const r of Object.values(c.answers)) assert.ok(r in MOVE.results, `${c.name}: ${r}`);
  }
});

test('the move as the phones do it, against the PC: what it tells is taken, its answers end the move', () => {
  for (let i = 0; i < 50; i++) {
    const d = { id: 'p', relay: { ...newRelayId(), moving: true, registered: true } };
    assert.strictEqual(phoneHello({ relayUrl: 'wss://r', relayId: 'S'.repeat(22), oldRelayId: null }, { relay_id: relayIdToTell(d) }).relayId, d.relay.id);
  }
  const shared = { id: 'S'.repeat(22), key: 's'.repeat(43) };
  // a stand-in PC behind a stand-in relay: an id without a PC connection is a 404, else the PC's relayCheck decides
  function pc() {
    const c = { id: 'c', away: true };
    giveOwnIds([c]);
    c.relay.registered = true;
    const online = new Set([shared.id, c.relay.id]);
    const answer = (id) => {
      if (!online.has(id)) return '404';
      return relayCheck(c, id === shared.id ? null : 'c') === 'wrong' ? '403' : '200';
    };
    return { c, online, answer };
  }
  const start = { relayUrl: 'wss://r', relayId: shared.id, oldRelayId: null };

  // the plain way: told, connects on its own id, the move is over on both sides
  let p = pc();
  let link = phoneHello(start, { relay_id: relayIdToTell(p.c) });
  assert.deepStrictEqual(link, { ...start, relayId: p.c.relay.id, oldRelayId: shared.id });
  let out = phoneConnect(link, p.answer);
  assert.deepStrictEqual(out.tried, [p.c.relay.id]);
  assert.strictEqual(out.link.oldRelayId, null);
  assert.strictEqual(p.c.relay.moving, undefined);
  assert.strictEqual(relayIdToTell(p.c), undefined, 'nothing more to tell');

  // the own id's connection is not up: the shared id still takes the phone, and the move goes on
  p = pc();
  link = phoneHello(start, { relay_id: relayIdToTell(p.c) });
  p.online.delete(p.c.relay.id);
  out = phoneConnect(link, p.answer);
  assert.deepStrictEqual(out.tried, [p.c.relay.id, shared.id]);
  assert.deepStrictEqual(out.link, link);
  assert.strictEqual(p.c.relay.moving, true);

  // the PC ended the move already (the phone did not store that): the shared id answers 403, the phone drops it
  p = pc();
  link = phoneHello(start, { relay_id: relayIdToTell(p.c) });
  assert.strictEqual(relayCheck(p.c, 'c'), 'moved');
  p.online.delete(p.c.relay.id);
  out = phoneConnect(link, p.answer);
  assert.deepStrictEqual(out.link, { ...link, oldRelayId: null });
});

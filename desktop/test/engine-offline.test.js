// Windows test of 2.1.0 (N1): the switch of the desktop app sets the engine too, through /privacy/offline/desktop with
// a request only the desktop app can make, and the two stay equal ("offline" wins). node --test test/  (no Electron needed)
const test = require('node:test');
const assert = require('node:assert');
const { fakeEngine } = require('../testdata/fake-engine');
const { createGuard } = require('../netguard');
const { setEngineOffline, switchOffline, OFFLINE_PATH } = require('../engine-offline');

const response = (status, body) => ({ ok: status >= 200 && status < 300, status, json: async () => body });

test('the engine is asked with PUT, as a request of the desktop app, with the wanted state', async () => {
  const e = fakeEngine({ secret: 'k', answer: () => ({ status: 200, body: { offline: true } }) });
  const r = await setEngineOffline({ fetchFn: e.fetchImpl, apiUrl: 'http://127.0.0.1:8000', secret: 'k', on: true });
  assert.deepStrictEqual(r, { ok: true, offline: true });
  assert.strictEqual(e.urls[1], `http://127.0.0.1:8000${OFFLINE_PATH}`);
  assert.strictEqual(OFFLINE_PATH, '/api/v1/privacy/offline/desktop');
  assert.strictEqual(e.seen[0].method, 'PUT');
  assert.deepStrictEqual(e.seen[0].value, { enabled: true });
});

test('a refusal and an engine that cannot be reached are told apart', async () => {
  const refused = await setEngineOffline({ fetchFn: fakeEngine({ secret: 'x', answer: () => ({ status: 403, body: { detail: 'Not allowed' } }) }).fetchImpl, apiUrl: 'http://127.0.0.1:8000', secret: 'x', on: false });
  assert.deepStrictEqual(refused, { ok: false, reason: 'refused', status: 403, error: 'Not allowed' });
  const down = await setEngineOffline({ fetchFn: async () => { throw new Error('ECONNREFUSED'); }, apiUrl: 'http://127.0.0.1:8000', secret: 'x', on: false });
  assert.strictEqual(down.reason, 'unreachable');
  assert.match(down.error, /ECONNREFUSED/);
});

test('turning it on sets the app at once and the engine after it', async () => {
  const g = createGuard({ dir: null });
  const order = [];
  const r = await switchOffline({ guard: g, on: true, setEngine: async (on) => { order.push(['engine', on, g.isOffline()]); return { ok: true, offline: on }; } });
  assert.deepStrictEqual(order, [['engine', true, true]], 'the app was already offline when the engine was asked');
  assert.deepStrictEqual(r, { offline: true, engine: true, engineError: null, engineDetail: null });
});

test('turning it on while the engine cannot be reached keeps the app offline and says so', async () => {
  const g = createGuard({ dir: null });
  const r = await switchOffline({ guard: g, on: true, setEngine: async () => ({ ok: false, reason: 'unreachable', error: 'timeout' }) });
  assert.deepStrictEqual(r, { offline: true, engine: null, engineError: 'unreachable', engineDetail: 'timeout' });
});

test('turning it off asks the engine first, then turns the app off', async () => {
  const g = createGuard({ dir: null });
  g.setOffline(true);
  const order = [];
  const r = await switchOffline({ guard: g, on: false, setEngine: async (on) => { order.push(['engine', on, g.isOffline()]); return { ok: true, offline: false }; } });
  assert.deepStrictEqual(order, [['engine', false, true]]);
  assert.deepStrictEqual(r, { offline: false, engine: false, engineError: null, engineDetail: null });
  assert.strictEqual(g.isOffline(), false);
});

test('when the engine refuses to turn it off, the app stays offline too ("offline" wins)', async () => {
  const g = createGuard({ dir: null });
  g.setOffline(true);
  const r = await switchOffline({ guard: g, on: false, setEngine: async () => ({ ok: false, reason: 'refused', status: 403, error: 'Not allowed' }) });
  assert.deepStrictEqual(r, { offline: true, engine: null, engineError: 'refused', engineDetail: 'Not allowed' });
  assert.strictEqual(g.isOffline(), true);
});

test('when the engine cannot be reached, the app can still go online (first start: the engine is not there yet)', async () => {
  const g = createGuard({ dir: null });
  g.setOffline(true);
  const r = await switchOffline({ guard: g, on: false, setEngine: async () => { throw new Error('no secret yet'); } });
  assert.strictEqual(r.offline, false);
  assert.strictEqual(r.engine, null);
  assert.strictEqual(r.engineError, 'unreachable', 'and the answer says the engine was not changed');
});

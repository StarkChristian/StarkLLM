// The connection levels (connected, home, confidential) of the desktop app: the same table as the engine
// (tests/network-levels.json, backend/tests/test_network_levels.py). node --test
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const netlevel = require('../netlevel');
const { createGuard, FEATURES, OfflineError } = require('../netguard');
const { setEngineLevel, switchLevel, LEVEL_PATH, OFFLINE_PATH } = require('../engine-offline');

const TABLE = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'tests', 'network-levels.json'), 'utf8'));
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-level-'));
const expected = (level, zone, feature) => {
  const rule = TABLE.allowed[level][zone];
  return rule === 'all' || (rule !== 'none' && rule.includes(feature));
};
const ZONES = Object.keys(TABLE.allowed.connected);

test('the table: every level, zone and feature', () => {
  assert.deepStrictEqual(Object.keys(TABLE.allowed), netlevel.LEVELS);
  for (const level of netlevel.LEVELS) for (const zone of ZONES) for (const f of [...Object.keys(FEATURES), 'cloud_llm', 'mail_import', 'something_new']) {
    assert.strictEqual(netlevel.allows(level, zone, f), expected(level, zone, f), `${level} ${zone} ${f}`);
  }
  assert.strictEqual(netlevel.allows('later', 'internet', 'ui'), false, 'a level that is not known is closed');
});

test('every way out of the app follows the level', async () => {
  const hosts = { this_pc: '127.0.0.1', lan: '192.168.1.20', internet: 'example.org' };
  for (const level of netlevel.LEVELS) for (const [zone, host] of Object.entries(hosts)) for (const feature of ['update_check', 'phone_link', 'cloud_llm']) {
    const g = createGuard({ dir: null });
    g.setLevel(level);
    const ok = expected(level, zone, feature);
    const url = `http://${host}/x`;
    const hooks = {};
    g.attachSession({ webRequest: { onBeforeRequest: (f, cb) => { hooks.before = cb; }, onCompleted: () => {}, onErrorOccurred: () => {} } }, { feature });
    const cancelled = await new Promise((resolve) => hooks.before({ id: 1, url, method: 'GET' }, (r) => resolve(Boolean(r.cancel))));
    assert.strictEqual(cancelled, !ok, `window ${level} ${zone} ${feature}`);
    let sent = 0;
    const call = g.wrapFetch(async () => { sent++; return { status: 200, headers: { get: () => null } }; }, feature);
    if (ok) await call(url); else await assert.rejects(call(url), OfflineError);
    assert.strictEqual(sent, ok ? 1 : 0);
    const via = () => g.begin(feature, 'http://127.0.0.1:11434/api/pull', '', { via: url });
    if (ok) via(); else assert.throws(via, OfflineError, `a local program that connects for us: ${level} ${zone}`);
    if (zone !== 'this_pc') {
      const inbound = () => g.inbound('phone_link', host);
      if (expected(level, zone, 'phone_link')) inbound(); else assert.throws(inbound, OfflineError);
    }
  }
});

test('saved states: older versions, this version, and files that cannot be read', () => {
  for (const c of TABLE.states) {
    const dir = tmp();
    if (c.file !== null) fs.writeFileSync(path.join(dir, 'privacy.json'), c.file);
    const g = createGuard({ dir });
    assert.strictEqual(g.level(), c.level, `${c.why}: ${c.file}`);
    assert.strictEqual(g.isOffline(), c.level !== 'connected');
  }
  const dir = tmp();
  fs.mkdirSync(path.join(dir, 'privacy.json'));
  assert.strictEqual(createGuard({ dir }).level(), 'confidential', 'a state that cannot be opened is closed');
});

test('after a state that cannot be read the first-start question, whose default is "online", is not asked', () => {
  const dir = tmp();
  fs.writeFileSync(path.join(dir, 'privacy.json'), '{"offline": tr');
  assert.strictEqual(createGuard({ dir }).hasAsked(), true);
  assert.strictEqual(createGuard({ dir: tmp() }).hasAsked(), false);
});

test('a level survives a restart, and an older version reads it as closed', () => {
  for (const level of netlevel.LEVELS) {
    const dir = tmp();
    const g = createGuard({ dir });
    g.setLevel(level);
    g.markAsked();
    const again = createGuard({ dir });
    assert.strictEqual(again.level(), level);
    assert.strictEqual(again.hasAsked(), true);
    const saved = JSON.parse(fs.readFileSync(path.join(dir, 'privacy.json'), 'utf8'));
    assert.strictEqual(saved.offline === true, level !== 'connected');
    assert.deepStrictEqual(fs.readdirSync(dir), ['privacy.json'], 'no half-written file is left');
  }
  assert.throws(() => createGuard({ dir: null }).setLevel('open'), TypeError);
});

test('the old switch means confidential', () => {
  const g = createGuard({ dir: null });
  g.setLevel('home');
  g.setOffline(true);
  assert.strictEqual(g.level(), 'confidential');
  g.setOffline(false);
  assert.strictEqual(g.level(), 'connected');
});

const response = (status, body) => ({ ok: status < 300, status, json: async () => body });

test('the engine is told the level with the key of the desktop app', async () => {
  const seen = [];
  const r = await setEngineLevel({ fetchFn: async (url, o) => { seen.push([url, o]); return response(200, { offline: true, level: 'home' }); }, apiUrl: 'http://127.0.0.1:8000', key: 'k', level: 'home', tighten: true });
  assert.deepStrictEqual(r, { ok: true, offline: true, level: 'home', stopped: [] });
  assert.strictEqual(seen[0][0], `http://127.0.0.1:8000${LEVEL_PATH}`);
  assert.strictEqual(seen[0][1].headers['X-Desktop-Key'], 'k');
  assert.deepStrictEqual(JSON.parse(seen[0][1].body), { level: 'home', tighten: true });
});

test('an engine without levels is told on or off', async () => {
  for (const [level, enabled] of [['home', true], ['confidential', true], ['connected', false]]) {
    const seen = [];
    const fetchFn = async (url, o) => { seen.push([url, JSON.parse(o.body)]); return url.endsWith(LEVEL_PATH) ? response(404, {}) : response(200, { offline: enabled }); };
    const r = await setEngineLevel({ fetchFn, apiUrl: '', key: 'k', level });
    assert.deepStrictEqual(seen[1], [OFFLINE_PATH, { enabled }]);
    assert.strictEqual(r.level, enabled ? 'confidential' : 'connected');
  }
});

// an engine with a level, as backend/app/api/privacy.py
const engineAt = (start, seen = []) => {
  const e = { level: start, seen };
  e.set = async (level, tighten) => {
    e.seen.push([level, tighten]);
    e.level = tighten ? netlevel.stricter(level, e.level) : level;
    return { ok: true, offline: e.level !== 'connected', level: e.level };
  };
  return e;
};

test('closing acts in the app at once, before the engine answers; opening asks the engine first', async () => {
  const pairs = [];
  for (const from of netlevel.LEVELS) for (const to of netlevel.LEVELS) {
    const g = createGuard({ dir: null });
    g.setLevel(from);
    let during = null;
    const e = engineAt(from);
    await switchLevel({ guard: g, level: to, setEngine: async (l, t) => { during = g.level(); return e.set(l, t); } });
    assert.strictEqual(g.level(), to, `${from} -> ${to}`);
    assert.strictEqual(e.level, to);
    const closes = netlevel.rank(to) > netlevel.rank(from);
    assert.strictEqual(during, closes ? to : from, `${from} -> ${to} while the engine was asked`);
    pairs.push(closes);
  }
  assert.strictEqual(pairs.filter(Boolean).length, 3);
});

test('the stricter one wins: closing the app a little never opens the engine, and the app follows', async () => {
  const g = createGuard({ dir: null });
  const e = engineAt('confidential');
  const r = await switchLevel({ guard: g, level: 'home', setEngine: e.set });
  assert.strictEqual(e.level, 'confidential');
  assert.strictEqual(r.level, 'confidential');
});

test('an engine that cannot be reached never keeps the app open, nor the user out of the first download', async () => {
  const g = createGuard({ dir: null });
  const down = async () => { throw new Error('ECONNREFUSED'); };
  let r = await switchLevel({ guard: g, level: 'confidential', setEngine: down });
  assert.deepStrictEqual([r.level, r.engineError], ['confidential', 'unreachable']);
  r = await switchLevel({ guard: g, level: 'home', setEngine: down });
  assert.deepStrictEqual([r.level, r.engineError], ['home', 'unreachable']);
  r = await switchLevel({ guard: g, level: 'connected', setEngine: down });
  assert.deepStrictEqual([r.level, r.engineError], ['connected', 'unreachable']);
});

test('an engine that refuses to open keeps the app closed', async () => {
  for (const to of ['home', 'connected']) {
    const g = createGuard({ dir: null });
    g.setLevel('confidential');
    const r = await switchLevel({ guard: g, level: to, setEngine: async () => ({ ok: false, reason: 'refused', error: 'no' }) });
    assert.deepStrictEqual([r.level, r.engineError], ['confidential', 'refused']);
  }
});

test('the engine starts with the level of the app, in both kinds of engine', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  assert.match(src, /STARKLLM_NETWORK: guard\.level\(\)/);
  assert.match(src, /level: guard\.level\(\)/);
  const { nativeEnv } = require('../native-engine');
  const env = nativeEnv('C:\\pkg', { kbDir: 'C:\\kb', secret: 's', build: 'b', ollamaUrl: 'u', offline: true, level: 'home', env: {} });
  assert.strictEqual(env.STARKLLM_NETWORK, 'home');
  assert.strictEqual(env.STARKLLM_OFFLINE, '1', 'an older engine, which does not know the level, is closed');
  assert.match(fs.readFileSync(path.join(__dirname, '..', '..', 'docker-compose.yml'), 'utf8'), /STARKLLM_NETWORK=\$\{STARKLLM_NETWORK:-\}/);
});

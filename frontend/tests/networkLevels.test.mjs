// The connection level in the page: the stricter one of the engine and the desktop app is in force, the other follows.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readLevel, setLevel, readOffline, stricter, isTighter, LEVELS, OfflineSwitchError } from '../src/utils/privacy.js';

const rank = (l) => LEVELS.indexOf(l);
function setup({ engine = 'connected', app = null, oldEngine = false, refuse = false } = {}) {
  const s = { engine, app, calls: [], bridge: [], events: [] };
  globalThis.window = { dispatchEvent: (e) => s.events.push(e.detail), addEventListener() {}, removeEventListener() {} };
  globalThis.CustomEvent = class { constructor(type, o) { this.type = type; this.detail = o.detail; } };
  globalThis.fetch = async (url, o = {}) => {
    s.calls.push([o.method || 'GET', url, o.body ? JSON.parse(o.body) : null]);
    if (s.engine === null) throw new Error('not reachable');
    if (o.method === 'PUT') {
      if (refuse) return { ok: false, status: 403, json: async () => ({ detail: 'no' }) };
      s.engine = JSON.parse(o.body).level;
    }
    const body = { offline: s.engine !== 'connected', ...(oldEngine ? {} : { level: s.engine }) };
    return { ok: true, status: 200, json: async () => body };
  };
  if (app) window.starkllmDesktop = {
    getPrivacy: async () => ({ offline: s.app !== 'connected', level: s.app }),
    setNetworkLevel: async (level) => {
      s.bridge.push(level);
      s.app = level;
      if (s.engine !== null) s.engine = rank(level) > rank(s.engine) || level === 'connected' ? level : s.engine;
      return { offline: s.app !== 'connected', level: s.app, engineLevel: s.engine, engineError: s.engine === null ? 'unreachable' : null };
    },
  };
  return s;
}

test('every pair of levels: the stricter one is in force and both sides have it', async () => {
  for (const engine of LEVELS) for (const app of LEVELS) {
    const s = setup({ engine, app });
    const want = rank(engine) > rank(app) ? engine : app;
    const r = await readLevel('t');
    assert.equal(r.level, want, `${engine} ${app}`);
    assert.deepEqual([s.engine, s.app], [want, want], `${engine} ${app}: both follow`);
    assert.equal(s.calls.filter((c) => c[0] === 'PUT').length, 0, 'never with the account of the page');
    assert.equal((await readOffline('t')).offline, want !== 'connected');
  }
});

test('in a browser the engine decides; one without levels says only offline, which is confidential', async () => {
  for (const level of LEVELS) { setup({ engine: level }); assert.equal((await readLevel('t')).level, level); }
  setup({ engine: 'confidential', oldEngine: true });
  assert.equal((await readLevel('t')).level, 'confidential');
  setup({ engine: 'connected', oldEngine: true });
  assert.equal((await readLevel('t')).level, 'connected');
});

test('the app alone, while the engine cannot be reached', async () => {
  for (const app of LEVELS) { setup({ engine: null, app }); assert.equal((await readLevel('t')).level, app); }
});

test('setting a level in a browser asks the engine; a refusal is an error the panel can translate', async () => {
  const s = setup({ engine: 'connected' });
  assert.equal(await setLevel('t', 'home'), 'home');
  assert.deepEqual(s.calls, [['PUT', '/api/v1/privacy/level', { level: 'home' }]]);
  assert.deepEqual(s.events, [true]);
  setup({ engine: 'confidential', refuse: true });
  await assert.rejects(setLevel('t', 'connected'), (e) => e instanceof OfflineSwitchError && e.code === 'not_allowed');
});

test('setting a level in the desktop app goes through the bridge; an unreachable engine is said', async () => {
  const s = setup({ engine: 'connected', app: 'connected' });
  assert.equal(await setLevel('t', 'confidential'), 'confidential');
  assert.deepEqual([s.bridge, s.calls], [['confidential'], []]);
  setup({ engine: null, app: 'connected' });
  await assert.rejects(setLevel('t', 'home'), (e) => e.code === 'engine_unreachable');
});

test('a level the page does not know counts as the strictest', () => {
  assert.equal(stricter('later', 'home'), 'later');
  assert.equal(stricter('connected', 'home'), 'home');
});

test('tighter and looser', () => {
  for (const a of LEVELS) for (const b of LEVELS) assert.equal(isTighter(a, b), rank(a) > rank(b), `${a} ${b}`);
  assert.equal(isTighter('connected', 'later'), false, 'a level the page does not know is never opened without a question');
});

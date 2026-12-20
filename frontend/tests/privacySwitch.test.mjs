// The privacy switch of the top bar: Connected, Offline, Confidential. Switching, the question only before a less
// private level, the engine and the desktop app kept equal (the more private side wins), texts in every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { LEVELS, isLoosening, morePrivate, BLOCKS, installClipboardGuard } from '../src/utils/privacyLevel.js';
import { setLevel, readLevel, onLevelChange, OfflineSwitchError } from '../src/utils/privacy.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(SRC, ...p), 'utf8');

function setup({ engine = 'connected', refuse = false, bridge = null } = {}) {
  const calls = [];
  const events = [];
  const state = { engine };
  const listeners = {};
  globalThis.window = {
    dispatchEvent: (e) => { events.push([e.type, e.detail]); (listeners[e.type] || []).forEach((h) => h(e)); },
    addEventListener: (type, h) => { (listeners[type] = listeners[type] || []).push(h); },
    removeEventListener: (type, h) => { listeners[type] = (listeners[type] || []).filter((x) => x !== h); },
    ...(bridge ? { starkllmDesktop: bridge } : {}),
  };
  globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } };
  const answer = () => ({ offline: state.engine !== 'connected', level: state.engine });
  globalThis.fetch = async (url, opts = {}) => {
    calls.push({ url, method: opts.method || 'GET', body: opts.body && JSON.parse(opts.body) });
    if (url === '/api/v1/privacy/level') {
      const wanted = JSON.parse(opts.body).level;
      if (refuse && isLoosening(state.engine, wanted)) return { ok: false, status: 403, json: async () => ({ detail: 'no' }) };
      state.engine = wanted;
      return { ok: true, status: 200, json: async () => answer() };
    }
    if (url === '/api/v1/privacy/status') return { ok: true, status: 200, json: async () => answer() };
    throw new Error(`unexpected ${url}`);
  };
  return { calls, events, state };
}

function desktopBridge({ app = 'connected', engineError = null } = {}) {
  const seen = [];
  const s = { app };
  return {
    seen,
    s,
    getPrivacy: async () => ({ offline: s.app !== 'connected', level: s.app, localCounts: {} }),
    setPrivacyLevel: async (level) => {
      seen.push(level);
      if (!isLoosening(s.app, level) || engineError !== 'refused') s.app = level;
      return { offline: s.app !== 'connected', level: s.app, localCounts: {}, engine: engineError ? null : s.app !== 'connected', engineLevel: engineError ? null : s.app, engineError, engineDetail: engineError ? 'detail' : null };
    },
  };
}

test('three levels; only a step to a less private one is a loosening', () => {
  assert.deepEqual(LEVELS, ['connected', 'offline', 'confidential']);
  const loosening = [];
  for (const from of LEVELS) for (const to of LEVELS) if (isLoosening(from, to)) loosening.push(`${from}>${to}`);
  assert.deepEqual(loosening, ['offline>connected', 'confidential>connected', 'confidential>offline']);
  assert.equal(morePrivate('connected', 'confidential'), 'confidential');
});

test('the switch asks only before a less private level, and sets a more private one at once', () => {
  const src = read('components', 'PrivacySwitch.jsx');
  assert.match(src, /if \(isLoosening\(level, target\)\) setAsking\(target\);[^\n]*\n\s*else apply\(target\);/);
  assert.match(src, /\{asking && \(\s*<ConfirmDialog/);
  assert.match(src, /onConfirm=\{\(\) => apply\(asking\)\}/);
  assert.match(src, /onCancel=\{\(\) => setAsking\(null\)\}/);
  assert.match(src, /role="radiogroup"/);
  assert.match(src, /title=\{levelHelp\(l\)\}/, 'each level has a tooltip that says what it blocks');
});

test('in a browser, the engine is asked and its answer is the new level; every listener hears it', async () => {
  const { calls, events } = setup();
  const heard = [];
  const off = onLevelChange((l) => heard.push(l));
  assert.equal(await setLevel('tok', 'confidential'), 'confidential');
  assert.deepEqual(calls.map((c) => [c.url, c.method, c.body]), [['/api/v1/privacy/level', 'PUT', { level: 'confidential' }]]);
  assert.deepEqual(heard, ['confidential']);
  assert.deepEqual(events.map((e) => e[1]), ['confidential', true], 'the listeners of the fully offline switch hear "offline"');
  assert.equal(await setLevel('tok', 'offline'), 'offline');
  assert.equal(await setLevel('tok', 'connected'), 'connected');
  assert.deepEqual(heard, ['confidential', 'offline', 'connected']);
  off();
  await assert.rejects(setLevel('tok', 'public'), OfflineSwitchError);
});

test('a refusal of the engine is "not_allowed", nothing is announced, and the real level is read afterwards', async () => {
  const { events } = setup({ engine: 'confidential', refuse: true });
  await assert.rejects(setLevel('tok', 'connected'), (e) => e instanceof OfflineSwitchError && e.code === 'not_allowed');
  assert.deepEqual(events, []);
  assert.equal((await readLevel('tok')).level, 'confidential');
});

test('in the desktop app, the bridge sets app and engine; the page does not ask the engine with the account', async () => {
  const bridge = desktopBridge();
  const { calls } = setup({ bridge });
  assert.equal(await setLevel('tok', 'confidential'), 'confidential');
  assert.equal(await setLevel('tok', 'connected'), 'connected');
  assert.deepEqual(bridge.seen, ['confidential', 'connected']);
  assert.deepEqual(calls, []);
});

test('in the desktop app, a refusing engine keeps the level, and an unreachable one is told', async () => {
  const refused = desktopBridge({ app: 'confidential', engineError: 'refused' });
  setup({ engine: 'confidential', bridge: refused });
  await assert.rejects(setLevel('tok', 'connected'), (e) => e.code === 'failed');
  assert.equal(refused.s.app, 'confidential');
  const away = desktopBridge({ engineError: 'unreachable' });
  const { events } = setup({ bridge: away });
  await assert.rejects(setLevel('tok', 'offline'), (e) => e.code === 'engine_unreachable');
  assert.equal(events[0][1], 'offline', 'the app itself is offline, and the page shows it');
});

test('the more private side wins: a confidential app makes the engine confidential, and the other way round', async () => {
  const bridge = desktopBridge({ app: 'confidential' });
  setup({ engine: 'offline', bridge });
  assert.deepEqual(await readLevel('tok'), { level: 'confidential', desktop: 'confidential', engine: 'confidential' });
  assert.deepEqual(bridge.seen, ['confidential']);
  const behind = desktopBridge({ app: 'connected' });
  setup({ engine: 'offline', bridge: behind });
  assert.equal((await readLevel('tok')).level, 'offline');
  assert.deepEqual(behind.seen, ['offline']);
  assert.equal(behind.s.app, 'offline');
});

test('an engine or a desktop app of an earlier version knows on and off: that is offline', async () => {
  setup();
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({ offline: true }) });
  assert.equal((await readLevel('tok')).level, 'offline');
  const seen = [];
  const old = { getPrivacy: async () => ({ offline: false, localCounts: {} }), setOffline: async (on) => { seen.push(on); return { offline: on }; } };
  const { calls } = setup({ bridge: old });
  assert.equal(await setLevel('tok', 'confidential'), 'confidential');
  assert.deepEqual(seen, [true], 'the old app goes offline');
  assert.deepEqual(calls.map((c) => c.body), [{ level: 'confidential' }], 'and the engine keeps the level');
});

test('the table of Settings names every row, and matches the levels', () => {
  const panel = read('components', 'PrivacyPanel.jsx');
  for (const row of BLOCKS) {
    assert.ok(panel.includes(`case '${row.id}':`), `a name for ${row.id}`);
    assert.equal(row.connected, true, `${row.id}: connected allows everything`);
    if (!row.offline) assert.equal(row.confidential, false, `${row.id}: confidential blocks what offline blocks`);
  }
  assert.ok(BLOCKS.some((r) => r.offline && !r.confidential), 'confidential blocks more than offline');
  assert.ok(BLOCKS.some((r) => r.confidential), 'what is on this PC always works');
  assert.match(panel, /<PrivacySwitch /);
});

test('the switch is in the top bar of every page, and the features follow the level', () => {
  const app = read('App.jsx');
  assert.match(app, /<PrivacyBar token=\{token\} level=\{privacyLevel\}( helpTopic=\{pageHelp\} helpLabel=\{pageHelpLabel\})? \/>/); // 2.8.1: with the page's help
  assert.ok(app.indexOf('<PrivacyBar') < app.indexOf("activeView === 'dashboard' && ("), 'above every view');
  assert.match(app, /const offline = privacyLevel !== 'connected';/);
  assert.match(app, /installClipboardGuard\(/);
});

test('confidential: the copy buttons copy nothing and say why; afterwards the clipboard is as before', async () => {
  const written = [];
  class Clipboard { async writeText(text) { written.push(text); } }
  const clipboard = new Clipboard();
  let told = 0;
  const undo = installClipboardGuard(clipboard, () => { told += 1; });
  await assert.rejects(clipboard.writeText('a letter'));
  assert.deepEqual([written, told], [[], 1]);
  undo();
  await clipboard.writeText('ok');
  assert.deepEqual(written, ['ok']);
  assert.ok(!Object.prototype.hasOwnProperty.call(clipboard, 'writeText'));
  assert.doesNotThrow(() => installClipboardGuard(undefined, () => {})());
});

test('every text of the switch is translated in every UI language', () => {
  const sources = read('components', 'PrivacySwitch.jsx') + read('components', 'PrivacyPanel.jsx');
  const keys = ['Connected', 'Offline', 'Confidential', 'Privacy mode', 'Make StarkLLM less private?', 'Stay private', 'Switch to {mode}', 'What each mode blocks'];
  for (const k of keys) assert.ok(sources.includes(`t('${k}'`), `used: ${k}`);
  const dir = path.join(SRC, 'i18n');
  const files = fs.readdirSync(dir).filter((n) => /^[a-z]{2}\.json$/.test(n));
  assert.ok(files.length >= 9);
  for (const f of files) {
    const dict = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
    for (const k of keys) assert.ok(dict[k], `${f}: ${k}`);
    assert.ok(dict['Switch to {mode}'].includes('{mode}'), `${f}: the placeholder`);
  }
});

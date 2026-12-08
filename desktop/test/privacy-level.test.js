// The privacy switch (Connected / Offline / Confidential): one state in the network guard, enforced in the main
// process, kept across restarts; only a step to a less private level asks. node --test test/  (no Electron needed)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createGuard, OfflineError, LEVELS } = require('../netguard');
const { isLoosening, morePrivate, permissionBlocked, confirmLoosening, isLevel } = require('../privacy-level');
const { switchLevel, switchOffline, setEngineLevel, LEVEL_PATH, OFFLINE_PATH } = require('../engine-offline');
const { fakeEngine } = require('../testdata/fake-engine');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-level-'));
const fakeSession = () => {
  const hooks = {};
  return { hooks, webRequest: { onBeforeRequest: (f, cb) => { hooks.before = cb; }, onCompleted: () => {}, onErrorOccurred: () => {} } };
};
const ask = (hooks, url) => new Promise((resolve) => hooks.before({ id: 1, url, method: 'GET' }, resolve));

test('three levels, from connected to confidential', () => {
  assert.deepStrictEqual(LEVELS, ['connected', 'offline', 'confidential']);
  const g = createGuard({ dir: null });
  assert.strictEqual(g.getLevel(), 'connected');
  assert.strictEqual(g.isOffline(), false);
  assert.strictEqual(g.setLevel('offline'), 'offline');
  assert.ok(g.isOffline() && !g.isConfidential());
  assert.strictEqual(g.setLevel('confidential'), 'confidential');
  assert.ok(g.isOffline() && g.isConfidential(), 'confidential is offline, and more');
  assert.strictEqual(g.setLevel('connected'), 'connected');
  assert.ok(!g.isOffline() && !g.isConfidential());
  assert.throws(() => g.setLevel('public'), /level/);
  assert.ok(isLevel('offline') && !isLevel('public'));
});

test('it is the fully offline switch, not a second one', () => {
  const g = createGuard({ dir: null });
  g.setOffline(true);
  assert.strictEqual(g.getLevel(), 'offline');
  g.setLevel('confidential');
  g.setOffline(true); // "go offline" from the tray or a phone never makes a confidential app less private
  assert.strictEqual(g.getLevel(), 'confidential');
  g.setOffline(false);
  assert.strictEqual(g.getLevel(), 'connected');
});

test('enforcement in the main process: offline and confidential refuse every request that leaves this PC', async () => {
  for (const level of ['offline', 'confidential']) {
    const g = createGuard({ dir: null });
    g.setLevel(level);
    assert.throws(() => g.begin('update_check', 'https://api.github.com/x'), OfflineError, level);
    assert.throws(() => g.begin('mcp', 'http://192.168.1.20:8123/mcp'), OfflineError, `${level}: the home network too`);
    assert.throws(() => g.inbound('phone_link', '192.168.1.7'), OfflineError, `${level}: no phone`);
    let called = 0;
    const f = g.wrapFetch(async () => { called += 1; return { status: 200, headers: { get: () => null } }; }, 'update_check');
    await assert.rejects(f('https://github.com/x'), OfflineError);
    assert.strictEqual(called, 0, `${level}: nothing was sent`);
    const s = fakeSession();
    g.attachSession(s);
    assert.deepStrictEqual(await ask(s.hooks, 'https://example.com/a'), { cancel: true }, `${level}: the window`);
    assert.deepStrictEqual(await ask(s.hooks, 'http://127.0.0.1:8000/api'), {}, `${level}: this PC keeps working`);
    assert.ok(g.list().length >= 4 && g.list().every((e) => e.outcome === 'blocked'), `${level}: the attempts are listed as blocked`);
  }
  const open = createGuard({ dir: null });
  open.begin('update_check', 'https://api.github.com/x').finish({ status: 200 });
  assert.strictEqual(open.list()[0].outcome, 'ok', 'connected: allowed and listed');
});

test('the level is kept in the profile folder and survives a restart', () => {
  const dir = tmp();
  createGuard({ dir }).setLevel('confidential');
  assert.deepStrictEqual(JSON.parse(fs.readFileSync(path.join(dir, 'privacy.json'), 'utf8')), { offline: true, asked: false, level: 'confidential' });
  const again = createGuard({ dir });
  assert.strictEqual(again.getLevel(), 'confidential');
  assert.ok(again.isOffline());
  again.setLevel('offline');
  assert.strictEqual(createGuard({ dir }).getLevel(), 'offline');
  // a profile of an earlier version knows only on and off
  fs.writeFileSync(path.join(dir, 'privacy.json'), JSON.stringify({ offline: true, asked: true }));
  assert.strictEqual(createGuard({ dir }).getLevel(), 'offline');
  fs.writeFileSync(path.join(dir, 'privacy.json'), JSON.stringify({ offline: false, asked: true }));
  assert.strictEqual(createGuard({ dir }).getLevel(), 'connected');
});

test('only a step to a less private level is a loosening', () => {
  assert.strictEqual(isLoosening('connected', 'offline'), false);
  assert.strictEqual(isLoosening('connected', 'confidential'), false);
  assert.strictEqual(isLoosening('offline', 'confidential'), false);
  assert.strictEqual(isLoosening('offline', 'offline'), false);
  assert.strictEqual(isLoosening('offline', 'connected'), true);
  assert.strictEqual(isLoosening('confidential', 'offline'), true);
  assert.strictEqual(isLoosening('confidential', 'connected'), true);
  assert.strictEqual(morePrivate('offline', 'confidential'), 'confidential');
  assert.strictEqual(morePrivate('offline', 'connected'), 'offline');
});

test('the question before loosening: "stay private" is the default, and closing the dialog means no', async () => {
  const seen = [];
  const dialog = (response) => ({ showMessageBox: async (parent, opts) => { seen.push(opts); return { response }; } });
  assert.strictEqual(await confirmLoosening({ dialog: dialog(1) }), true);
  assert.strictEqual(await confirmLoosening({ dialog: dialog(0) }), false);
  assert.strictEqual(seen[0].defaultId, 0);
  assert.strictEqual(seen[0].cancelId, 0);
  assert.strictEqual(seen[0].buttons.length, 2);
});

test('confidential: the page may not write to the clipboard', () => {
  assert.strictEqual(permissionBlocked('clipboard-sanitized-write', 'confidential'), true);
  assert.strictEqual(permissionBlocked('clipboard-read', 'confidential'), true);
  assert.strictEqual(permissionBlocked('clipboard-sanitized-write', 'offline'), false);
  assert.strictEqual(permissionBlocked('clipboard-sanitized-write', 'connected'), false);
  assert.strictEqual(permissionBlocked('media', 'confidential'), false);
});

test('a more private level sets the app at once and the engine after it', async () => {
  const g = createGuard({ dir: null });
  const order = [];
  const r = await switchLevel({ guard: g, level: 'confidential', setEngine: async (level) => { order.push([level, g.getLevel()]); return { ok: true, offline: true, level }; } });
  assert.deepStrictEqual(order, [['confidential', 'confidential']], 'the app was confidential before the engine was asked');
  assert.deepStrictEqual(r, { level: 'confidential', offline: true, engine: true, engineLevel: 'confidential', engineError: null, engineDetail: null, stopped: [] });
  const down = await switchLevel({ guard: g, level: 'confidential', setEngine: async () => { throw new Error('ECONNREFUSED'); } });
  assert.strictEqual(down.level, 'confidential');
  assert.strictEqual(down.engineError, 'unreachable');
});

test('a less private level asks the engine first; when it refuses, the app stays where it was', async () => {
  const g = createGuard({ dir: null });
  g.setLevel('confidential');
  const order = [];
  const ok = await switchLevel({ guard: g, level: 'offline', setEngine: async (level) => { order.push(g.getLevel()); return { ok: true, offline: true, level }; } });
  assert.deepStrictEqual(order, ['confidential'], 'still confidential while the engine is asked');
  assert.strictEqual(ok.level, 'offline');
  const refused = await switchLevel({ guard: g, level: 'connected', setEngine: async () => ({ ok: false, reason: 'refused', status: 403, error: 'no' }) });
  assert.strictEqual(refused.level, 'offline');
  assert.strictEqual(refused.engineError, 'refused');
  const away = await switchLevel({ guard: g, level: 'connected', setEngine: async () => ({ ok: false, reason: 'unreachable', status: null, error: 'x' }) });
  assert.strictEqual(away.level, 'connected', 'first start: the engine is not there yet, nobody is locked out of the download');
});

test('the old switch still works through the same state', async () => {
  const g = createGuard({ dir: null });
  g.setLevel('confidential');
  const on = await switchOffline({ guard: g, on: true, setEngine: async () => ({ ok: true, offline: true }) });
  assert.strictEqual(on.offline, true);
  assert.strictEqual(g.getLevel(), 'confidential', '"offline" never loosens');
  await switchOffline({ guard: g, on: false, setEngine: async () => ({ ok: true, offline: false }) });
  assert.strictEqual(g.getLevel(), 'connected');
});

test('the engine is told the level, as a request of the desktop app; an engine of an earlier version gets on or off', async () => {
  const told = (e) => e.seen.map((x) => [x.method, x.path, x.value]);
  const modern = fakeEngine({ secret: 'k', answer: () => ({ status: 200, body: { offline: true, level: 'confidential' } }) });
  assert.deepStrictEqual(await setEngineLevel({ fetchFn: modern.fetchImpl, apiUrl: 'http://127.0.0.1:8000', secret: 'k', level: 'confidential' }), { ok: true, offline: true, level: 'confidential' });
  assert.deepStrictEqual(told(modern), [['PUT', LEVEL_PATH, { level: 'confidential' }]]);
  assert.strictEqual(modern.urls[1], `http://127.0.0.1:8000${LEVEL_PATH}`);
  const old = fakeEngine({ secret: 'k', answer: ({ path: where }) => (where === LEVEL_PATH ? { status: 404, body: { detail: 'Not Found' } } : { status: 200, body: { offline: true } }) });
  assert.deepStrictEqual(await setEngineLevel({ fetchFn: old.fetchImpl, apiUrl: 'http://127.0.0.1:8000', secret: 'k', level: 'confidential' }), { ok: true, offline: true, level: 'offline' });
  assert.deepStrictEqual(told(old), [['PUT', LEVEL_PATH, { level: 'confidential' }], ['PUT', OFFLINE_PATH, { enabled: true }]]);
  const no = fakeEngine({ secret: 'k', answer: () => ({ status: 403, body: { detail: 'Not allowed' } }) });
  const refused = await setEngineLevel({ fetchFn: no.fetchImpl, apiUrl: 'http://127.0.0.1:8000', secret: 'k', level: 'connected' });
  assert.deepStrictEqual([refused.ok, refused.reason, refused.status], [false, 'refused', 403]);
  // something else at the port of the engine: it is not told the level
  const other = fakeEngine({ secret: 'another', answer: () => ({ status: 200, body: { offline: false, level: 'connected' } }) });
  const away = await setEngineLevel({ fetchFn: other.fetchImpl, apiUrl: 'http://127.0.0.1:8000', secret: 'k', level: 'connected' });
  assert.deepStrictEqual([away.ok, away.reason], [false, 'unreachable']);
  assert.deepStrictEqual(other.seen, []);
});

test('confidential: no web task and no task in a project folder is started', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  const start = src.indexOf("if (getShared().isConfidential()) return { error: 'confidential' };");
  assert.ok(start > 0, 'the start of a task asks the guard');
  assert.ok(start < src.indexOf('terminal = createTerminal('), 'before the terminal of the project folder exists');
});

test('the main process: the page and the tray set the level through one function, and the permission handlers obey it', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(src, /ipcMain\.handle\('privacy:set-level'/);
  assert.match(src, /permissionBlocked\(permission, guard\.getLevel\(\)\)/);
  assert.match(src, /confirmLoosening\(/);
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8'), /setPrivacyLevel: \(level\) => ipcRenderer\.invoke\('privacy:set-level'/);
});

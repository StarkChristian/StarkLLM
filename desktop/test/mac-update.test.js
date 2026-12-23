// The in-app update on a Mac (mac-update.js, updates.js, docs/mac-update-design.md). It is switched off there
// (platform-features.js), so these tests switch it on themselves. macOS's own part is a stand-in here: whether
// Squirrel.Mac really replaces the app is shown only with two signed versions (docs/mac-update-test-plan.md).
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createUpdater } = require('../updates');
const { macNativeUpdater, appBundle, canReplace, stage } = require('../mac-update');

const EXE = '/Applications/StarkLLM.app/Contents/MacOS/StarkLLM';
const ACCEPT = 'update-downloaded';
const SILENT = 'no answer';
const settle = () => new Promise((r) => setTimeout(r, 5));
// Electron's autoUpdater as main.js gets it, with updates switched on
const wired = (native, log) => macNativeUpdater(() => {}, { log, platform: 'darwin', on: true, load: () => native });

// Electron's autoUpdater: each check ends with the next of the given answers
function fakeNative(answers, order = []) {
  const n = new EventEmitter();
  n.checks = 0;
  n.checkForUpdates = () => {
    n.checks++;
    order.push('stage');
    const a = answers.shift();
    if (a !== SILENT) setImmediate(() => (a === ACCEPT ? n.emit(ACCEPT) : n.emit('error', new Error(a))));
  };
  return n;
}

function mac({ answers, native = [ACCEPT], database = true, latest = '2.9.0', ...more }) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-macupd-'));
  if (database) {
    fs.mkdirSync(path.join(dir, 'data'));
    fs.writeFileSync(path.join(dir, 'data', 'starkllm.db'), 'chats');
  }
  const order = [];
  const seen = { dialogs: [], opened: [], spawned: 0, quit: 0, status: [], order };
  seen.log = [];
  const squirrel = wired(fakeNative(native, order), (m) => seen.log.push(m));
  const au = new EventEmitter();
  au.checkForUpdates = async () => ({ updateInfo: { version: latest } });
  au.downloadUpdate = async () => { order.push('download'); };
  au.quitAndInstall = () => { order.push('restart'); };
  const u = createUpdater({
    app: { getPath: () => dir, getVersion: () => '2.8.3', isPackaged: true },
    dialog: { showMessageBox: async (_w, o) => { seen.dialogs.push(o.message); return { response: answers.shift() ?? o.cancelId }; } },
    shell: { openExternal: (x) => seen.opened.push(x) },
    net: { fetch: async () => ({ ok: true, status: 200, json: async () => ({ tag_name: `v${latest}`, assets: [{ name: `StarkLLM-v${latest}-mac-arm64.dmg` }] }) }) },
    getWindow: () => null,
    onStatus: (s) => seen.status.push(s), log: (m) => seen.log.push(m),
    spawn: () => { seen.spawned++; throw new Error('a Mac starts no installer'); },
    quit: () => { seen.quit++; },
    autoUpdater: au, nativeUpdater: squirrel, platform: 'darwin', updatesOn: true, canReplace: () => true, appPath: EXE,
    ...more
  });
  const backups = () => (fs.existsSync(path.join(dir, 'backups')) ? fs.readdirSync(path.join(dir, 'backups')).length : 0);
  return { u, seen, squirrel, dir, backups };
}
const ask = (u) => u.check({ manual: true, inPage: true });

test('download, copy of the database, acceptance by macOS, restart: in this order, and no installer is started', async () => {
  let copies = -1;
  const m = mac({ answers: [0, 0] });
  const check = m.squirrel.checkForUpdates;
  m.squirrel.checkForUpdates = () => { copies = m.backups(); check(); };
  const r = await ask(m.u);
  assert.deepEqual(m.seen.order, ['download', 'stage', 'restart']);
  assert.equal(copies, 1, 'the database is copied before macOS gets the new version: it cannot be taken back then');
  assert.equal(r.installing, true);
  assert.equal(m.seen.spawned, 0);
  assert.equal(m.seen.quit, 0, 'macOS ends the app itself');
});

test('"When I quit": nothing restarts, and quitting starts nothing of ours', async () => {
  const m = mac({ answers: [0, 1] });
  await ask(m.u);
  m.u.installOnQuit();
  await new Promise(setImmediate);
  assert.deepEqual(m.seen.order, ['download', 'stage']);
  assert.equal(m.seen.spawned, 0);
});

test('a version macOS has already accepted is not downloaded again; only the restart is asked', async () => {
  const m = mac({ answers: [0, 1, 0] });
  await ask(m.u);
  await ask(m.u);
  assert.deepEqual(m.seen.order, ['download', 'stage', 'restart']);
  assert.equal(m.squirrel.checks, 1);
});

test('macOS refuses the new version: the old one stays, the user is told why and can open the download page', async () => {
  const m = mac({ answers: [0, 1], native: ['code signature does not fit'] });
  const r = await ask(m.u);
  assert.deepEqual(m.seen.order, ['download', 'stage'], 'no restart');
  assert.equal(r.stage, 'install');
  assert.equal(r.error, 'code signature does not fit');
  assert.equal(m.seen.dialogs.at(-1), 'The update could not be installed.');
  assert.equal(m.seen.opened.length, 1);
  assert.deepEqual(m.seen.status.at(-1), { phase: 'error', stage: 'install', error: 'code signature does not fit' });
});

test('"Try again" after a refusal hands the same download over once more', async () => {
  const m = mac({ answers: [0, 0, 0], native: ['disk full', ACCEPT] });
  await ask(m.u);
  assert.deepEqual(m.seen.order, ['download', 'stage', 'stage', 'restart']);
});

test('the database cannot be copied: macOS never gets the new version', async () => {
  const m = mac({ answers: [0, 0] });
  fs.writeFileSync(path.join(m.dir, 'backups'), 'a file where the folder should be');
  const r = await ask(m.u);
  assert.equal(r.backupFailed, true);
  assert.deepEqual(m.seen.order, ['download']);
});

test('where the app cannot be replaced, nothing is downloaded and the user is told to move it', async () => {
  const m = mac({ answers: [1], canReplace: () => false });
  const r = await ask(m.u);
  assert.equal(r.mustMove, true);
  assert.deepEqual(m.seen.order, []);
  assert.equal(m.backups(), 0);
});

test('canReplace: read-only copy, dmg, missing rights and a run from source', () => {
  const ok = () => {};
  const no = () => { throw new Error('EACCES'); };
  assert.equal(appBundle(EXE), '/Applications/StarkLLM.app');
  assert.equal(canReplace(EXE, ok), true);
  assert.equal(canReplace(EXE, no), false);
  assert.equal(canReplace(EXE, (p) => { if (p === '/Applications') no(); }), false, 'the folder counts too');
  assert.equal(canReplace('/private/var/folders/x/AppTranslocation/1/d/StarkLLM.app/Contents/MacOS/StarkLLM', ok), false);
  assert.equal(canReplace('/usr/local/bin/electron', ok), false);
});

test('while updates are off, macOS\'s updater is not even loaded', () => {
  const load = () => assert.fail('loaded');
  assert.equal(macNativeUpdater(() => {}, { platform: 'darwin', load }), null);
  assert.equal(macNativeUpdater(() => {}, { platform: 'win32', on: true, load }), null);
});

test('stage ends after its time limit, and leaves no listener behind', async () => {
  const n = new EventEmitter();
  n.checkForUpdates = () => {};
  await assert.rejects(stage(n, 20), /did not finish/);
  n.checkForUpdates = () => n.emit('update-not-available');
  await assert.rejects(stage(n, 1000), /no new version/);
  n.checkForUpdates = () => { throw new Error('no feed'); };
  await assert.rejects(stage(n, 1000), /no feed/);
  assert.deepEqual(n.eventNames(), []);
});

test('an error that comes when nobody waits any more is logged and does not end the app', async () => {
  const log = [];
  const n = wired(new EventEmitter(), (m) => log.push(m));
  n.checkForUpdates = () => setImmediate(() => n.emit(ACCEPT));
  await stage(n, 1000);
  n.emit('error', new Error('after success'));
  n.checkForUpdates = () => {};
  await assert.rejects(stage(n, 10), /did not finish/);
  n.emit('error', new Error('after the time limit'));
  n.emit('error', 'only a text');
  assert.deepEqual(log, ['macOS updater: after success', 'macOS updater: after the time limit', 'macOS updater: only a text']);
});

test('accepted after the time limit, the box is closed: it is logged, and the user is asked about the restart', async () => {
  const m = mac({ answers: [0, 2, 1], native: [SILENT], stageTimeoutMs: 10 });
  const r = await ask(m.u);
  assert.equal(r.stage, 'install', 'told as a failure first');
  m.squirrel.emit(ACCEPT);
  await settle();
  assert.equal(m.seen.dialogs.at(-1), 'StarkLLM 2.9.0 is ready to install.');
  assert.deepEqual(m.seen.status.at(-1), { phase: 'done' }, 'the page shows no failure any more');
  assert.ok(m.seen.log.some((l) => /accepted update 2\.9\.0 late/.test(l)));
  const boxes = m.seen.dialogs.length;
  m.squirrel.emit(ACCEPT);
  m.squirrel.emit('error', new Error('later still'));
  await settle();
  assert.equal(m.seen.dialogs.length, boxes, 'asked once');
  await ask(m.u);
  assert.deepEqual(m.seen.order, ['download', 'stage'], 'not loaded or handed over again');
});

for (const [name, answer] of [['"Try again"', 0], ['"Close"', 2]]) {
  test(`accepted while the box about the failure is still open, then ${name}: the restart is asked, nothing is handed over again`, async () => {
    let m = null;
    const answers = [0, answer, 0];
    const dialog = { showMessageBox: async (_w, o) => {
      m.seen.dialogs.push(o.message);
      if (o.message === 'The update could not be installed.') m.squirrel.emit(ACCEPT);
      return { response: answers.shift() };
    } };
    m = mac({ answers: [], native: [SILENT], stageTimeoutMs: 10, dialog });
    const r = await ask(m.u);
    assert.equal(r.installing, true);
    assert.deepEqual(m.seen.order, ['download', 'stage', 'restart']);
    assert.deepEqual(m.seen.dialogs.slice(-2), ['The update could not be installed.', 'StarkLLM 2.9.0 is ready to install.']);
  });
}

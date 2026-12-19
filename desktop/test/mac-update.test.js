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

// Electron's autoUpdater: each check ends with the next of the given answers
function fakeNative(answers, order = []) {
  const n = new EventEmitter();
  n.on('error', () => {}); // electron-updater listens too
  n.checks = 0;
  n.checkForUpdates = () => {
    n.checks++;
    order.push('stage');
    const a = answers.shift();
    setImmediate(() => (a === ACCEPT ? n.emit(ACCEPT) : n.emit('error', new Error(a))));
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
  const squirrel = fakeNative(native, order);
  const au = new EventEmitter();
  au.checkForUpdates = async () => ({ updateInfo: { version: latest } });
  au.downloadUpdate = async () => { order.push('download'); };
  au.quitAndInstall = () => { order.push('restart'); };
  const u = createUpdater({
    app: { getPath: () => dir, getVersion: () => '2.8.3', isPackaged: true },
    dialog: { showMessageBox: async (_w, o) => { seen.dialogs.push(o.message); return { response: answers.shift() ?? o.cancelId }; } },
    shell: { openExternal: (x) => seen.opened.push(x) },
    net: { fetch: async () => ({ ok: true, status: 200, json: async () => ({ tag_name: `v${latest}` }) }) },
    getWindow: () => null,
    onStatus: (s) => seen.status.push(s),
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
  assert.equal(macNativeUpdater(() => {}, 'darwin', load), null);
  assert.equal(macNativeUpdater(() => {}, 'win32', load), null);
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

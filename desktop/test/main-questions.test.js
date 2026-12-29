// What a script in the page could ask the main process for, but the user decides: another backup folder or passphrase, the key of
// the protection, phones. The real main.js with a fake Electron, in a process of its own.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { spawnSync } = require('child_process');

const SCRIPT = `
const Module = require('module'), path = require('path'), fs = require('fs'), os = require('os'), http = require('http'), crypto = require('crypto');
const D = process.env.DESK, tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'main-'));
process.env.SECRET_KEY = 'invented-' + 'k'.repeat(40);
const any = () => new Proxy(function () {}, { get: (t, k) => (k === 'then' ? undefined : k === Symbol.toPrimitive ? () => '' : any()), apply: () => any(), construct: () => any() });
const H = {}, O = {}, asked = []; let answer = false;
const app = { requestSingleInstanceLock: () => true, setAppUserModelId() {}, on() {}, quit() {}, whenReady: () => ({ then: (f) => { app.init = f; } }), getPath: (n) => path.join(tmp, n), getVersion: () => '0.0.0', getLocale: () => 'en', isPackaged: false, commandLine: { getSwitchValue: () => '', appendSwitch() {} } };
class BW { constructor() { return new Proxy(this, { get: (t, k) => (k === 'isDestroyed' ? () => true : k === 'then' ? undefined : any()) }); } static getAllWindows() { return []; } }
const fake = { app, ipcMain: { handle: (n, f) => { H[n] = f; }, on: (n, f) => { O[n] = f; } }, BrowserWindow: BW, Tray: any(), Menu: any(), nativeImage: any(), shell: any(), dialog: { showMessageBox: async (...a) => { const o = a.pop(); asked.push(o.message); return { response: answer ? 0 : 1 }; }, showOpenDialog: async () => ({ canceled: false, filePaths: ['/chosen/in/the/dialog'] }) }, net: any(), session: any(), safeStorage: { isEncryptionAvailable: () => false }, Notification: any(), desktopCapturer: any(), WebContentsView: any(), clipboard: any() };
const load = Module._load;
let backup = null, phone = null; const done = [];
Module._load = function (r, ...a) {
  if (r === 'electron') return fake;
  if (r === 'electron-updater') return { autoUpdater: any() };
  if (r === 'qrcode-generator') return any();
  const m = load.call(this, r, ...a);
  if (r === './backup-schedule') return { ...m, BackupScheduler: class { constructor(o) { backup = o; } status() { return { folder: '/of/now', hasPassphrase: true }; } configure(x) { done.push(['backup', x.folder, x.passphrase || '']); return {}; } } };
  if (r === './phonelink') return { ...m, createPhoneLink: (o) => { phone = o; return { status: () => ({ away: false, devices: [{ id: 'd1', name: 'Phone One', level: 'work' }] }), removeDevicesOf() {}, startPairing() { done.push(['pair']); return { uri: 'x' }; }, async preparePairing() { return this.startPairing(); }, setLevel(i, l) { done.push(['level', l]); return {}; }, setAway(o) { done.push(['away', o]); return {}; }, setPortMap(o) { done.push(['router', o]); return {}; }, setEnabled() {}, stop() {} }; } };
  return m;
};

const srv = http.createServer((q, s) => s.end(q.url.endsWith('/me') ? '{"username":"local"}' : '{}'));
srv.listen(0, '127.0.0.1', async () => {
  const port = srv.address().port;
  process.env.STARKLLM_API_PORT = String(port); process.env.STARKLLM_UI_PORT = String(port);
  process.chdir(D);
  require(path.join(D, 'main.js')); app.init();
  const ev = { senderFrame: { url: 'http://localhost:' + port + '/' }, sender: any() };
  const key = path.join(tmp, 'userData', 'protection');
  const call = async (n, ...a) => { try { return await H[n](ev, ...a); } catch (e) { return { error: e.message }; } };
  const out = {};
  const all = async () => {
    await call('backup:configure', { folder: '//server/of/the/page' });
    await call('backup:configure', { folder: '/of/now', passphrase: 'typed by a page' });
    await call('phone:set-level', 'd1', 'manage');
    await call('phone:set-away', true);
    await call('phone:set-port-map', true);
    return [done.splice(0), asked.splice(0)];
  };
  out.no = await all();
  out.forgetNo = await call('protection:forget-key');
  asked.length = 0;
  answer = true;
  out.yes = await all();
  out.forgetYes = await call('protection:forget-key');
  asked.length = 0;
  answer = false;
  await call('backup:choose-folder');
  await call('backup:configure', { folder: '/chosen/in/the/dialog', keep: 3 });
  await call('backup:configure', { folder: '/of/now', keep: 3 });
  await call('phone:set-level', 'd1', 'ask');
  await call('phone:set-away', false);
  await call('phone:set-port-map', false);
  out.without = [done.splice(0), asked.splice(0)];
  console.log('OUT' + JSON.stringify(out));
  process.exit(0);
});
`;

test('backup, protection and phones: the page asks, the user says yes in a dialog of the main process', () => {
  const r = spawnSync(process.execPath, ['-e', SCRIPT], { env: { ...process.env, DESK: path.join(__dirname, '..') }, encoding: 'utf8', timeout: 60000 });
  const line = r.stdout.split('\n').find((l) => l.startsWith('OUT'));
  assert.ok(line, r.stderr + r.stdout);
  const out = JSON.parse(line.slice(3));
  assert.deepEqual(out.no[0], [], 'nothing without a yes');
  assert.equal(out.no[1].length, 4);
  assert.equal(out.forgetNo.error, 'cancelled');
  assert.deepEqual(out.yes[0], [['backup', '/of/now', 'typed by a page'], ['level', 'manage'], ['away', true], ['router', true]], 'a folder of the page never');
  assert.deepEqual(out.forgetYes, { ok: true });
  assert.deepEqual(out.without, [[['backup', '/chosen/in/the/dialog', ''], ['backup', '/of/now', ''], ['level', 'ask'], ['away', false], ['router', false]], []], 'less than before needs no question');
});

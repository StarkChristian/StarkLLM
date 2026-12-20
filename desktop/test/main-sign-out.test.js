// Signing out of the account "local" ends it: the next page load is not signed in again. The real main.js with a fake
// Electron and a fake engine (invented accounts), in a process of its own.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { spawnSync } = require('child_process');

const SCRIPT = `
const Module = require('module'), path = require('path'), fs = require('fs'), os = require('os'), http = require('http'), crypto = require('crypto');
const D = process.env.DESK, tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'main-'));
process.env.SECRET_KEY = 'invented-' + 'k'.repeat(40);
const any = () => new Proxy(function () {}, { get: (t, k) => (k === 'then' ? undefined : k === Symbol.toPrimitive ? () => '' : any()), apply: () => any(), construct: () => any() });
const H = {}, O = {};
const app = { requestSingleInstanceLock: () => true, setAppUserModelId() {}, on() {}, quit() {}, whenReady: () => ({ then: (f) => { app.init = f; } }), getPath: (n) => path.join(tmp, n), getVersion: () => '0.0.0', getLocale: () => 'en', isPackaged: false, commandLine: { getSwitchValue: () => '', appendSwitch() {} } };
class BW { constructor() { return new Proxy(this, { get: (t, k) => (k === 'isDestroyed' ? () => true : k === 'then' ? undefined : any()) }); } static getAllWindows() { return []; } }
const fake = { app, ipcMain: { handle: (n, f) => { H[n] = f; }, on: (n, f) => { O[n] = f; } }, BrowserWindow: BW, Tray: any(), Menu: any(), nativeImage: any(), shell: any(), dialog: any(), net: any(), session: any(), safeStorage: { isEncryptionAvailable: () => false }, Notification: any(), desktopCapturer: any(), WebContentsView: any(), clipboard: any() };
const load = Module._load;
let backup = null, phone = null;
Module._load = function (r, ...a) {
  if (r === 'electron') return fake;
  if (r === 'electron-updater') return { autoUpdater: any() };
  if (r === 'qrcode-generator') return any();
  const m = load.call(this, r, ...a);
  if (r === './backup-schedule') return { ...m, BackupScheduler: class { constructor(o) { backup = o; } status() { return {}; } } };
  if (r === './phonelink') return { ...m, createPhoneLink: (o) => { phone = o; return { status: () => ({}), removeDevicesOf() {}, setEnabled() {}, stop() {} }; } };
  return m;
};
let mode = 409, down = false;
const mac = (c, ...p) => crypto.createHmac('sha256', process.env.SECRET_KEY).update([c, ...p].join('\\n')).digest('hex');
const srv = http.createServer((q, s) => { let b = ''; q.on('data', (c) => { b += c; }); q.on('end', () => {
  const port = srv.address().port;
  if (q.url === '/api/v1/engine/proof') { const c = JSON.parse(b).challenge, nonce = 'a'.repeat(96); return s.end(JSON.stringify({ v: 1, nonce, port, proof: mac('starkllm-engine-proof-v1', c, nonce, String(port)) })); }
  if (q.url === '/api/v1/auth/me') { if (down) { s.statusCode = 500; return s.end('{}'); } return s.end(JSON.stringify({ username: (q.headers.authorization || '').includes('LOCAL') ? 'local' : 'second' })); }
  if (q.url === '/api/v1/auth/desktop-session') { s.statusCode = mode; return s.end(mode === 200 ? JSON.stringify({ access_token: 'LOCAL-WITHOUT-PASSWORD' }) : '{}'); }
  s.end('{}');
}); });
srv.listen(0, '127.0.0.1', async () => {
  const port = srv.address().port;
  process.env.STARKLLM_API_PORT = String(port); process.env.STARKLLM_UI_PORT = String(port);
  process.chdir(D);
  require(path.join(D, 'main.js')); app.init();
  const ev = { senderFrame: { url: 'http://localhost:' + port + '/' }, sender: any() };
  const out = [];
  const say = async (what) => {
    const e = { ...ev }; O['desktop:local-token'](e);
    await H['backup:status'](ev); await H['phone:status'](ev);
    const api = await backup.getApi();
    out.push([what, e.returnValue, api ? api.token : null, phone.getApi().token || null]);
  };
  await say('start');
  await H['phone:user-session'](ev, 'LOCAL-PASSWORD-1'); await say('signed in');
  await H['phone:user-session'](ev, 'LOCAL-PASSWORD-2'); await say('new password');
  await H['phone:signed-out'](ev, 'LOCAL-PASSWORD-2'); await say('signed out');
  await H['phone:user-session'](ev, 'OTHER'); await say('second signed in');
  await H['phone:signed-out'](ev, 'OTHER'); await say('second signed out');
  await H['phone:user-session'](ev, 'LOCAL-PASSWORD-3'); down = true; await H['phone:signed-out'](ev, 'LOCAL-PASSWORD-3'); await say('signed out, engine does not answer'); down = false;
  await H['phone:user-session'](ev, 'LOCAL-PASSWORD-4'); await H['phone:signed-out'](ev, 'LOCAL-OLDER'); await say('signed out with an older session');
  mode = 200; await phone.refreshToken(); await say('no password chosen');
  await H['phone:user-session'](ev, 'LOCAL-WITHOUT-PASSWORD'); await say('the window uses it');
  await H['phone:signed-out'](ev, 'LOCAL-WITHOUT-PASSWORD'); await say('signed out without a password');
  mode = 409; await H['phone:user-session'](ev, 'LOCAL-PASSWORD-5'); await say('a password was chosen');
  await H['phone:signed-out'](ev, 'LOCAL-PASSWORD-5'); await say('signed out at last');
  console.log('RESULT ' + JSON.stringify(out));
  process.exit(0);
});
setTimeout(() => process.exit(1), 20000);
`;

test('a page gets a session of "local" only while it has no password; signing out ends the one with a password', () => {
  const r = spawnSync(process.execPath, ['-e', SCRIPT], { env: { ...process.env, DESK: path.join(__dirname, '..'), STARKLLM_RELAY_URL: 'ws://127.0.0.1:9' }, encoding: 'utf8', timeout: 60000 });
  const line = r.stdout.split('\n').find((l) => l.startsWith('RESULT '));
  assert.ok(line, r.stdout + r.stderr);
  // what happened, what a page load gets, what backups use, what phones of this PC use
  assert.deepEqual(JSON.parse(line.slice(7)), [
    ['start', null, null, null],
    ['signed in', null, 'LOCAL-PASSWORD-1', 'LOCAL-PASSWORD-1'],
    ['new password', null, 'LOCAL-PASSWORD-2', 'LOCAL-PASSWORD-2'],
    ['signed out', null, null, null],
    ['second signed in', null, null, null],
    ['second signed out', null, null, null],
    ['signed out, engine does not answer', null, null, null],
    ['signed out with an older session', null, null, null],
    ['no password chosen', 'LOCAL-WITHOUT-PASSWORD', 'LOCAL-WITHOUT-PASSWORD', 'LOCAL-WITHOUT-PASSWORD'],
    ['the window uses it', 'LOCAL-WITHOUT-PASSWORD', 'LOCAL-WITHOUT-PASSWORD', 'LOCAL-WITHOUT-PASSWORD'],
    ['signed out without a password', 'LOCAL-WITHOUT-PASSWORD', 'LOCAL-WITHOUT-PASSWORD', 'LOCAL-WITHOUT-PASSWORD'],
    ['a password was chosen', null, 'LOCAL-PASSWORD-5', 'LOCAL-PASSWORD-5'],
    ['signed out at last', null, null, null],
  ]);
});

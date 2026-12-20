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
let mode = 409, down = false, gone = false, given = 'LOCAL-WITHOUT-PASSWORD'; const asked = [];
const mac = (c, ...p) => crypto.createHmac('sha256', process.env.SECRET_KEY).update([c, ...p].join('\\n')).digest('hex');
const srv = http.createServer((q, s) => { let b = ''; q.on('data', (c) => { b += c; }); q.on('end', () => {
  const port = srv.address().port;
  if (q.url === '/api/v1/engine/proof') { const c = JSON.parse(b).challenge, nonce = 'a'.repeat(96); return s.end(JSON.stringify({ v: 1, nonce, port, proof: mac('starkllm-engine-proof-v1', c, nonce, String(port)) })); }
  if (q.url === '/api/v1/auth/me') { if (down) { s.statusCode = 500; return s.end('{}'); } return s.end(JSON.stringify({ username: (q.headers.authorization || '').includes('LOCAL') ? 'local' : 'second' })); }
  if (q.url === '/api/v1/auth/desktop-session') { asked.push(b); if (gone) return q.socket.destroy(); s.statusCode = mode; return s.end(mode === 200 ? JSON.stringify({ access_token: given }) : '{}'); }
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
  /*STEPS*/
  console.log('RESULT ' + JSON.stringify(out));
  process.exit(0);
});
setTimeout(() => process.exit(1), 20000);
`;

const SIGN_OUT = `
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
`;

function run(steps) {
  const r = spawnSync(process.execPath, ['-e', SCRIPT.replace('/*STEPS*/', () => steps)], { env: { ...process.env, DESK: path.join(__dirname, '..'), STARKLLM_RELAY_URL: 'ws://127.0.0.1:9' }, encoding: 'utf8', timeout: 60000 });
  const line = r.stdout.split('\n').find((l) => l.startsWith('RESULT '));
  assert.ok(line, r.stdout + r.stderr);
  return JSON.parse(line.slice(7));
}

test('a page gets a session of "local" only while it has no password; signing out ends the one with a password', () => {
  // what happened, what a page load gets, what backups use, what phones of this PC use
  assert.deepEqual(run(SIGN_OUT), [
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

// A backup was restored: the engine refuses the sessions of before. token(): a session as the page has it.
const RESTORED = `
  const token = (body) => 'x.' + Buffer.from(JSON.stringify(body)).toString('base64url') + '.x';
  const renew = (body, from = ev) => H['desktop:renew-session'](from, token(body));
  await say('start'); out.length = 0;
  mode = 200; given = 'LOCAL-BEFORE'; await phone.refreshToken(); await say('before');
  asked.length = 0; given = 'LOCAL-AFTER';
  out.push(['together', await Promise.all([renew({ sub: 'local' }), renew({ sub: 'local' })]), asked.slice()]);
  await say('restored');
  asked.length = 0;
  out.push(['another account', await renew({ sub: 'second' })]);
  out.push(['a phone', await renew({ sub: 'local', kind: 'phone' })]);
  out.push(['nothing', await H['desktop:renew-session'](ev, '')]);
  out.push(['another page', await renew({ sub: 'local' }, { ...ev, senderFrame: { url: 'http://192.168.0.9:3000/' } })]);
  out.push(['asked for these', asked.length]);
  mode = 423; out.push(['locked', await renew({ sub: 'local' })]); await say('locked');
  mode = 500; out.push(['an error', await renew({ sub: 'local' })]); await say('an error');
  gone = true; out.push(['no answer', await renew({ sub: 'local' })]); await say('no answer'); gone = false;
  mode = 200; given = undefined; out.push(['no session in it', await renew({ sub: 'local' })]); await say('no session in it');
  mode = 409; out.push(['refused', await renew({ sub: 'local' })]); await say('refused');
  out.push(['always as "again"', asked.length === 5 && asked.every((b) => JSON.parse(b).again === true)]);
  // a phone asks as the start of the app does: an account the engine only signs in then is signed in again too
  asked.length = 0; mode = 200; given = 'LOCAL-LATER'; await phone.refreshToken(); await say('a phone asked');
  out.push(['as at the start', asked.map((b) => Boolean(b && JSON.parse(b).again))]);
  mode = 423; await phone.refreshToken(); await say('a phone asked while locked');
  mode = 409;
  await H['phone:user-session'](ev, 'LOCAL-PASSWORD'); await H['phone:signed-out'](ev, 'LOCAL-PASSWORD');
  out.push(['signed out', await renew({ sub: 'local' })]); await phone.refreshToken(); await say('signed out');
`;

test('after a restored backup only a window of "local" gets a new session, and only when the engine gives one', () => {
  assert.deepEqual(run(RESTORED), [
    ['before', 'LOCAL-BEFORE', 'LOCAL-BEFORE', 'LOCAL-BEFORE'],
    ['together', [{ token: 'LOCAL-AFTER' }, { token: 'LOCAL-AFTER' }], ['{"again":true}']],
    ['restored', 'LOCAL-AFTER', 'LOCAL-AFTER', 'LOCAL-AFTER'],
    ['another account', { error: 'not-local' }],
    ['a phone', { error: 'not-local' }],
    ['nothing', { error: 'not-local' }],
    ['another page', { error: 'not-allowed' }],
    ['asked for these', 0],
    ['locked', { error: 'failed' }],
    // whatever goes wrong, the session there was stays: it may still work
    ['locked', 'LOCAL-AFTER', 'LOCAL-AFTER', 'LOCAL-AFTER'],
    ['an error', { error: 'failed' }],
    ['an error', 'LOCAL-AFTER', 'LOCAL-AFTER', 'LOCAL-AFTER'],
    ['no answer', { error: 'failed' }],
    ['no answer', 'LOCAL-AFTER', 'LOCAL-AFTER', 'LOCAL-AFTER'],
    ['no session in it', { error: 'failed' }],
    ['no session in it', 'LOCAL-AFTER', 'LOCAL-AFTER', 'LOCAL-AFTER'],
    ['refused', { error: 'refused' }],
    ['refused', 'LOCAL-AFTER', 'LOCAL-AFTER', 'LOCAL-AFTER'],
    ['always as "again"', true],
    ['a phone asked', 'LOCAL-LATER', 'LOCAL-LATER', 'LOCAL-LATER'],
    ['as at the start', [false]],
    ['a phone asked while locked', 'LOCAL-LATER', 'LOCAL-LATER', 'LOCAL-LATER'],
    ['signed out', { error: 'refused' }],
    ['signed out', null, null, null],
  ]);
});

test('a phone cannot ask the engine for the session of this PC', () => {
  const { isAllowed } = require('../phonelink');
  for (const url of ['/api/v1/auth/desktop-session', '/api/v1/auth/desktop-session/', '/api/v1/auth/phone-session']) assert.ok(!isAllowed('POST', url), url);
});

// "Open StarkLLM anyway" on the page that says what is missing (no Ollama yet): the person is signed in as after any other
// start, not asked for an account nobody has. The real main.js with a fake Electron and a fake engine, in a process of its own.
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
const app = { requestSingleInstanceLock: () => true, on() {}, quit() {}, setAppUserModelId() {}, whenReady: () => ({ then: (f) => { app.init = f; } }), getPath: (n) => path.join(tmp, n), getVersion: () => '0.0.0', getLocale: () => 'en', isPackaged: false, commandLine: { getSwitchValue: () => '', appendSwitch() {} } };
const on = {}, loaded = [];
const contents = { on: (n, f) => { on[n] = f; }, getURL: () => 'data:text/html;charset=utf-8,missing', executeJavaScript: async () => {} };
class BW { constructor() { return new Proxy(this, { get: (t, k) => (k === 'isDestroyed' ? () => false : k === 'then' ? undefined : k === 'webContents' ? new Proxy(contents, { get: (c, n) => (n in c ? c[n] : any()) }) : k === 'loadURL' ? async (u) => { loaded.push(u); } : k === 'loadFile' ? () => new Promise(() => {}) : any()) }); } static getAllWindows() { return []; } }
const fake = { app, ipcMain: { handle: (n, f) => { H[n] = f; }, on: (n, f) => { O[n] = f; } }, BrowserWindow: BW, Tray: any(), Menu: any(), nativeImage: any(), shell: any(), dialog: any(), net: any(), session: any(), safeStorage: { isEncryptionAvailable: () => false }, Notification: any(), desktopCapturer: any(), WebContentsView: any(), clipboard: any() };
const load = Module._load;
let backup = null, phone = null;
Module._load = function (r, ...a) {
  if (r === 'electron') return fake;
  if (r === 'electron-updater') return { autoUpdater: any() };
  if (r === 'qrcode-generator') return any();
  const m = load.call(this, r, ...a);
  if (r === './backup-schedule') return { ...m, BackupScheduler: class { constructor(o) { backup = o; } status() { return {}; } } };
  if (r === './phonelink') return { ...m, createPhoneLink: (o) => { phone = o; return { start: async () => {}, status: () => ({}), removeDevicesOf() {}, setEnabled() {}, stop() {} }; } };
  return m;
};
const asked = [];
const mac = (c, ...p) => crypto.createHmac('sha256', process.env.SECRET_KEY).update([c, ...p].join('\\n')).digest('hex');
const srv = http.createServer((q, s) => { let b = ''; q.on('data', (c) => { b += c; }); q.on('end', () => {
  const port = srv.address().port;
  if (q.url === '/api/v1/engine/proof') { const c = JSON.parse(b).challenge, nonce = 'a'.repeat(96); return s.end(JSON.stringify({ v: 1, nonce, port, proof: mac('starkllm-engine-proof-v1', c, nonce, String(port)) })); }
  if (q.url === '/api/v1/auth/me') { return s.end(JSON.stringify({ username: (q.headers.authorization || '').includes('LOCAL') ? 'local' : 'second' })); }
  if (q.url === '/api/v1/auth/desktop-session') { asked.push(loaded.length); return s.end(JSON.stringify({ access_token: 'LOCAL' })); }
  s.end('{}');
}); });
srv.listen(0, '127.0.0.1', async () => {
  const port = srv.address().port, home = 'http://localhost:' + port + '/';
  process.env.STARKLLM_API_PORT = String(port); process.env.STARKLLM_UI_PORT = String(port);
  process.chdir(D);
  require(path.join(D, 'main.js')); app.init();
  await new Promise((r) => setTimeout(r, 500));
  asked.length = 0; loaded.length = 0;
  on['will-navigate']({ preventDefault() {} }, 'starkllm-continue://go');
  const until = Date.now() + 10000;
  while (!loaded.length && Date.now() < until) await new Promise((r) => setTimeout(r, 50));
  const e = { senderFrame: { url: home }, sender: any() }; O['desktop:local-token'](e);
  console.log('RESULT ' + JSON.stringify({ askedBeforeThePage: asked[0] === 0, page: loaded.map((u) => u.startsWith(home.slice(0, -1))), session: e.returnValue }));
  process.exit(0);
});
setTimeout(() => process.exit(1), 20000);
`;

test('"Open StarkLLM anyway" signs the person in before it shows the app', () => {
  const r = spawnSync(process.execPath, ['-e', SCRIPT], { env: { ...process.env, DESK: path.join(__dirname, '..'), STARKLLM_RELAY_URL: 'ws://127.0.0.1:9' }, encoding: 'utf8', timeout: 60000 });
  const line = r.stdout.split('\n').find((l) => l.startsWith('RESULT '));
  assert.ok(line, r.stdout + r.stderr);
  assert.deepEqual(JSON.parse(line.slice(7)), { askedBeforeThePage: true, page: [true], session: 'LOCAL' });
});

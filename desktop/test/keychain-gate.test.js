// The key store of the computer is asked when it is needed, never at the start (keychain-gate.js). A Mac may put a
// question about its Keychain on the screen; the plain calls of Electron's safeStorage wait for the answer and hold the
// whole app. On a Mac only the calls that return a promise are used (a worker thread), also after the yes. These tests
// use a safeStorage whose plain calls always count as "the app hangs", and whose other calls open only after the yes.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const { createKeychainGate, KeyStoreError } = require('../keychain-gate');
const { DataKeyManager } = require('../data-key');
const { MailSecrets } = require('../mail-secrets');
const { CloudKeys } = require('../cloud-key');
const { createSecretStore } = require('../secret-store');
const i18n = require('../i18n');

// a Mac: answer 'yes' | 'no' | 'throws' | 'never' (the question stays on the screen). hung: plain calls (each one reads
// the Keychain on the main thread).
function macStorage(answer) {
  const s = { hung: 0, asked: 0, answer, open: false };
  const plain = () => () => { s.hung += 1; throw new Error('the app would hang here'); };
  s.api = {
    isEncryptionAvailable: plain(() => true),
    encryptString: plain((text) => Buffer.from(`sealed:${text}`)),
    decryptString: plain((buf) => String(buf).replace(/^sealed:/, '')),
    isAsyncEncryptionAvailable: () => {
      s.asked += 1;
      if (s.answer === 'never') return new Promise(() => {});
      if (s.answer === 'throws') return Promise.reject(new Error('User denied access'));
      s.open = s.answer === 'yes';
      return Promise.resolve(s.open);
    },
    encryptStringAsync: async (text) => Buffer.from(`sealed:${text}`),
    decryptStringAsync: async (buf) => { if (!s.open) throw new Error('the Keychain is closed'); return { shouldReEncrypt: false, result: String(buf).replace(/^sealed:/, '') }; },
  };
  return s;
}
const mac = (answer) => { const s = macStorage(answer); return { s, gate: createKeychainGate({ safeStorage: s.api, platform: 'darwin' }) }; };
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'keychain-'));
const plainFiles = (dir, secret) => fs.readdirSync(dir).filter((f) => fs.readFileSync(path.join(dir, f)).includes(secret));

test('a Mac: making the door and asking for its state never touches the plain calls', () => {
  const { s, gate } = mac('never');
  assert.equal(gate.asks, true);
  assert.equal(gate.state(), 'unknown');
  assert.equal(gate.available(), false);
  assert.equal(gate.keyStore().isAvailable(), false);
  assert.equal(gate.note(), null);
  assert.deepEqual([s.hung, s.asked], [0, 0]);
});

test('a Mac whose question stays on the screen: nothing waits for it, the features say so', async () => {
  const { s, gate } = mac('never');
  const started = Date.now();
  assert.equal(await gate.settle(30), 'asking');
  assert.ok(Date.now() - started < 2000);
  assert.equal(gate.available(), false);
  assert.match(gate.note(), /macOS is asking/);
  await assert.rejects(gate.need(30), (e) => e instanceof KeyStoreError && e.code === 'keychain-asking' && /answer that question/.test(e.message));
  await assert.rejects(gate.keyStore().wrap(Buffer.alloc(32)), (e) => e.code === 'keychain-asking');
  await assert.rejects(gate.openText(Buffer.from('x')), (e) => e.code === 'keychain-asking');
  assert.deepEqual([s.hung, s.asked], [0, 1], 'asked once, in the background');
});

test('a Mac that says no (or fails): the key store is closed, and the user is told in the language of the app', async () => {
  for (const answer of ['no', 'throws']) {
    const { s, gate } = mac(answer);
    assert.equal(await gate.ask(), false);
    assert.equal(gate.state(), 'refused');
    assert.equal(gate.available(), false);
    await assert.rejects(gate.sealText('secret'), (e) => e.code === 'keychain-refused');
    assert.match(gate.note(), /was not allowed/);
    assert.equal(s.hung, 0);
  }
  const { gate } = mac('no');
  await gate.ask();
  i18n.setLanguage('de');
  try {
    assert.match(gate.note(), /Schlüsselbund/);
    await assert.rejects(gate.need(10, { again: false }), (e) => e.code === 'keychain-refused' && /Schlüsselbund/.test(e.message));
  } finally {
    i18n.setLanguage('en');
  }
});

test('a Mac: after a no, what the user asks for asks macOS again; reading in the background does not', async () => {
  const { s, gate } = mac('no');
  const ready = [];
  gate.whenReady(() => ready.push('ready'));
  await gate.ask();
  await assert.rejects(gate.need(10, { again: false }));
  assert.equal(s.asked, 1);
  s.answer = 'yes';
  assert.equal(await gate.need(10), true);
  assert.equal(s.asked, 2);
  assert.equal(gate.state(), 'ready');
  assert.deepEqual(ready, ['ready']);
  assert.equal(await gate.openText(await gate.sealText('secret')), 'secret');
  assert.equal(s.hung, 0);
});

test('a Mac that says yes: the key store works as before, and what waited runs once', async () => {
  const { s, gate } = mac('yes');
  const seen = [];
  gate.whenReady(() => seen.push('ready'));
  gate.whenSettled(() => seen.push('settled'));
  assert.deepEqual(seen, []);
  assert.equal(await gate.settle(1000), 'ready');
  assert.deepEqual(seen, ['ready', 'settled']);
  const store = gate.keyStore();
  assert.equal(store.isAvailable(), true);
  const key = Buffer.from('0123456789abcdef0123456789abcdef');
  assert.deepEqual(await store.unwrap(await store.wrap(key)), key);
  assert.deepEqual([s.hung, s.asked], [0, 1], 'no plain call, also after the yes');
});

test('Windows: the plain calls as before, no question, no waiting', async () => {
  const calls = [];
  const safeStorage = {
    isEncryptionAvailable: () => { calls.push('available'); return true; },
    encryptString: (text) => Buffer.from(`dpapi:${text}`),
    decryptString: (buf) => String(buf).replace(/^dpapi:/, ''),
    isAsyncEncryptionAvailable: () => { calls.push('async'); return Promise.resolve(true); },
    encryptStringAsync: async () => { calls.push('async'); return Buffer.alloc(1); },
  };
  const gate = createKeychainGate({ safeStorage, platform: 'win32' });
  assert.equal(gate.asks, false);
  assert.deepEqual(calls, [], 'nothing is asked when the door is made');
  assert.equal(gate.state(), 'ready');
  assert.equal(await gate.settle(5000), 'ready');
  assert.equal(await gate.need(), true);
  assert.equal(gate.note(), null);
  let ran = 0;
  gate.whenReady(() => { ran += 1; });
  gate.whenSettled(() => { ran += 1; });
  assert.equal(ran, 2);
  const store = gate.keyStore();
  assert.equal(store.name, 'electron-safe-storage');
  assert.equal(String(await store.wrap(Buffer.from('k'))), `dpapi:${Buffer.from('k').toString('base64')}`, 'the same bytes as createSafeStorageKeyStore');
  assert.deepEqual(await store.unwrap(await store.wrap(Buffer.from('key'))), Buffer.from('key'));
  assert.ok(!calls.includes('async'));
  // no key store (before Electron is ready, Linux without a keyring): not available, and still no question
  const none = createKeychainGate({ safeStorage: { isEncryptionAvailable: () => true, getSelectedStorageBackend: () => 'basic_text' }, platform: 'linux' });
  assert.deepEqual([none.state(), none.available(), none.note(), await none.need()], ['none', false, null, false]);
});

test('a closed Keychain: no password or key is written in the clear, and what was saved is kept', async () => {
  const { s, gate } = mac('no');
  await gate.ask();
  const dir = tmp();
  const secret = 'Tr0ub4dor-invented';
  const cloudSecret = `sk-${'a1B2'.repeat(10)}`;

  const keys = new DataKeyManager({ dir, keyStore: gate.keyStore() });
  assert.equal(keys.status().keyStoreAvailable, false);
  await assert.rejects(keys.create(), (e) => e.code === 'no-key-store');

  const mail = new MailSecrets({ dir, keyStore: gate.keyStore() });
  assert.equal(mail.available(), false);
  await assert.rejects(mail.set(1, secret), (e) => e.code === 'no-key-store');

  const cloud = new CloudKeys({ dir, keyStore: gate.keyStore() });
  assert.equal(await cloud.set({ id: 1, name: 'a' }, cloudSecret, ''), 'session', 'in memory until the app ends');

  const file = path.join(dir, 'connections-secrets.json');
  const connections = createSecretStore({ platform: 'darwin', file,
    seal: async (t) => { await gate.need(10, { again: false }); return (await gate.sealText(t)).toString('base64'); },
    unseal: async (d) => { await gate.need(10, { again: false }); return gate.openText(Buffer.from(d, 'base64')); } });
  await assert.rejects(connections.set('c1/token', secret), (e) => e.code === 'keychain-refused');
  assert.equal(fs.existsSync(file), false);

  for (const text of [secret, cloudSecret]) assert.deepEqual(plainFiles(dir, text), []);
  assert.equal(s.hung, 0);
});

test('a key that was saved before: a closed Keychain does not ask for the recovery key, and the key opens after the yes', async () => {
  const { s, gate } = mac('yes');
  await gate.ask();
  const dir = tmp();
  await new DataKeyManager({ dir, keyStore: gate.keyStore() }).create();
  const mail = new MailSecrets({ dir, keyStore: gate.keyStore() });
  await mail.set(7, 'invented-password');

  // the next start: macOS asks, the user says no
  const later = macStorage('no');
  const closed = createKeychainGate({ safeStorage: later.api, platform: 'darwin' });
  const keys = new DataKeyManager({ dir, keyStore: closed.keyStore() });
  assert.equal(keys.status().hasKey, true);
  // what main.js answers instead of opening the key (unlockEngine): the reason, not "use your recovery key"
  assert.equal(closed.problem().error, 'keychain-asking');
  await closed.ask();
  assert.equal(closed.problem().error, 'keychain-refused');
  assert.ok(!/recovery/i.test(closed.problem().message));
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8'), /if \(!keys\.status\(\)\.passphrase && keychain\.problem\(\)\) return keychain\.problem\(\);[^\n]*\n(?:.*\r?\n){0,2}.*keys\.load\(passphrase\)/);
  const mailLater = new MailSecrets({ dir, keyStore: closed.keyStore() });
  assert.deepEqual(await mailLater.passwords(), {}, 'not readable now');
  assert.deepEqual(mailLater.ids(), [7], 'and not thrown away');
  assert.equal(later.hung, 0);

  later.answer = 'yes';
  await closed.need(10);
  assert.equal(closed.problem(), null);
  assert.equal((await keys.load()).length, 32);
  assert.deepEqual(await mailLater.passwords(), { 7: 'invented-password' });
  assert.equal(s.hung + later.hung, 0);
});

// The real main.js on a Mac with a fake Electron, in a process of its own: until the window is there, nothing may
// touch the plain calls of safeStorage (they would hold the app while macOS asks).
const SCRIPT = `
const Module = require('module'), path = require('path'), fs = require('fs'), os = require('os');
Object.defineProperty(process, 'platform', { value: 'darwin' });
const D = process.env.DESK, tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'main-'));
process.env.SECRET_KEY = 'invented-' + 'k'.repeat(40);
const any = () => new Proxy(function () {}, { get: (t, k) => (k === 'then' ? undefined : k === Symbol.toPrimitive ? () => '' : any()), apply: () => any(), construct: () => any() });
const H = {}; let windows = 0; const plain = [];
const touch = (name) => () => { plain.push(name + (windows ? ' (window open)' : ' (no window yet)')); return false; };
const app = { requestSingleInstanceLock: () => true, setAppUserModelId() {}, on() {}, quit() {}, whenReady: () => ({ then: (f) => { app.init = f; } }), getPath: (n) => path.join(tmp, n), getVersion: () => '0.0.0', getLocale: () => 'en', isPackaged: false, commandLine: { getSwitchValue: () => '', appendSwitch() {} }, dock: any() };
class BW { constructor() { windows += 1; return new Proxy(this, { get: (t, k) => (k === 'isDestroyed' ? () => true : k === 'then' ? undefined : any()) }); } static getAllWindows() { return []; } }
const safeStorage = { isEncryptionAvailable: touch('isEncryptionAvailable'), encryptString: touch('encryptString'), decryptString: touch('decryptString'), getSelectedStorageBackend: touch('getSelectedStorageBackend'),
  isAsyncEncryptionAvailable: () => new Promise(() => {}), encryptStringAsync: () => new Promise(() => {}), decryptStringAsync: () => new Promise(() => {}) };
const fake = { app, ipcMain: { handle: (n, f) => { H[n] = f; }, on() {} }, BrowserWindow: BW, Tray: any(), Menu: any(), nativeImage: any(), nativeTheme: any(), shell: any(), dialog: any(), net: any(), session: any(), safeStorage, Notification: any(), desktopCapturer: any(), WebContentsView: any(), clipboard: any(), systemPreferences: any(), screen: any() };
const load = Module._load;
Module._load = function (r, ...a) {
  if (r === 'electron') return fake;
  if (r === 'electron-updater') return { autoUpdater: any() };
  if (r === 'qrcode-generator') return any();
  return load.call(this, r, ...a);
};
process.chdir(D);
require(path.join(D, 'main.js'));
(async () => {
  let failed = '';
  try { await app.init(); } catch (e) { failed = e.stack; }
  const ev = { senderFrame: { url: 'http://localhost:' + (process.env.STARKLLM_UI_PORT || '8501') + '/' }, sender: any() };
  // Settings pages ask while the question of macOS is still on the screen: an answer comes, with the reason
  const status = await H['protection:status'](ev);
  const mail = await H['mail:available'](ev);
  const saved = await Promise.race([H['mail:set-password'](ev, 1, 'invented'), new Promise((r) => setTimeout(() => r('waits'), 200))]);
  console.log('RESULT' + JSON.stringify({ failed, windows, plain, status, mail, saved, files: fs.existsSync(path.join(tmp, 'userData', 'protection')) ? fs.readdirSync(path.join(tmp, 'userData', 'protection')) : [] }));
  process.exit(0);
})();
`;

test('main.js on a Mac whose Keychain question stays open: the window opens, nothing waits, Settings say why', () => {
  const r = spawnSync(process.execPath, ['-e', SCRIPT], { env: { ...process.env, DESK: path.join(__dirname, '..'), STARKLLM_UI_PORT: '18501', STARKLLM_API_PORT: '18500' }, encoding: 'utf8', timeout: 60000 });
  const line = (r.stdout || '').split('\n').find((l) => l.startsWith('RESULT'));
  assert.ok(line, `no result: ${r.stderr || r.stdout}`);
  const out = JSON.parse(line.slice(6));
  assert.equal(out.failed, '');
  assert.ok(out.windows >= 1, 'the window with the start screen was opened');
  assert.deepEqual(out.plain, [], 'no plain call of safeStorage (each would hold the app while macOS asks)');
  assert.equal(out.status.keyStoreAvailable, false);
  assert.match(out.status.keyStoreNote, /macOS is asking/);
  assert.equal(out.mail.available, false);
  assert.match(out.mail.keyStoreNote, /macOS is asking/);
  assert.equal(out.saved, 'waits', 'saving a password waits for the answer of macOS; the rest of the app goes on');
  assert.deepEqual(out.files, [], 'nothing was written');
});

// keychain-start.js: what the start of the app does with the door
const { createKeychainStart } = require('../keychain-start');

function startWith(answer, { sealed = true } = {}) {
  const { s, gate } = mac(answer);
  const dir = tmp();
  if (sealed) { fs.mkdirSync(path.join(dir, 'protection')); fs.writeFileSync(path.join(dir, 'protection', 'data-key.wrapped'), 'x'); }
  const seen = [];
  const start = createKeychainStart({ keychain: gate, dataDir: () => dir, startMs: 40, statusMs: 20,
    status: (text) => seen.push(`status: ${text}`), unlock: async () => { seen.push('unlock'); return { ok: true }; },
    deliver: async () => { seen.push('deliver'); }, reload: () => seen.push('reload') });
  return { s, gate, start, seen };
}
const tick = () => new Promise((r) => setTimeout(r, 5));

test('the start of the app does not wait for a Keychain question that stays open, and takes the key when the yes comes', async () => {
  const { s, gate, start, seen } = startWith('never');
  const began = Date.now();
  assert.equal(await start.keyAtStart(), false, 'the app opens without the key');
  assert.ok(Date.now() - began < 2000);
  assert.ok(seen.some((x) => x.startsWith('status: macOS is asking for the Keychain')), 'the start screen names the question');
  start.open(() => seen.push('started'));
  await tick();
  assert.ok(!seen.includes('unlock') && !seen.includes('started') && !seen.includes('deliver'), 'what needs the key store waits; the app is open');
  assert.deepEqual((await start.withNote(() => ({ hasKey: true }))).keyStoreNote.slice(0, 15), 'macOS is asking');
  assert.equal(s.hung, 0);
  assert.equal(gate.state(), 'asking');
});

test('the start of the app after a no: the app runs, nothing is unlocked; a later yes hands the key over and the page reads again', async () => {
  const { s, gate, start, seen } = startWith('no');
  assert.equal(await start.keyAtStart(), false);
  start.open(() => seen.push('started'));
  start.open(() => seen.push('started'));      // the app page is shown again (Try again): nothing is hooked twice
  await tick();
  assert.deepEqual(seen.filter((x) => !x.startsWith('status')), ['started', 'started']);
  s.answer = 'yes';
  await gate.need(10);
  await tick();
  assert.deepEqual(seen.filter((x) => !x.startsWith('status')), ['started', 'started', 'unlock', 'reload', 'deliver']);
  assert.equal(s.hung, 0);
});

test('the start of the app with an open key store: as before, and a Mac that keeps nothing sealed is not asked at all', async () => {
  const yes = startWith('yes');
  assert.equal(await yes.start.keyAtStart(), true);
  yes.start.open(() => yes.seen.push('started'));
  await tick();
  assert.deepEqual([...yes.seen].sort(), ['deliver', 'started']);
  assert.ok(!yes.seen.includes('reload') && !yes.seen.includes('unlock'), 'the key went to the engine in the normal way');

  const fresh = startWith('never', { sealed: false });
  fresh.start.open(() => fresh.seen.push('started'));
  await tick();
  assert.deepEqual(fresh.seen, ['started']);
  assert.deepEqual([fresh.s.asked, fresh.s.hung], [0, 0], 'no question of macOS at the start');
});

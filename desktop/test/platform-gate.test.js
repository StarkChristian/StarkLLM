// Direct calls in the main process: what is off on macOS (platform-features.js) is refused there whatever the page sends,
// and the same call on Windows goes on as before. Electron is a stand-in; the modules are the real ones.
const test = require('node:test');
const assert = require('node:assert/strict');
const Module = require('module');
const fs = require('fs');
const os = require('os');
const path = require('path');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-gate-'));
const dialogs = [];
const electron = {
  app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {}, getLocale: () => 'en' },
  BrowserWindow: Object.assign(class { constructor() { throw new Error('a window was opened'); } }, { fromWebContents: () => null, getAllWindows: () => [] }),
  WebContentsView: class {},
  ipcMain: { handle() {}, on() {} },
  session: { fromPartition: () => ({ clearStorageData: async () => {}, clearCache: async () => {} }), defaultSession: {} },
  dialog: { showOpenDialog: async () => { dialogs.push(1); return { canceled: true, filePaths: [] }; } },
  Notification: class { static isSupported() { return false; } },
  shell: {}, Menu: {}, clipboard: {}, net: {},
  safeStorage: { isEncryptionAvailable: () => true, encryptString: (s) => Buffer.from(s), decryptString: (b) => String(b) },
};
// no program is started and nothing is contacted by these tests: a stand-in records the start and fails it
const { EventEmitter } = require('events');
const { PassThrough } = require('stream');
const childProcess = require('child_process');
const started = [];
childProcess.spawn = (command) => {
  started.push(String(command));
  const child = Object.assign(new EventEmitter(), { stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(), exitCode: null, kill() {} });
  setImmediate(() => { child.emit('error', new Error('stand-in')); child.emit('close', -1); });
  return child;
};
globalThis.fetch = async () => { throw new Error('stand-in'); };
const load = Module._load;
Module._load = function (name, ...rest) { return name === 'electron' ? electron : load.call(this, name, ...rest); };

const webtask = require('../webtask');
const connections = require('../connections');
const mcp = require('../mcp');
const core = require('../connections-core');

const real = Object.getOwnPropertyDescriptor(process, 'platform');
async function on(platform, fn) {
  Object.defineProperty(process, 'platform', { ...real, value: platform });
  try { return await fn(); } finally { Object.defineProperty(process, 'platform', real); }
}

// the handlers as the main process registers them (timers of the schedulers do not run)
function handlers(t, platform, confirm = null) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval'] });
  const h = {};
  const ipc = { handle: (name, fn) => { h[name] = fn; }, on() {} };
  return on(platform, () => {
    webtask.register(ipc, { fromApp: () => true });
    mcp.register(ipc, { fromApp: () => true, offline: () => false, auditFile: path.join(userData, 'audit.jsonl') });
    connections.register(ipc, { fromApp: () => true, offline: () => false, resourcesPath: userData, confirm });
    return (name, ...args) => on(platform, () => h[name]({ sender: { isDestroyed: () => false, send() {} } }, ...args));
  });
}

const REFUSED = { error: 'not-on-mac' };

test('macOS: web tasks and the terminal are refused', { timeout: 30000 }, async (t) => {
  const call = await handlers(t, 'darwin');
  assert.deepEqual(await call('webtask:start', { task: 'look', model: 'm' }), REFUSED);
  assert.deepEqual(await call('webtask:start', { task: 'look', model: 'm', folder: os.tmpdir() }), REFUSED);
  assert.deepEqual(await call('webtask:choose-folder'), REFUSED);
  assert.equal(dialogs.length, 0, 'no folder dialog');
  assert.deepEqual(await call('webtask:schedule-add', { task: 'look', model: 'm', rule: { every: 'day', time: '08:00' } }), REFUSED);
  assert.deepEqual(await call('webtask:schedule-run', 'x'), REFUSED);
  assert.deepEqual(await call('webtask:open-browser'), REFUSED);
  const marker = path.join(userData, 'ran');
  await assert.rejects(on('darwin', () => webtask.runCommand(`echo x > "${marker}"`, { cwd: userData, timeoutMs: 2000, signal: {} })), /terminal is off/);
  assert.ok(!fs.existsSync(marker), 'the command did not run');
  // what only takes things away still works
  assert.deepEqual(await call('webtask:clear-data'), { ok: true });
});

test('Windows: the same calls go on as before', { timeout: 30000 }, async (t) => {
  const call = await handlers(t, 'win32');
  assert.deepEqual(await call('webtask:start', { task: '', model: 'm' }), { error: 'empty' });
  assert.deepEqual(await call('webtask:start', { task: 'look', model: 'm', folder: '/not/chosen' }), { error: 'folder' });
  assert.deepEqual(await call('webtask:choose-folder'), { canceled: true });
  assert.equal(dialogs.length, 1, 'the folder dialog opens');
  assert.deepEqual(await call('webtask:schedule-add', {}), { error: 'invalid' });
  assert.notDeepEqual(await call('webtask:schedule-run', 'x'), REFUSED);
});

test('macOS: connections that start a program are neither installed nor started; nothing is spawned', { timeout: 30000 }, async (t) => {
  const call = await handlers(t, 'darwin');
  const cat = core.loadCatalog();
  let refused = 0;
  for (const e of cat.entries.filter((x) => x.status === 'ready' && core.onPlatform(x, 'darwin'))) {
    const r = await call('connections:install', e.id, {}, { acknowledged: true });
    if (core.startsProgram(e)) { refused++; assert.deepEqual(r, REFUSED, e.id); } else assert.notDeepEqual(r, REFUSED, e.id);
  }
  assert.ok(refused >= 3);
  assert.deepEqual(started, [], 'no program was started');
  assert.deepEqual(await call('connections:preview-bundle', path.join(userData, 'x.mcpb')), REFUSED);
  assert.deepEqual(await call('connections:install-bundle', 'token', {}), REFUSED);
  let spawned = 0;
  await assert.rejects(on('darwin', () => connections.runStep({ command: 'uv', args: [] }, { spawnFn: () => { spawned++; } })), /not-on-mac/);
  assert.equal(spawned, 0);
  // Local Tools: a program is refused and not kept; an address on this PC is not a program
  assert.deepEqual(await call('mcp:add', { name: 'x', transport: 'stdio', command: process.execPath, args: '-v' }), REFUSED);
  assert.deepEqual(mcp.readServers(), []);
  await assert.rejects(on('darwin', () => mcp.start({ id: 's1', name: 'x', kind: 'manual', transport: 'stdio', command: process.execPath, args: [] })), /not-on-mac/);
  // one that was there before (a profile from elsewhere) does not start either, and can be removed
  mcp.writeServers([{ id: 's2', name: 'old', kind: 'manual', transport: 'stdio', command: process.execPath, args: [], enabledTools: [] }]);
  assert.equal((await call('mcp:start', 's2')).message, 'not-on-mac');
  assert.equal((await call('mcp:remove', 's2')).ok, true);
  assert.deepEqual(mcp.readServers(), []);
  // the page is told which entries are off
  const { entries } = await call('connections:catalog', 'en');
  for (const e of entries) assert.equal(e.offHere, core.startsProgram(cat.entries.find((x) => x.id === e.id)), e.id);
});

test('Windows: connections as before', { timeout: 30000 }, async (t) => {
  const asked = [];
  const yes = async (o) => { asked.push(o.name); return true; };
  const call = await handlers(t, 'win32', { installEntry: yes, installWritable: yes, installAdvanced: yes });
  const cat = core.loadCatalog();
  for (const e of cat.entries.filter((x) => x.status === 'ready')) assert.notDeepEqual(await call('connections:install', e.id, {}, {}), REFUSED, e.id);
  assert.ok(started.length >= 1, 'a connection that needs no settings is started');
  assert.ok(asked.length >= started.length, 'and each one was asked about first');
  assert.deepEqual(await call('connections:preview-bundle', path.join(userData, 'x.mcpb')), { error: 'not-a-bundle' });
  assert.deepEqual(await call('connections:install-bundle', 'token', {}), { error: 'expired' });
  const { entries } = await call('connections:catalog', 'en');
  assert.ok(entries.every((e) => e.offHere === false));
  assert.equal(entries.length, cat.entries.length);
  let spawned = 0;
  await assert.rejects(on('win32', () => connections.runStep({ command: 'uv', args: [] }, { spawnFn: () => { spawned++; throw new Error('stand-in'); } })), /stand-in/);
  assert.equal(spawned, 1, 'the step is started');
  mcp.writeServers([]);
});

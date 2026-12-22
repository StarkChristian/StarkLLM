// Excel and Word connections of a version before 2.8.3 have no folder: StarkLLM asks for it at the first use.
// node --test test/
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-conn-folder-'));
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {} }, ipcMain: { handle() {} } };
  return load.call(this, name, ...rest);
};
const mcp = require('../mcp');
Module._load = load;
const core = require('../connections-core');
const { missingFolder, withFolder, createFolderQuestion } = require('../connection-folder');

const catalog = core.loadCatalog();
const entry = (id) => catalog.entries.find((e) => e.id === id);
const NOT_ON_MAC = process.platform === 'darwin';
const FOLDER = path.join(userData, 'Meine Tabellen');
fs.mkdirSync(FOLDER);
// as 2.8.2 kept it: no roots of use, no folder in the variables
const old = (id, more = {}) => ({
  id: `c${id}`, name: id, transport: 'stdio', kind: 'catalog', catalogId: id, version: '0.7.0', args: [], roots: [], url: '', secretRefs: {}, secretEnv: {}, secretHeaders: {},
  env: { [`${id.toUpperCase()}_ENABLE_COM`]: 'true', [`${id.toUpperCase()}_ENABLE_WRITE`]: 'false' },
  rules: { tiers: { read: ['export_range_as_csv', 'add'], write: [], exec: [] }, defaultTier: 'exec', blockedTools: ['run_macro'], untrustedOutput: ['*'] },
  readOnly: true, enabledTools: ['add'], pins: null, ...more,
});

test('only a connection whose folder was never asked for misses one', () => {
  for (const id of ['excel', 'word']) {
    assert.equal(missingFolder(entry(id), old(id)).id, 'folder');
    assert.equal(missingFolder(entry(id), { ...old(id), roots: undefined }).id, 'folder');
    assert.equal(missingFolder(entry(id), { ...old(id), roots: [FOLDER] }), null);
    assert.equal(missingFolder(entry(id), { ...old(id), env: { [`${id.toUpperCase()}_ALLOWLIST_ROOTS`]: FOLDER } }), null);
    assert.equal(missingFolder(entry(id), { ...old(id), kind: 'manual' }), null);
  }
  for (const e of catalog.entries.filter((x) => !['excel', 'word'].includes(x.id))) assert.equal(missingFolder(e, { ...old(e.id), args: ['C:\\x'], env: {} }), null, e.id);
  assert.equal(missingFolder(undefined, old('excel')), null);
});

test('the folder is set as in a new installation; rights, tools and name stay', () => {
  const r = withFolder(entry('excel'), old('excel', { readOnly: false, env: { EXCEL_ENABLE_COM: 'true', EXCEL_ENABLE_WRITE: 'true', OTHER: '1' } }), FOLDER).server;
  for (const k of ['EXCEL_ALLOWLIST_ROOTS', 'EXCEL_EXPORT_ROOTS', 'EXCEL_CSV_EXPORT_ROOTS']) assert.equal(r.env[k], FOLDER, k);
  assert.equal(r.env.EXCEL_ENABLE_WRITE, 'true');
  assert.equal(r.env.EXCEL_ENABLE_MACROS, 'false');
  assert.equal(r.env.OTHER, '1');
  assert.deepEqual([r.roots, r.readOnly, r.enabledTools, r.name], [[FOLDER], false, ['add'], 'excel']);
  assert.equal(core.tierOf(r.rules, 'export_range_as_csv'), 'exec', 'the corrected list of reading tools');
  assert.equal(withFolder(entry('word'), old('word'), FOLDER).server.env.WORD_ENABLE_WRITE, 'false');
  for (const bad of ['C:\\a, b', 'C:\\a;b', '\\\\server\\share', 'relative', 'C:\\%TEMP%']) assert.ok(withFolder(entry('word'), old('word'), bad).error, bad);
});

test('the first call asks for the folder, starts the connection with it and goes on', { skip: NOT_ON_MAC }, async () => {
  const save = (s) => fs.writeFileSync(path.join(userData, 'mcp-servers.json'), JSON.stringify([s]));
  // the rules of the catalog: "add" is no tool of Excel, so here it is one that only reads
  const excel = { ...entry('excel'), tiers: { read: ['add'], write: [], exec: [] } };
  const FAKE = path.join(__dirname, '..', 'testdata', 'fake-mcp-server.js');
  const asked = [];
  let answer = { yes: false, folder: '' };
  const confirm = { chooseFolder: async (q) => { asked.push(q); return answer.yes; } };
  const question = createFolderQuestion({ findEntry: (id) => (id === 'excel' ? excel : null), mcp, confirm, pick: async () => answer.folder });
  const h = {};
  const realTimeout = global.setTimeout;
  global.setTimeout = (fn, ms, ...a) => (ms === 5000 ? 0 : realTimeout(fn, ms, ...a));
  let offline = false;
  try {
    mcp.register({ handle: (n, fn) => { h[n] = fn; } }, { fromApp: () => true, offline: () => offline, auditFile: path.join(userData, 'audit.jsonl') });
  } finally { global.setTimeout = realTimeout; }
  mcp.configure({ launch: () => ({ command: process.execPath, args: [FAKE], env: {} }), folder: question });
  const server = old('excel');
  save(server);
  const call = (approval) => h['mcp:call']({}, 'ext__cexcel__add', { a: 2, b: 3 }, { chatId: 'k', ...approval });
  try {
    await mcp.start(server);
    assert.equal(mcp.view()[0].needsFolder, true);
    assert.equal((await call({ confirmed: false })).error, 'needs-approval');
    assert.equal(asked.length, 0, 'nobody is asked before the yes in the card');

    assert.deepEqual(await call({ confirmed: true }), { error: 'cancelled' });   // the question was closed
    answer = { yes: true, folder: '' };
    assert.deepEqual(await call({ confirmed: true }), { error: 'cancelled' });   // the folder dialog was closed
    answer = { yes: true, folder: 'C:\\a, b' };
    const bad = await call({ confirmed: true });
    assert.equal(bad.error, 'folder');
    assert.match(bad.message, /comma/);
    assert.deepEqual(mcp.readServers()[0].roots, [], 'nothing was changed');

    answer = { yes: true, folder: FOLDER };
    asked.length = 0;
    const both = await Promise.all([call({ confirmed: true }), call({ confirmed: true })]);
    assert.deepEqual(both.map((r) => r.result), ['5', '5'], JSON.stringify(both));
    assert.deepEqual(asked, [{ name: 'excel', writes: false }], 'two calls at once: one question');
    const now = mcp.readServers()[0];
    assert.deepEqual([now.roots, now.env.EXCEL_ALLOWLIST_ROOTS, now.enabledTools], [[FOLDER], FOLDER, ['add']]);
    assert.equal(mcp.view()[0].needsFolder, false);

    assert.equal((await call({ confirmed: true })).result, '5');
    assert.equal(asked.length, 1, 'asked only once');

    save(server);
    offline = true;
    assert.equal((await call({ confirmed: true })).error, 'offline');
    assert.equal(asked.length, 1, 'no question while offline');
  } finally {
    mcp.stopAll();
  }
});

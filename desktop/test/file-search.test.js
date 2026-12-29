// "Which file contains the word X?" (file-search-core.js) and the result of a tool that reported an error, through the
// real handlers of mcp.js with a stand-in for Electron and a small MCP server (testdata/fake-files-server.js).
// 2.8.3 on a real PC: such questions were answered wrong in 5 of 15 cases, because the Files server finds names only.
const test = require('node:test');
const assert = require('node:assert/strict');
const Module = require('module');
const fs = require('fs');
const os = require('os');
const path = require('path');

const base = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-search-'))); // native: a short Windows name (RUNNER~1) becomes the long one, as in the search
const userData = path.join(base, 'profile');
const root = path.join(base, 'folder');
const outside = path.join(base, 'outside');
for (const d of [userData, root, outside, path.join(root, 'sub', 'deep'), path.join(root, 'node_modules')]) fs.mkdirSync(d, { recursive: true });
test.after(() => fs.rmSync(base, { recursive: true, force: true }));

const s = require('../file-search-core');
const write = (rel, data) => fs.writeFileSync(path.join(root, rel), data);
write('brief.txt', 'Dear Ms Weber,\nthe deposit is 900 EUR.\nRegards');
write('liste.txt', 'Brot\nMilch\nEier');
write(path.join('sub', 'deep', 'notes.md'), `${'x'.repeat(500)} The DEPOSIT was paid. ${'y'.repeat(500)}\ndeposit\ndeposit\ndeposit\ndeposit`);
write('ansi.txt', Buffer.from('Gr\xfc\xdfe aus K\xf6ln', 'latin1'));
write('utf16.txt', Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from('Kaution bezahlt', 'utf16le')]));
write('fa.txt', '\u06a9\u062a\u0627\u0628\u200c\u0647\u0627 \u06f1\u06f2'); // Persian: "books 12" with its own letters
write('tr.txt', 'Istanbul\'da \u0130ZM\u0130R');
write('scan.pdf', '%PDF-1.7 deposit');
write('letter.docx', Buffer.from([0x50, 0x4b, 3, 4, 0, 0, 0]));
write(path.join('node_modules', 'x.txt'), 'deposit');
fs.writeFileSync(path.join(outside, 'secret.txt'), 'deposit outside');
let linked = true;
try { fs.symlinkSync(outside, path.join(root, 'link'), 'junction'); } catch { linked = false; }
const find = async (text, more = {}, opts) => (await s.search([root], { text, ...more }, opts)).text;

test('the files with the word, their lines, and what was not searched', async () => {
  const r = await find('deposit');
  assert.match(r, /^"deposit" is in 2 files/);
  assert.ok(r.includes(path.join(root, 'brief.txt')) && r.includes('line 2: the deposit is 900 EUR.'));
  assert.ok(r.includes(path.join(root, 'sub', 'deep', 'notes.md')));
  assert.match(r, /line 1: ….*The DEPOSIT was paid\..*…/);
  assert.match(r, /\(2 more places in this file\)/);
  assert.match(r, /Not searched.*\(2\): letter\.docx, scan\.pdf/);
  assert.ok(!r.includes('node_modules') && !r.includes('secret.txt'));
});

test('letters of every language: umlauts in an old file, UTF-16, Persian and Arabic letter forms, the Turkish i', async () => {
  for (const [text, file] of [['grüße', 'ansi.txt'], ['Kaution', 'utf16.txt'], ['\u0643\u062a\u0627\u0628\u0647\u0627 12', 'fa.txt'], ['izmir', 'tr.txt'], ['MILCH', 'liste.txt'], ['weber, the deposit', 'brief.txt']]) {
    const r = await find(text);
    assert.ok(r.startsWith(`"${text}" is in 1 file `) && r.includes(file), r);
  }
});

test('nothing found: said with what was not searched, so it is no certain "no"', async () => {
  const r = await find('Zeppelin');
  assert.match(r, /^No text file contains "Zeppelin"/);
  assert.match(r, /may still be in a file that was not searched/);
  const only = await find('Zeppelin', { path: path.join(root, 'sub') });
  assert.ok(!/not searched/i.test(only), only);
});

test('only inside the chosen folders: another path, "..", a link', async () => {
  for (const p of [outside, path.join(root, '..', 'outside'), '../outside', ...(linked ? [path.join(root, 'link')] : [])]) {
    const r = await s.search([root], { text: 'deposit', path: p });
    assert.ok(r.isError && /not inside the folders/.test(r.text) && !r.text.includes('secret'), p);
  }
  assert.ok((await find('deposit', { path: 'sub' })).includes('notes.md'));
  assert.ok((await find('deposit', { path: path.join(root, 'brief.txt') })).includes('brief.txt'));
  assert.equal((await s.search([root], { text: '  ' })).isError, true);
  assert.equal((await s.search([path.join(base, 'gone')], { text: 'x' })).isError, true);
  assert.equal(s.inside(path.join(base, 'folder2', 'a.txt'), root), false); // a folder that only begins the same
  assert.equal(s.inside(path.join(root, '..notes.txt'), root), true);
});

test('limits: the number of files, the size, the time; the result says that it stopped', async () => {
  for (const opts of [{ limits: { files: 2 } }, { limits: { totalBytes: 10 } }, { limits: { depth: 0 } }, { limits: { entries: 1 } }]) {
    assert.match(await find('Zeppelin', {}, opts), /stopped early/, JSON.stringify(opts));
  }
  let clock = 0;
  assert.match(await find('Zeppelin', {}, { now: () => (clock += 15000) }), /stopped early/);
  assert.match(await find('deposit', {}, { limits: { fileBytes: 20 } }), /Not searched.*brief\.txt/);
  assert.match(await find('deposit', {}, { limits: { hits: 1 } }), /is in 2 files[\s\S]*\(1 more files are not listed\)/);
  // a file that is only online is not downloaded for a search
  assert.equal(s.onlineOnly({ blocks: 0, size: 90000 }, 'win32'), true);
  assert.equal(s.onlineOnly({ blocks: 0, size: 300 }, 'win32'), false);
  assert.equal(s.onlineOnly({ blocks: 0, size: 90000 }, 'linux'), false);
});

test('on together with the reading tools, until the user switches it; only for the Files connection', () => {
  const files = (more) => ({ kind: 'catalog', catalogId: 'files', enabledTools: [], ...more });
  const on = (srv) => s.enabledNames(srv).includes(s.NAME);
  assert.equal(on(files()), false);
  assert.equal(on(files({ enabledTools: ['list_directory', 'search_files'] })), false);
  assert.equal(on(files({ enabledTools: ['read_text_file'] })), true);
  assert.equal(on(files({ enabledTools: ['read_text_file'], searchChosen: true })), false);
  assert.equal(on(files({ enabledTools: [s.NAME], searchChosen: true })), true);
  assert.equal(on({ kind: 'manual', enabledTools: ['read_text_file'] }), false);
  assert.deepEqual(s.withSearch(files(), [{ name: 'a' }]).map((t) => t.name), ['a', s.NAME]);
  assert.deepEqual(s.withSearch(files(), [{ name: s.NAME }]), [{ name: s.NAME }]);
  assert.deepEqual(s.withSearch({ kind: 'bundle' }, [{ name: 'a' }]), [{ name: 'a' }]);
});

// ── the whole way through mcp.js ──
const electron = { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {}, getLocale: () => 'en' }, ipcMain: { handle() {}, on() {} },
  safeStorage: { isEncryptionAvailable: () => false }, dialog: {}, shell: {}, session: {}, BrowserWindow: class {}, net: {} };
const load = Module._load;
Module._load = function (name, ...rest) { return name === 'electron' ? electron : load.call(this, name, ...rest); };
const mcp = require('../mcp');
const core = require('../connections-core');

test('mcp.js: the tool is offered, asks, runs and is logged; a tool error is an error everywhere', async (t) => {
  // connections that start a program are off on a Mac (platform-features.js); the way through mcp.js is the same
  const real = Object.getOwnPropertyDescriptor(process, 'platform');
  if (process.platform === 'darwin') Object.defineProperty(process, 'platform', { ...real, value: 'linux' });
  t.after(() => Object.defineProperty(process, 'platform', real));
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const h = {};
  mcp.register({ handle: (name, fn) => { h[name] = fn; } }, { fromApp: () => true, auditFile: path.join(userData, 'audit.jsonl') });
  t.mock.timers.reset();
  const ipc = (name, ...args) => h[name]({}, ...args);
  const rules = core.loadCatalog().entries.find((e) => e.id === 'files');
  mcp.writeServers([{ id: 'c1', name: 'Files', transport: 'stdio', kind: 'catalog', catalogId: 'files', command: process.execPath, args: [path.join(__dirname, '..', 'testdata', 'fake-files-server.js')],
    env: {}, roots: [root], readOnly: false, enabledTools: ['search_files', 'read_text_file', 'edit_file'], rules: { tiers: rules.tiers, defaultTier: rules.defaultTier, blockedTools: rules.blockedTools, untrustedOutput: rules.untrustedOutput } }]);
  mcp.configure({ launch: (e) => ({ command: e.command, args: [], env: {} }) });
  try {
    await mcp.start(mcp.readServers()[0]);
    const { tools } = await ipc('mcp:enabled-tools', {});
    assert.deepEqual(tools.map((x) => [x.name, x.tier]), [['ext__c1__search_files', 'read'], ['ext__c1__read_text_file', 'read'], ['ext__c1__edit_file', 'write'], ['ext__c1__search_file_contents', 'read']]);
    assert.match(tools[0].description, /^Finds files and folders by their NAME only.*For a word inside files use ext__c1__search_file_contents\./);
    // like every reading tool it asks first
    const name = 'ext__c1__search_file_contents';
    assert.deepEqual([(await ipc('mcp:check', name, '7', { text: 'Milch' })).ask, (await ipc('mcp:call', name, { text: 'Milch' }, { chatId: '7' })).error], [true, 'needs-approval']);
    const found = await ipc('mcp:call', name, { text: 'Milch' }, { confirmed: true, chatId: '7' });
    assert.ok(found.ok && !found.toolError && found.result.includes('liste.txt') && found.result.includes('line 2: Milch'));
    const bad = await ipc('mcp:call', name, { text: 'x', path: outside }, { confirmed: true, chatId: '7' });
    assert.ok(bad.ok && bad.toolError && bad.result.startsWith('Error: the tool reported an error.'));
    // the server's own tool reports an error (result.isError)
    const edit = await ipc('mcp:call', 'ext__c1__edit_file', { path: path.join(root, 'liste.txt') }, { confirmed: true, chatId: '7' });
    assert.ok(edit.ok && edit.toolError);
    assert.match(edit.result, /^Error: the tool reported an error\.[^\n]*not done[^\n]*\nCould not find exact match$/);
    const log = (await ipc('mcp:audit', 10)).entries;
    assert.deepEqual(log.slice(0, 4).map((e) => [e.tool, e.outcome]), [['edit_file', 'error'], ['search_file_contents', 'error'], ['search_file_contents', 'ok'], ['search_file_contents', 'refused']]);
    assert.match(log[0].error, /^Could not find exact match/);
    // a path on another computer never reaches a connection: refused as text before the call (no server, no file system)
    for (const p of ['\\\\attacker.example\\s\\x.txt', 'file://attacker.example/s/x.txt', '//attacker.example/s']) {
      const unc = await ipc('mcp:call', 'ext__c1__read_text_file', { path: p }, { confirmed: true, chatId: '7' });
      assert.ok(unc.ok && unc.invalid && /another computer/.test(unc.result), p);
    }
    assert.deepEqual((await ipc('mcp:audit', 1)).entries.map((e) => [e.tool, e.outcome]), [['read_text_file', 'invalid']]);
    const local = await ipc('mcp:call', 'ext__c1__read_text_file', { path: path.join(root, 'liste.txt') }, { confirmed: true, chatId: '7' });
    assert.ok(local.ok && !local.invalid);
    // switched off by the user: off, also with the reading tools on
    await ipc('mcp:set-tool', 'c1', 'search_file_contents', false);
    const left = (await ipc('mcp:enabled-tools', {})).tools;
    assert.ok(!left.some((x) => x.name === name));
    assert.match(left[0].description, /For a word inside files read the files\./);
    assert.equal((await ipc('mcp:call', name, { text: 'Milch' }, { confirmed: true, chatId: '7' })).error, 'tool-off');
  } finally {
    mcp.stopAll();
  }
});

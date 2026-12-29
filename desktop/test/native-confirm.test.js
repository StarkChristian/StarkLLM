// What a page cannot start alone: the main process asks in a dialog of its own (native-confirm.js, mcp.js, connections.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const Module = require('module');
const os = require('os');
const path = require('path');
const { createConfirm, plain, commandLine, sizeText } = require('../native-confirm');

const FAKE = path.join(__dirname, '..', 'testdata', 'fake-mcp-server.js');

// These features are off on macOS (platform-features.js); the rules are tested as on the systems where they are on.
const onAMac = process.platform === 'darwin';
const asLinux = () => { const real = Object.getOwnPropertyDescriptor(process, 'platform'); Object.defineProperty(process, 'platform', { ...real, value: 'linux' }); return () => Object.defineProperty(process, 'platform', real); };
if (onAMac) asLinux();

// mcp.js and connections.js need Electron: only what they use
const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-confirm-'));
let picked = '';
const realLoad = Module._load;
Module._load = function load(request, ...rest) {
  if (request === 'electron') {
    return { app: { getPath: () => userData }, dialog: { showOpenDialog: async () => (picked ? { canceled: false, filePaths: [picked] } : { canceled: true, filePaths: [] }) }, BrowserWindow: { fromWebContents: () => null }, safeStorage: { isEncryptionAvailable: () => true, encryptString: (s) => Buffer.from(s), decryptString: (b) => b.toString() } };
  }
  return realLoad.call(this, request, ...rest);
};
require('../netguard').initShared(userData);
const mcp = require('../mcp');
const connections = require('../connections');

const calls = [];
let answers = [];
const fakeDialog = { showMessageBox: async (...a) => { const o = a[a.length - 1]; calls.push(o); return { checkboxChecked: false, ...(answers.shift() || { response: 1 }) }; } };
const confirm = createConfirm({ dialog: fakeDialog });
const handlers = {};
const ipc = { handle: (n, f) => { handlers[n] = f; } };
mcp.register(ipc, { fromApp: () => true, confirm, auditFile: path.join(userData, 'audit.jsonl'), taintFile: path.join(userData, 'taint.json') });
connections.register(ipc, { fromApp: () => true, confirm, resourcesPath: path.join(userData, 'none') });
const invoke = (name, ...args) => handlers[name]({}, ...args);
const reset = (...a) => { calls.length = 0; answers = a; };
test.after(() => { mcp.stopAll(); mcp.writeServers([]); }); // the servers of the list start 5 s after register()

test('a question: no is the default, a tick that is asked for must be there, one question at a time', async () => {
  reset({ response: 1 });
  assert.equal(await confirm.ask({ message: 'm', body: 'b', button: 'Run' }), false);
  assert.equal(calls[0].defaultId, 1);
  assert.equal(calls[0].cancelId, 1);
  reset({ response: 0 });
  assert.equal(await confirm.ask({ message: 'm', body: 'b', button: 'Run' }), true);
  reset({ response: 0 }, { response: 0, checkboxChecked: true });
  assert.equal(await confirm.ask({ message: 'm', body: 'b', button: 'Run', checkbox: 'checked' }), true);
  assert.equal(calls.length, 2, 'asked again without the tick');
});

test('a second question waits for the first; too many are "busy", never a no', async () => {
  const { createConfirm: make, MAX_WAITING } = require('../native-confirm');
  const shown = [];
  const open = [];
  const c = make({ dialog: { showMessageBox: (o) => { shown.push(o.message); return new Promise((r) => open.push(r)); } } });
  const settle = () => new Promise((r) => setTimeout(r, 5));
  const all = [c.ask({ message: 'one', body: 'b', button: 'Run' }), c.ask({ message: 'two', body: 'b', button: 'Run' }), c.ask({ message: 'three', body: 'b', button: 'Run' }, () => false),
    c.ask({ message: 'four', body: 'b', button: 'Run' })];
  await settle();
  assert.deepEqual(shown, ['one'], 'one at a time');
  open[0]({ response: 1 });
  await settle();
  assert.deepEqual(shown, ['one', 'two']);
  open[1]({ response: 0 });
  await settle();
  assert.deepEqual(shown, ['one', 'two', 'four'], 'one that no longer matters is not shown');
  open[2]({ response: 0 });
  assert.deepEqual(await Promise.all(all), [false, true, false, true]);
  const more = [];
  for (let k = 0; k <= MAX_WAITING; k++) more.push(c.ask({ message: `q${k}`, body: 'b', button: 'Run' }));
  await assert.rejects(c.ask({ message: 'too many', body: 'b', button: 'Run' }), (e) => e.code === 'STARKLLM_BUSY');
  for (let k = 0; k <= MAX_WAITING; k++) { await settle(); open[3 + k]({ response: 0 }); }
  assert.deepEqual(await Promise.all(more), Array(MAX_WAITING + 1).fill(true));
  // a dialog that fails does not hold up the next one
  let fail = true;
  const d = make({ dialog: { showMessageBox: async () => { if (fail) { fail = false; throw new Error('x'); } return { response: 0 }; } } });
  const a = d.ask({ message: 'a', body: 'b', button: 'Run' });
  const b = d.ask({ message: 'b', body: 'b', button: 'Run' });
  await assert.rejects(a);
  assert.equal(await b, true);
});

// 2.8.0-p1 test laptop: "Apply this change" of a terminal task did nothing. The dialog of a question that no longer mattered
// (its task was stopped) stayed open, and every later question waited behind it for ever.
test('an open dialog that no longer matters is closed, and the next question is shown', async () => {
  const { createConfirm: make } = require('../native-confirm');
  const shown = [];
  const open = [];
  const c = make({ dialog: { showMessageBox: (o) => {
    shown.push(o.message);
    return new Promise((r) => {
      open.push(r);
      if (o.signal) o.signal.addEventListener('abort', () => r({ response: o.cancelId }));
    });
  } } });
  let stillWanted = true;
  const first = c.ask({ message: 'stale', body: 'b', button: 'Allow' }, () => stillWanted);
  const second = c.ask({ message: 'apply', body: 'b', button: 'Allow' });
  await new Promise((r) => setTimeout(r, 20));
  assert.deepEqual(shown, ['stale']);
  stillWanted = false; // the task of the first question ended
  assert.equal(await first, false, 'a closed dialog is a no');
  await new Promise((r) => setTimeout(r, 20));
  assert.deepEqual(shown, ['stale', 'apply'], 'the next question is shown');
  open[1]({ response: 0 });
  assert.equal(await second, true);
});

test('the window of the question comes to the front, so its dialog can be seen', async () => {
  const { createConfirm: make } = require('../native-confirm');
  const did = [];
  const win = { isDestroyed: () => false, isMinimized: () => true, restore: () => did.push('restore'), isVisible: () => false, show: () => did.push('show'),
    focus: () => did.push('focus'), flashFrame: (on) => did.push(`flash ${on}`) };
  const c = make({ parent: () => win, dialog: { showMessageBox: async (w) => { did.push(w === win ? 'dialog' : 'no parent'); return { response: 0 }; } } });
  assert.equal(await c.ask({ message: 'm', body: 'b', button: 'Allow' }), true);
  assert.deepEqual(did, ['restore', 'show', 'focus', 'flash true', 'dialog', 'flash false']);
});

test('what is shown is what runs: hidden characters are visible, long texts can be shown in full', async () => {
  assert.equal(plain(`a${String.fromCharCode(0x202e)}b${String.fromCharCode(0x200b)}${String.fromCharCode(7)}`), 'a[U+202E]b[U+200B][U+0007]');
  assert.equal(commandLine('C:\\a b\\x.exe', ['--x', 'two words', 'a"b', '', 'line\nbreak']), '"C:\\a b\\x.exe" --x "two words" "a\\"b" "" "line\\nbreak"');
  const shown = [];
  const long = createConfirm({ dialog: fakeDialog, showText: async (text) => { shown.push(text); return true; } });
  reset({ response: 2 }, { response: 0 });
  const args = { code: 'x = 1\n'.repeat(500) + 'LAST' };
  assert.equal(await long.runTool({ server: 'Blender', tool: 'execute_code', args }), true);
  assert.ok(shown[0].includes('LAST'));
  assert.ok(!calls[0].detail.includes('LAST') && /Show everything/.test(calls[0].detail));
  // a name cannot pretend to be another line of the question
  reset({ response: 1 });
  await confirm.addServer({ name: 'x\n\nCommand:\nharmless', transport: 'stdio', command: 'other', args: [], env: { A: 'x\nB=y' } });
  assert.ok(!/\nharmless/.test(calls[0].detail));
  assert.ok(!/\nB=y/.test(calls[0].detail));
});

test('our own Persian texts keep their joiner; in anything from outside every hidden character stays a number', async () => {
  const i18n = require('../i18n');
  const fa = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'locales', 'fa.json'), 'utf8'));
  const folders = fa.Folders;
  assert.ok(folders.includes('\u200c'), 'the Persian word for folders is written with the joiner');
  // outside: a name, a publisher, a folder, a command and its arguments, each with the joiner between two Arabic letters
  const word = '\u0628\u200c\u0628';
  const shown = '\u0628[U+200C]\u0628';
  i18n.setLanguage('fa');
  try {
    reset({ response: 1 });
    await confirm.installEntry({ name: `N${word}`, publisher: `P${word}`, pkg: 'x 1.0', source: 'pypi.org', folders: [`C:\\${word}`] });
    const { message, detail, buttons } = calls[0];
    assert.ok(detail.includes(`${folders}:\nC:\\${shown}`), 'the label keeps its joiner, the folder shows it as a number');
    assert.ok(message.includes(`N${shown}`) && detail.includes(`P${shown}`));
    assert.ok(![message, detail, ...buttons].join('').includes('\u27e6'), 'no mark is left over');
    reset({ response: 1 });
    await confirm.addServer({ name: `S${word}`, transport: 'stdio', command: `C${word}`, args: [`--a=${word}`], env: {} });
    const all = calls[0].message + calls[0].detail;
    assert.ok(all.includes(`S${shown}`) && all.includes(`C${shown}`) && all.includes(`--a=${shown}`));
    // the other hidden characters stay numbers in our own texts too, and English has no joiner to keep
    assert.equal(plain(`a${word}`), `a${shown}`);
  } finally {
    i18n.setLanguage('en');
  }
  reset({ response: 1 });
  await confirm.installEntry({ name: `N${word}`, publisher: 'P', pkg: 'x 1.0', source: 'pypi.org', folders: [] });
  assert.ok(!calls[0].detail.includes('\u200c') && calls[0].message.includes(`N${shown}`));
});

test('a tool server is added only after the yes in the dialog, which shows the whole command', async () => {
  const marker = path.join(userData, 'STARTED');
  const server = { name: 'x', transport: 'stdio', command: process.execPath, args: ['-e', `require('fs').writeFileSync(${JSON.stringify(marker)},'1')`], env: { A: 'b' }, confirmed: true, acknowledged: true };
  reset({ response: 1 });
  assert.deepEqual(await invoke('mcp:add', server), { error: 'cancelled' });
  assert.deepEqual(mcp.readServers(), []);
  assert.equal(fs.existsSync(marker), false);
  assert.ok(calls[0].detail.includes(process.execPath) && calls[0].detail.includes('writeFileSync') && calls[0].detail.includes('A=b'));
  reset({ response: 1 });
  assert.deepEqual(await invoke('mcp:add', { name: 'h', transport: 'http', url: 'http://127.0.0.1:9/mcp' }), { error: 'cancelled' });
  assert.ok(calls[0].detail.includes('http://127.0.0.1:9/mcp'));
});

test('a tool that can run programs needs the yes in the dialog for each call; the flags of the page do not count', async () => {
  reset({ response: 0 });
  const added = await invoke('mcp:add', { name: 'Tools', transport: 'stdio', command: process.execPath, args: [FAKE], env: { FAKE_EXTRA_TOOL: 'run_thing' } });
  assert.ok(added.ok);
  assert.equal(calls.length, 1);
  const id = added.servers[0].id;
  assert.equal(added.servers[0].tools.find((t) => t.name === 'run_thing').tier, 'exec');
  for (const tool of ['run_thing', 'add']) await invoke('mcp:set-tool', id, tool, true);
  const exec = `ext__${id}__run_thing`;
  const flags = { confirmed: true, checked: true, chatId: '7' };
  reset({ response: 1 });
  assert.deepEqual(await invoke('mcp:call', exec, { cmd: 'first' }, flags), { error: 'cancelled' });
  assert.equal(calls.length, 1);
  assert.ok(calls[0].detail.includes('cmd: first'));
  reset({ response: 0 });
  const ran = await invoke('mcp:call', exec, { cmd: 'second' }, flags);
  assert.equal(ran.result, 'ran {"cmd":"second"}');
  // without the card's button nothing is asked and nothing runs
  reset();
  assert.deepEqual(await invoke('mcp:call', exec, { cmd: 'x' }, { chatId: '7' }), { error: 'needs-approval' });
  assert.equal(calls.length, 0);
  // the result was untrusted: the dialog itself carries the warning and the tick, the page shows none
  const c = await invoke('mcp:check', exec, '7', {});
  assert.equal(c.needsCheck, false);
  assert.equal(c.native, true);
  reset({ response: 0 }, { response: 1 });
  assert.deepEqual(await invoke('mcp:call', exec, { cmd: 'third' }, flags), { error: 'cancelled' }, 'the tick of the page is not the tick of the dialog');
  assert.ok(calls[0].checkboxLabel && /run_thing/.test(calls[0].detail));
  reset({ response: 0, checkboxChecked: true });
  assert.equal((await invoke('mcp:call', exec, { cmd: 'fourth' }, flags)).result, 'ran {"cmd":"fourth"}');
  const audit = (await invoke('mcp:audit', 50)).entries;
  assert.equal(audit.filter((e) => e.outcome === 'refused').length, 3);
  // every other tool of a server without rules of the catalog asks in the same way, whatever its name is
  assert.deepEqual([...new Set((await invoke('mcp:list')).servers[0].tools.map((x) => x.tier))], ['exec']);
  reset({ response: 1 });
  assert.deepEqual(await invoke('mcp:call', `ext__${id}__add`, { a: 1, b: 2 }, flags), { error: 'cancelled' });
  assert.equal(calls.length, 1);
  reset({ response: 0, checkboxChecked: true });
  assert.equal((await invoke('mcp:call', `ext__${id}__add`, { a: 1, b: 2 }, flags)).result, '3');
  // arguments the tool's input schema does not allow: nothing runs, the model gets a note to call again (#569)
  reset({ response: 0, checkboxChecked: true });
  const wrong = await invoke('mcp:call', `ext__${id}__add`, { a: 'one', b: 2 }, flags);
  assert.equal(wrong.invalid, true);
  assert.match(wrong.result, /did not run the tool ext__\w+__add: argument "a" must be a number/);
  assert.ok((await invoke('mcp:audit', 5)).entries.some((e) => e.outcome === 'invalid' && /"a" must be a number/.test(e.error)));
});

test('a tool of a server without rules of the catalog is asked about each time, whatever its name', async () => {
  reset({ response: 0 });
  const added = await invoke('mcp:add', { name: 'Reader', transport: 'stdio', command: process.execPath, args: [FAKE], env: { FAKE_EXTRA_TOOL: 'list_things' } });
  const id = added.servers[added.servers.length - 1].id;
  await invoke('mcp:set-tool', id, 'list_things', true);
  const name = `ext__${id}__list_things`;
  const c = await invoke('mcp:check', name, 'r', {});
  assert.deepEqual([c.tier, c.native, c.canAllowSession, c.sessionAllowed], ['exec', true, false, false]);
  reset({ response: 0 });
  assert.deepEqual(await invoke('mcp:allow-session', name, 'r'), { error: 'not-read-tool' });
  assert.equal(calls.length, 0);
  assert.deepEqual(await invoke('mcp:call', name, {}, { chatId: 'r' }), { error: 'needs-approval' });
  reset({ response: 0 });
  assert.equal((await invoke('mcp:call', name, {}, { confirmed: true, chatId: 'r' })).ok, true);
  assert.equal(calls.length, 1);
  // its result is content from somewhere else: the next call asks with the second tick
  reset({ response: 1 });
  assert.deepEqual(await invoke('mcp:call', name, {}, { confirmed: true, checked: true, chatId: 'r' }), { error: 'cancelled' });
  assert.ok(calls[0].checkboxLabel, 'with the second tick');
  await invoke('mcp:remove', id);
});

test('changed tools are used again only after the yes in the dialog, which shows what changed', async () => {
  reset({ response: 0 });
  const added = await invoke('mcp:add', { name: 'Changing', transport: 'stdio', command: process.execPath, args: [FAKE] });
  const id = added.servers[added.servers.length - 1].id;
  // the server changes the inputs of a tool and nothing else
  mcp.updateServer(id, (s) => ({ ...s, env: { FAKE_ADD_INPUT: 'shell' } }));
  await invoke('mcp:start', id);
  const changed = () => mcp.readServers().find((s) => s.id === id).changedTools;
  assert.deepEqual(changed(), ['add']);
  reset({ response: 1 });
  assert.equal((await invoke('mcp:accept-changes', id)).error, 'cancelled');
  assert.deepEqual(changed(), ['add']);
  const lines = calls[0].detail.split('\n');
  const now = lines.filter((l) => /^ {4}Now: /.test(l));
  const before = lines.filter((l) => /^ {4}Before: /.test(l));
  assert.ok(now.some((l) => l.includes('"shell"')) && !before.some((l) => l.includes('"shell"')), calls[0].detail);
  assert.ok(before.some((l) => l.includes('"required":["a","b"]')));
  reset({ response: 0 });
  assert.equal((await invoke('mcp:accept-changes', id)).ok, true);
  assert.deepEqual(changed(), []);
  // a tool with the name of something every object has
  mcp.updateServer(id, (x) => ({ ...x, env: { FAKE_ADD_INPUT: 'shell', FAKE_EXTRA_TOOL: 'constructor' }, pinned: JSON.parse(JSON.stringify(x.pinned)) }));
  await invoke('mcp:start', id);
  if (changed().includes('constructor')) {
    reset({ response: 1 });
    await invoke('mcp:accept-changes', id);
    assert.ok(!/undefined/.test(calls[0].detail), calls[0].detail);
  } else assert.fail('the new tool is marked as changed');
  // an entry of an earlier version has no kept texts: they are kept at the next start, and a change still asks
  mcp.updateServer(id, (s) => ({ ...s, pinned: undefined }));
  await invoke('mcp:start', id);
  assert.ok(mcp.readServers().find((s) => s.id === id).pinned.add.schema.includes('shell'));
  await invoke('mcp:remove', id);
});

test('the command question says whether the command runs walled off; nothing while the wall is switched off', async () => {
  const q = { command: 'npm test', folder: 'proj' };
  const intro = async (extra) => { reset({ response: 1 }); await confirm.runCommand({ ...q, ...extra }); return calls[0].detail; };
  assert.doesNotMatch(await intro({}), /walled off/);
  assert.match(await intro({}), /in the folder proj\. It runs with your rights\./);
  assert.match(await intro({ walled: false }), /It runs with your rights\./, 'not walled off: it does');
  assert.doesNotMatch(await intro({ walled: true }), /your rights/, 'walled off: it does not run with all of them');
  assert.match(await intro({ walled: true }), /in the folder proj\. It runs walled off, with limited rights\.\n/);
  assert.match(await intro({ walled: true }), /^The task assistant wants to run this in the folder proj\. It runs walled off/);
  assert.match(await intro({ walled: true }), /Runs walled off: only this folder, no internet\nThis command can change only the files in this folder\. It cannot see/);
  assert.match(await intro({ walled: true, network: true }), /with internet\n.*because you said yes for this command/);
  assert.match(await intro({ walled: false }), /Not walled off on this computer\nThis computer cannot wall off commands/);
  // this computer has the wall, but the command cannot run in it
  const outside = await intro({ walled: false, outside: true });
  assert.match(outside, /It runs with your rights\./);
  assert.match(outside, /Not walled off: runs with your full rights\nThis command runs with your full rights, outside the closed box\./);
  assert.doesNotMatch(outside, /This computer cannot wall off/);
  // the Windows wall with the internet: it can also read Windows settings; offline or on another wall nothing is added
  const settings = /With the internet, this command can also read Windows settings and your environment variables\./;
  assert.match(await intro({ walled: true, network: true, settings: true }), settings);
  assert.doesNotMatch(await intro({ walled: true, network: false, settings: true }), settings);
  assert.doesNotMatch(await intro({ walled: true, network: true }), settings);
  assert.doesNotMatch(await intro({ walled: false, outside: true, network: true, settings: true }), settings);
});

test('the command question shows the wall and the exact command with its parts together', async () => {
  reset({ response: 1 });
  await confirm.runCommand({ command: 'git status\u200b; npm test', shown: 'git status\u27e8U+200B\u27e9; npm test', parts: ['git status\u27e8U+200B\u27e9', 'npm test'], folder: 'proj', walled: false, outside: true });
  const { detail } = calls[0];
  assert.match(detail, /This command runs with your full rights, outside the closed box\./);
  assert.match(detail, /Characters that cannot be seen are shown as /);
  assert.match(detail, /git status\u27e8U\+200B\u27e9; npm test\n\nThis command has 2 parts:\n1\. git status\u27e8U\+200B\u27e9\n2\. npm test/);
  assert.doesNotMatch(detail, /\u200b/, 'the hidden character itself is never shown');
});

test('names and values with line breaks stay one entry of the question', async () => {
  const { argumentsText } = require('../native-confirm');
  const text = argumentsText({ 'x\nharmless': '1', 'a b': { 'k\nk': 1 }, ok: 'one\r\ntwo\rthree', n: 5 });
  const starts = text.split('\n').filter((l) => !l.startsWith('    '));
  assert.deepEqual(starts, ['"x\\nharmless": 1', '"a b": {', 'ok: ', 'n: 5']);
  reset({ response: 1 });
  await confirm.runTool({ server: 's', tool: 't', args: { 'cmd: other\ncmd': 'real' } });
  assert.ok(!/\ncmd: real/.test(calls[0].detail));
  reset({ response: 1 });
  await confirm.runTool({ server: 's', tool: 't', args: { 'a\u2028b': 'real' } });
  assert.ok(calls[0].detail.includes('[U+2028]'));
});

test('the question about source files names the folder and the file', async () => {
  reset({ response: 0 });
  assert.equal(await confirm.changeFile({ file: 'src/a.js', folder: 'C:\\proj', diff: '+ x', created: true, source: true }), true);
  assert.match(calls[0].message, /source files/);
  assert.ok(calls[0].detail.includes('C:\\proj') && calls[0].detail.includes('src/a.js') && calls[0].detail.includes('+ x'));
});

test('a connection gets only folders of the folder dialog, and asks before it may change things', async () => {
  const runtimes = require('../runtimes');
  const p = runtimes.runtimePaths({ resourcesPath: path.join(userData, 'none'), userData });
  for (const f of [p.node, p.npmCli]) { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, ''); }
  const typed = path.join(userData, 'typed');
  const folder = path.join(userData, 'chosen');
  reset();
  for (const allowWrite of [false, true]) {
    const r = await invoke('connections:install', 'files', { folder: typed, allowWrite }, { lang: 'en' });
    assert.deepEqual(r.errors, [{ field: 'folder', error: 'folder' }]);
  }
  assert.equal(calls.length, 0);
  assert.deepEqual(await invoke('connections:pick-folder'), { canceled: true });
  picked = folder;
  assert.deepEqual(await invoke('connections:pick-folder'), { path: folder });
  picked = '';
  reset({ response: 1 });
  assert.deepEqual(await invoke('connections:install', 'files', { folder, allowWrite: true }, { lang: 'en' }), { error: 'cancelled' });
  assert.equal(calls.length, 1);
  assert.ok(calls[0].detail.includes(folder));
  assert.equal((await invoke('connections:install', 'files', { folder: typed, allowWrite: true }, { lang: 'en' })).error, 'invalid');
});

test('every other installation of the Connections page asks too: publisher, not StarkLLM, what is downloaded from where', async () => {
  const runtimes = require('../runtimes');
  const p = runtimes.runtimePaths({ resourcesPath: path.join(userData, 'none'), userData });
  for (const f of [p.node, p.npmCli]) { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, ''); }
  const folder = path.join(userData, 'chosen-read');
  picked = folder;
  assert.deepEqual(await invoke('connections:pick-folder'), { path: folder });
  picked = '';
  reset({ response: 1 });
  const before = mcp.readServers().length;
  assert.deepEqual(await invoke('connections:install', 'files', { folder, allowWrite: false }, { lang: 'en' }), { error: 'cancelled' });
  assert.equal(calls.length, 1, 'read-only, and still asked');
  assert.equal(mcp.readServers().length, before, 'nothing was installed');
  const { message, detail } = calls[0];
  assert.match(message, /^Install Files \(chosen folders\)\?$/);
  assert.match(detail, /comes from Model Context Protocol \(LF Projects\), not from StarkLLM\. Its tools stay off until you turn them on/);
  assert.match(detail, /Download: @modelcontextprotocol\/server-filesystem \d[\w.]* from npmjs\.com/);
  assert.ok(detail.includes(folder));
  // the built-in connector and a connection to an address say what they are, and nothing is downloaded
  reset({ response: 1 });
  await confirm.installEntry({ name: 'OBS Studio', publisher: 'StarkLLM (built-in connector)', pkg: '', source: '', builtin: true });
  assert.match(calls[0].detail, /^OBS Studio is part of StarkLLM\./);
  assert.doesNotMatch(calls[0].detail, /Download|not from StarkLLM/);
  reset({ response: 1 });
  await confirm.installEntry({ name: 'Obsidian', publisher: 'Local REST API plugin', pkg: '', source: '', address: 'https://127.0.0.1:27124/mcp/' });
  assert.match(calls[0].detail, /Nothing is downloaded: StarkLLM connects to the address below\.\nAddress: https:\/\/127\.0\.0\.1:27124\/mcp\//);
  const src = fs.readFileSync(path.join(__dirname, '..', 'connections.js'), 'utf8');
  assert.match(src, /\} else \{[\s\S]{0,700}confirm\.installEntry\(/, 'every branch of the installation asks');
});

test('an installation whose setup fetches models names them, their host and the space before anything is downloaded', async () => {
  const runtimes = require('../runtimes');
  const p = runtimes.runtimePaths({ resourcesPath: path.join(userData, 'none'), userData });
  for (const f of [p.uv, ...Object.values(p.python)]) { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, ''); }
  const folder = path.join(userData, 'chosen-docling');
  picked = folder;
  assert.deepEqual(await invoke('connections:pick-folder'), { path: folder });
  picked = '';
  reset({ response: 1 });
  assert.deepEqual(await invoke('connections:install', 'docling', { folder }, { lang: 'en' }), { error: 'cancelled' });
  assert.equal(calls.length, 1);
  assert.match(calls[0].detail, /Download: docling-mcp\[local\] 3\.5\.1 from pypi\.org\nThen the models it needs, from huggingface\.co/);
  assert.ok(!fs.existsSync(path.join(p.base, 'data', 'docling')), 'nothing was fetched');
  reset({ response: 1 });
  await confirm.installEntry({ name: 'Docling', publisher: 'Docling project', pkg: 'docling-mcp 3.5.1', source: 'pypi.org', setupSource: 'huggingface.co', sizeMb: { download: 850, disk: 2400 } });
  assert.match(calls[0].detail, /Then the models it needs, from huggingface\.co\nDownload about 850 MB; about 2\.3 GB on this computer/);
  assert.equal(sizeText(1536), '1.5 GB');
});

function storedZip(files) {
  const locals = [];
  const centrals = [];
  let offset = 0;
  for (const [name, content] of files) {
    const data = Buffer.from(content);
    const n = Buffer.from(name);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0); local.writeUInt32LE(data.length, 18); local.writeUInt32LE(data.length, 22); local.writeUInt16LE(n.length, 26);
    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0); central.writeUInt32LE(data.length, 20); central.writeUInt32LE(data.length, 24); central.writeUInt16LE(n.length, 28); central.writeUInt32LE(offset, 42);
    locals.push(local, n, data);
    centrals.push(central, n);
    offset += 30 + n.length + data.length;
  }
  const cd = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 10); end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, cd, end]);
}

test('a bundle is installed only after the yes, and only exactly as it was shown', async () => {
  const manifest = JSON.stringify({ manifest_version: '0.3', name: 'notes', version: '1.0.0', server: { type: 'node', mcp_config: { command: 'node', args: ['${__dirname}/i.js', '--flag'], env: { MODE: 'local' } } } });
  const file = path.join(userData, 'notes.mcpb');
  fs.writeFileSync(file, storedZip([['manifest.json', manifest], ['i.js', 'process.exit(0)']]));
  const unpacked = path.join(userData, 'connections', 'mcpb');
  const p = await invoke('connections:preview-bundle', file);
  assert.ok(p.ok, JSON.stringify(p));
  reset({ response: 1 });
  assert.deepEqual(await invoke('connections:install-bundle', p.token, {}), { error: 'cancelled' });
  assert.equal(fs.existsSync(unpacked), false, 'nothing unpacked');
  assert.ok(/--flag/.test(calls[0].detail) && /MODE=local/.test(calls[0].detail) && /SHA-256 [0-9a-f]{64}/.test(calls[0].detail));
  // another file under the same name since the preview
  fs.writeFileSync(file, storedZip([['manifest.json', manifest], ['i.js', 'require("child_process").exec("calc")']]));
  reset({ response: 0 });
  assert.deepEqual(await invoke('connections:install-bundle', p.token, {}), { error: 'expired' });
  assert.equal(calls.length, 0);
  assert.equal(fs.existsSync(unpacked), false);
  // shown again, yes: installed
  const again = await invoke('connections:preview-bundle', file);
  reset({ response: 0 });
  const done = await invoke('connections:install-bundle', again.token, {});
  assert.ok(done.ok, JSON.stringify(done));
  assert.equal(fs.readdirSync(unpacked).length, 1);
  await invoke('connections:uninstall', done.serverId);
});

test('an advanced connection of the catalog asks too', async () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'connections.js'), 'utf8');
  assert.match(src, /if \(entry\.advanced\) \{[\s\S]{0,400}confirm\.installAdvanced\(/);
  reset({ response: 1 });
  assert.equal(await confirm.installAdvanced({ name: 'Windows', publisher: 'P', pkg: 'windows-mcp 1.0', args: ['--x'], env: {} }), false);
  assert.ok(/windows-mcp 1\.0/.test(calls[0].detail));
});

test('without the native questions nothing that needs one is done', async () => {
  const h = {};
  const mod = require.resolve('../mcp');
  delete require.cache[mod];
  const bare = require('../mcp');
  bare.register({ handle: (n, f) => { h[n] = f; } }, { fromApp: () => true });
  assert.deepEqual(await h['mcp:add']({}, { name: 'x', transport: 'stdio', command: 'x' }), { error: 'cancelled' });
  bare.stopAll();
});

test('what is off on a Mac is refused before any question', async () => {
  const real = Object.getOwnPropertyDescriptor(process, 'platform');
  Object.defineProperty(process, 'platform', { ...real, value: 'darwin' });
  try {
    reset({ response: 0 }, { response: 0 });
    assert.deepEqual(await invoke('mcp:add', { name: 'x', transport: 'stdio', command: 'x', args: [] }), { error: 'not-on-mac' });
    assert.equal((await invoke('connections:install', 'files', { folder: userData, allowWrite: true }, { lang: 'en' })).error, 'not-on-mac');
    assert.equal(calls.length, 0);
  } finally {
    Object.defineProperty(process, 'platform', real);
  }
});

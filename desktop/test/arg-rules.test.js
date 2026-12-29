// Rules for single arguments (arg-rules.js): only a file inside the chosen folders, handed over as the real path that
// was checked; web addresses, data:, other computers, links that lead out and refused file types are not given.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const url = require('url');
const Module = require('module');
const rules = require('../arg-rules');

// .native: the long name of a folder that has a short one too (C:\Users\RUNNER~1 on a CI machine), as the check sees it
const base = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-arg-rules-')));
const FOLDER = path.join(base, 'Briefe');
const OUTSIDE = path.join(base, 'Anderes');
fs.mkdirSync(FOLDER);
fs.mkdirSync(OUTSIDE);
fs.writeFileSync(path.join(FOLDER, 'Mahnung.pdf'), '%PDF');
fs.writeFileSync(path.join(FOLDER, 'Ansage.MP3'), 'ID3');
fs.writeFileSync(path.join(OUTSIDE, 'geheim.txt'), 'x');
const RULE = [{ tool: 'convert_to_markdown', arg: 'uri', allow: 'file-in-folders', as: 'file-uri', refuseTypes: ['.mp3', '.wav'] }];
const run = (uri, roots = [FOLDER], r = RULE) => rules.applyArgRules(r, 'convert_to_markdown', { uri }, roots);
const fileUri = (p) => url.pathToFileURL(p).href;

test('a file inside the folder goes through as the real path that was checked', async () => {
  const pdf = path.join(FOLDER, 'Mahnung.pdf');
  for (const asked of [pdf, fileUri(pdf), 'Mahnung.pdf', path.join(FOLDER, 'sub', '..', 'Mahnung.pdf')]) {
    const r = await run(asked);
    assert.deepEqual(r.refused, [], asked);
    assert.equal(r.args.uri, fileUri(pdf), asked);
  }
  const asPath = await rules.applyArgRules([{ ...RULE[0], as: 'path' }], 'convert_to_markdown', { uri: fileUri(pdf), other: 1 }, [FOLDER]);
  assert.deepEqual(asPath.args, { uri: pdf, other: 1 });
});

test('web addresses, data:, other computers, outside files and refused types are not given', async () => {
  const why = async (uri, roots) => (await run(uri, roots)).refused.map((x) => x.why);
  for (const u of ['https://example.com/a.pdf', 'http://127.0.0.1:8080/', 'http://192.168.1.1/admin', 'data:text/plain,hi', 'ftp://x/y', 'javascript:alert(1)']) {
    assert.deepEqual(await why(u), ['not-a-file'], u);
  }
  assert.deepEqual(await why('file://server/share/a.pdf'), ['other-place']);
  assert.deepEqual(await why('\\\\server\\share\\a.pdf'), ['other-place']);
  assert.deepEqual(await why(path.join(OUTSIDE, 'geheim.txt')), ['outside']);
  assert.deepEqual(await why(fileUri(path.join(OUTSIDE, 'geheim.txt'))), ['outside']);
  assert.deepEqual(await why(path.join(FOLDER, '..', 'Anderes', 'geheim.txt')), ['outside']);
  assert.deepEqual(await why(path.join(FOLDER, 'fehlt.pdf')), ['missing']);
  assert.deepEqual(await why(path.join(FOLDER, 'Ansage.MP3')), ['type'], 'the ending in any case');
  assert.deepEqual(await why(path.join(FOLDER, 'Mahnung.pdf'), []), ['no-folder']);
  assert.deepEqual(await why(42), ['not-a-file']);
  assert.deepEqual(await why('a\nb'), ['not-a-file']);
});

test('a link inside the folder that leads out is not followed', async (t) => {
  const link = path.join(FOLDER, 'weg');
  try { fs.symlinkSync(OUTSIDE, link, 'junction'); } catch { t.skip('links cannot be made here'); return; }
  try {
    assert.deepEqual((await run(path.join(link, 'geheim.txt'))).refused.map((x) => x.why), ['outside']);
  } finally { fs.rmSync(link, { force: true, recursive: false }); }
});

test('only the endings of the list, and no sound or video by its content', async () => {
  const rule = [{ ...RULE[0], refuseTypes: undefined, onlyTypes: ['.pdf', '.docx'], sniff: 'no-audio-video' }];
  fs.writeFileSync(path.join(FOLDER, 'Brief.docx'), 'PK\u0003\u0004word');
  fs.writeFileSync(path.join(FOLDER, 'Lied.pdf'), Buffer.from([0x49, 0x44, 0x33, 3, 0, 0, 0, 0, 0, 0]));   // an MP3 called .pdf
  fs.writeFileSync(path.join(FOLDER, 'Film.pdf'), Buffer.from('\0\0\0\x18ftypmp42'));                     // an MP4 called .pdf
  fs.writeFileSync(path.join(FOLDER, 'Paket.zip'), 'PK\u0003\u0004');
  const why = async (name) => (await rules.applyArgRules(rule, 'convert_to_markdown', { uri: path.join(FOLDER, name) }, [FOLDER])).refused.map((x) => x.why);
  assert.deepEqual(await why('Mahnung.pdf'), []);
  assert.deepEqual(await why('Brief.docx'), []);
  for (const name of ['Lied.pdf', 'Film.pdf', 'Paket.zip', 'Ansage.MP3']) assert.deepEqual(await why(name), ['type'], name);
  // the signatures
  const sv = (bytes) => rules.soundOrVideo(Buffer.from(bytes));
  for (const head of [[0x49, 0x44, 0x33], [0xff, 0xfb, 0x90], [0x66, 0x4c, 0x61, 0x43], [0x4f, 0x67, 0x67, 0x53], [0x1a, 0x45, 0xdf, 0xa3], [0x30, 0x26, 0xb2, 0x75],
    [...Buffer.from('RIFF'), 0, 0, 0, 0, ...Buffer.from('WAVE')], [...Buffer.from('FORM'), 0, 0, 0, 0, ...Buffer.from('AIFF')]]) assert.ok(sv(head), JSON.stringify(head));
  for (const head of [[...Buffer.from('%PDF-1.7')], [0x50, 0x4b, 3, 4], [...Buffer.from('<html>')], [], [0xff, 0xd8, 0xff]]) assert.ok(!sv(head), JSON.stringify(head));
  assert.deepEqual(rules.checkRules({ fields: [{ kind: 'folder' }], argRules: rule }), []);
  assert.ok(rules.checkRules({ fields: [{ kind: 'folder' }], argRules: [{ ...rule[0], sniff: 'magic' }] }).length);
  assert.ok(rules.checkRules({ fields: [{ kind: 'folder' }], argRules: [{ ...rule[0], onlyTypes: [] }] }).length);
});

test('only the tools and arguments a rule names are looked at', async () => {
  const other = await rules.applyArgRules(RULE, 'list_cached_documents', { uri: 'https://example.com' }, [FOLDER]);
  assert.deepEqual(other, { args: { uri: 'https://example.com' }, refused: [] });
  assert.deepEqual((await rules.applyArgRules(RULE, 'convert_to_markdown', {}, [FOLDER])).refused, [], 'not given: the tool says what is missing');
  const star = [{ ...RULE[0], tool: 'convert_*' }];
  assert.equal((await rules.applyArgRules(star, 'convert_directory', { uri: 'https://x' }, [FOLDER])).refused[0].why, 'not-a-file');
  assert.match(rules.refusedText('convert_to_markdown', [{ arg: 'uri', why: 'not-a-file' }], [FOLDER]), /^Error: convert_to_markdown: "uri" is not a file on this computer .* Use a file inside: .*Briefe\. Nothing was done\.$/);
});

test('the catalog check of the rules', () => {
  const folder = { fields: [{ id: 'folder', kind: 'folder', label: '@folder' }] };
  assert.deepEqual(rules.checkRules({ ...folder, argRules: RULE }), []);
  assert.deepEqual(rules.checkRules({}), []);
  assert.match(rules.checkRules({ argRules: RULE }).join(), /needs a folder field/);
  for (const bad of [{ allow: 'anything' }, { as: 'url' }, { arg: '../x' }, { refuseTypes: ['mp3'] }, { tool: 'a b' }]) {
    assert.ok(rules.checkRules({ ...folder, argRules: [{ ...RULE[0], ...bad }] }).length, JSON.stringify(bad));
  }
  assert.ok(rules.checkRules({ ...folder, argRules: [] }).length, 'an empty list says nothing');
});

test('in a call: the server gets the checked file; a web address never reaches it', { skip: process.platform === 'darwin' }, async () => {
  const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-arg-rules-mcp-'));
  const load = Module._load;
  Module._load = function (name, ...rest) {
    if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {} }, ipcMain: { handle() {} } };
    return load.call(this, name, ...rest);
  };
  const mcp = require('../mcp');
  Module._load = load;
  const FAKE = path.join(__dirname, '..', 'testdata', 'fake-mcp-server.js');
  const server = {
    id: 'cmd', name: 'MarkItDown', transport: 'stdio', kind: 'catalog', catalogId: 'markitdown', version: '1', args: [], roots: [FOLDER], url: '',
    secretRefs: {}, secretEnv: {}, secretHeaders: {}, env: {},
    rules: { tiers: { read: ['convert_to_markdown'], write: [], exec: [] }, defaultTier: 'exec', blockedTools: [], untrustedOutput: ['*'], argRules: RULE },
    readOnly: true, enabledTools: ['convert_to_markdown'], pins: null,
  };
  fs.writeFileSync(path.join(userData, 'mcp-servers.json'), JSON.stringify([server]));
  const h = {};
  const realTimeout = global.setTimeout;
  global.setTimeout = (fn, ms, ...a) => (ms === 5000 ? 0 : realTimeout(fn, ms, ...a));
  try { mcp.register({ handle: (n, fn) => { h[n] = fn; } }, { fromApp: () => true, offline: () => false, auditFile: path.join(userData, 'audit.jsonl') }); } finally { global.setTimeout = realTimeout; }
  mcp.configure({ launch: () => ({ command: process.execPath, args: [FAKE], env: { FAKE_EXTRA_TOOL: 'convert_to_markdown' } }) });
  const call = (uri) => h['mcp:call']({}, 'ext__cmd__convert_to_markdown', { uri }, { chatId: 'k', confirmed: true });
  try {
    await mcp.start(server);
    const ok = await call('Mahnung.pdf');
    assert.equal(ok.result, `ran ${JSON.stringify({ uri: fileUri(path.join(FOLDER, 'Mahnung.pdf')) })}`);
    for (const u of ['https://example.com/a.pdf', fileUri(path.join(OUTSIDE, 'geheim.txt')), path.join(FOLDER, 'Ansage.MP3')]) {
      const r = await call(u);
      assert.equal(r.invalid, true, u);
      assert.match(r.result, /^Error: convert_to_markdown: "uri" .*Nothing was done\.$/, u);
      assert.doesNotMatch(r.result, /^ran /, u);
    }
    const audit = fs.readFileSync(path.join(userData, 'audit.jsonl'), 'utf8');
    assert.match(audit, /argument rule: uri not-a-file/);
    assert.doesNotMatch(audit, /example\.com.*"outcome":"ok"/);
  } finally {
    mcp.stopAll();
  }
});

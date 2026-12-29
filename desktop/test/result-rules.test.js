// What a connection's tool answers, checked before the assistant gets it (result-rules.js): a document without text (a
// scan read by Docling) gets a note instead of an empty answer.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const rules = require('../result-rules');

const RULE = [{ tool: 'export_docling_document_to_markdown', field: 'markdown', minChars: 20 }];
const answer = (markdown) => JSON.stringify({ document_key: 'df595a32799eccb639cfe31f0b53b385', markdown });

test('the rules are checked with the catalog', () => {
  assert.deepEqual(rules.checkEmptyRules({}), []);
  assert.deepEqual(rules.checkEmptyRules({ emptyResult: RULE }), []);
  assert.deepEqual(rules.checkEmptyRules({ emptyResult: [] }), ['emptyResult must be a list of rules']);
  assert.match(rules.checkEmptyRules({ emptyResult: [{ tool: 'a b', minChars: 5 }] }).join(), /tool/);
  assert.match(rules.checkEmptyRules({ emptyResult: [{ tool: 'x', field: 'a.b', minChars: 5 }] }).join(), /field/);
  for (const n of [0, 1.5, 1001, '20', undefined]) assert.match(rules.checkEmptyRules({ emptyResult: [{ tool: 'x', minChars: n }] }).join(), /minChars/, String(n));
  const core = require('../connections-core');
  const catalog = core.loadCatalog();
  assert.deepEqual(core.validateCatalog(catalog), []);
  const bad = JSON.parse(JSON.stringify(catalog));
  bad.entries.find((e) => e.id === 'docling').emptyResult = [{ tool: 'x' }];
  assert.match(core.validateCatalog(bad).join(' '), /docling.*emptyResult\[0\]: minChars/);
});

test('an answer with no text, or only markup, is nearly empty; a page of text is not', () => {
  for (const md of ['', '   \n', '<!-- image -->', '<!-- image -->\n\n<!-- image -->', '## \n|---|---|\n| | |', 'Seite 1']) {
    assert.equal(rules.nearlyEmpty(RULE, 'export_docling_document_to_markdown', answer(md)), true, md);
  }
  assert.equal(rules.nearlyEmpty(RULE, 'export_docling_document_to_markdown', answer('## Mahnung 283 vom Finanzamt')), false);
  // letters of every script count
  assert.equal(rules.nearlyEmpty(RULE, 'export_docling_document_to_markdown', answer('\u4f60\u597d'.repeat(10))), false);
  // only the tool the rule names; a server without rules is never changed
  assert.equal(rules.nearlyEmpty(RULE, 'convert_document_into_docling_document', answer('')), false);
  assert.equal(rules.nearlyEmpty(undefined, 'export_docling_document_to_markdown', answer('')), false);
  // an answer that is not JSON is taken whole
  assert.equal(rules.textOf('plain text', 'markdown'), 'plain text');
  assert.equal(rules.nearlyEmpty(RULE, 'export_docling_document_to_markdown', ''), true);
  assert.equal(rules.wordChars('<!-- a long comment with many words -->ab'), 2);
});

test('in a call: an empty document becomes the note, a document with text is handed over unchanged', { skip: process.platform === 'darwin' }, async () => {
  const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-result-rules-'));
  const load = Module._load;
  Module._load = function (name, ...rest) {
    if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {} }, ipcMain: { handle() {} } };
    return load.call(this, name, ...rest);
  };
  const mcp = require('../mcp');
  Module._load = load;
  const FAKE = path.join(__dirname, '..', 'testdata', 'fake-mcp-server.js');
  const tool = 'export_docling_document_to_markdown';
  const server = {
    id: 'doc', name: 'Docling', transport: 'stdio', kind: 'catalog', catalogId: 'docling', version: '1', args: [], roots: [userData], url: '',
    secretRefs: {}, secretEnv: {}, secretHeaders: {}, env: {},
    rules: { tiers: { read: [tool], write: [], exec: [] }, defaultTier: 'exec', blockedTools: [], untrustedOutput: ['*'], emptyResult: RULE },
    readOnly: true, enabledTools: [tool], pins: null,
  };
  fs.writeFileSync(path.join(userData, 'mcp-servers.json'), JSON.stringify([server]));
  const h = {};
  const realTimeout = global.setTimeout;
  global.setTimeout = (fn, ms, ...a) => (ms === 5000 ? 0 : realTimeout(fn, ms, ...a));
  try { mcp.register({ handle: (n, fn) => { h[n] = fn; } }, { fromApp: () => true, offline: () => false, auditFile: path.join(userData, 'audit.jsonl') }); } finally { global.setTimeout = realTimeout; }
  const i18n = require('../i18n');
  const run = async (markdown) => {
    mcp.configure({ launch: () => ({ command: process.execPath, args: [FAKE], env: { FAKE_EXTRA_TOOL: tool, FAKE_EXTRA_RESULT: answer(markdown) } }) });
    await mcp.start(server);
    try { return await h['mcp:call']({}, `ext__doc__${tool}`, { document_key: 'k' }, { chatId: 'k', confirmed: true }); } finally { mcp.stopAll(); }
  };
  try {
    const empty = await run('<!-- image -->');
    assert.equal(empty.ok, true);
    assert.equal(empty.noText, true);
    assert.equal(empty.result, rules.emptyNote());
    assert.match(empty.result, /^No text was found in this document\. Its pages may be scans or pictures: add the file to StarkLLM directly/);
    assert.doesNotMatch(empty.result, /image|markdown/);
    const full = await run('## Mahnung 283 vom Finanzamt');
    assert.equal(full.result, answer('## Mahnung 283 vom Finanzamt'));
    assert.equal(full.noText, undefined);
    // in the language of StarkLLM
    i18n.setLanguage('de');
    const de = await run('');
    assert.match(de.result, /^In diesem Dokument wurde kein Text gefunden\./);
  } finally {
    i18n.setLanguage('en');
    mcp.stopAll();
  }
});

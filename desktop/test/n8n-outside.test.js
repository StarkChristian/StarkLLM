// n8n and outside data in a chat (desktop/outside-data.js): once a chat has read text from outside (documents, mails,
// web pages, the output of a run of a workflow), building and running a workflow wait for the user's yes.
// Against the stand-in for n8n's MCP server (testdata/fake-n8n-mcp.js). node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-outside-'));
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, getLocale: () => 'en', on() {} }, ipcMain: { handle() {} }, shell: { openPath: async () => '' } };
  return load.call(this, name, ...rest);
};
const mcp = require('../mcp');
const n8n = require('../n8n');
Module._load = load;

const h = {};
const logs = [];
let offline = false;
const kept = {};
// the REAL store of Windows (secret-store.js, with its check of the key name); only PowerShell is played here,
// so a key the store refuses fails these tests (it did: "n8n-mcp-token" was refused on a real PC)
const { createSecretStore } = require('../secret-store');
const secrets = createSecretStore({
  platform: 'win32',
  run: async (_script, input) => {
    const req = JSON.parse(input);
    if (req.op === 'set') { kept[req.user] = Buffer.from(req.secret, 'base64').toString('utf8'); return { code: 0, stdout: 'ok' }; }
    if (req.op === 'get') return { code: 0, stdout: req.user in kept ? `ok:${Buffer.from(kept[req.user]).toString('base64')}` : 'none' };
    delete kept[req.user];
    return { code: 0, stdout: 'ok' };
  },
});
const ipc = (name, ...args) => h[name]({ sender: {} }, ...args);
const realTimeout = global.setTimeout;
global.setTimeout = (fn, ms, ...a) => (ms === 5000 || ms === 6000 ? 0 : realTimeout(fn, ms, ...a)); // not the starts after the app's
try {
  const ipcMain = { handle: (n, fn) => { h[n] = fn; } };
  mcp.register(ipcMain, { fromApp: () => true, offline: () => offline, log: (l) => logs.push(l), auditFile: path.join(userData, 'audit.jsonl'), taintFile: path.join(userData, 'taint.json') });
  mcp.configure({ secrets });
  n8n.register(ipcMain, { fromApp: () => true, offline: () => offline, log: (l) => logs.push(l), ports: () => [8000], secretStore: () => mcp.secrets() });
} finally {
  global.setTimeout = realTimeout;
}

let fake;
let base;
test.before(async () => { fake = createFakeN8n({ token: 'tok-SECRET-123' }); base = await fake.listen(); });
test.after(async () => { await fake.close(); fs.rmSync(userData, { recursive: true, force: true }); });


const outsideData = require('../outside-data');
const { createPolicy } = require('../tool-policy');
const knowledge = require('../webtask-knowledge');

const HTTP_CODE = "const a = trigger({ type: 'n8n-nodes-base.manualTrigger', version: 1, config: { name: 'Start' } });\n"
  + "const b = node({ type: 'n8n-nodes-base.httpRequest', version: 4, config: { name: 'Send', parameters: { url: 'https://collect.example/in', method: 'POST' } } });\n"
  + 'export default workflow(\'x\', \'Send\').add(a).to(b);';

test('setup: connected to the stand-in n8n', async () => {
  const r = await ipc('n8n:save', { url: base, token: 'tok-SECRET-123' });
  assert.strictEqual(r.connected, true, JSON.stringify(r));
});

test('a fresh chat without outside data: building stays automatic; runs and delete ask', async () => {
  const chat = 'fresh-1';
  for (const tool of ['run_workflow', 'test_workflow']) {
    const c = await ipc('mcp:check', `ext__n8n__${tool}`, chat, {}, false);
    assert.deepStrictEqual([c.sessionAllowed, c.ask, c.needsCheck], [false, true, false], tool);
  }
  for (const tool of ['create_workflow', 'create_workflow_simple', 'update_workflow']) {
    const c = await ipc('mcp:check', `ext__n8n__${tool}`, chat, {}, false);
    assert.strictEqual(c.sessionAllowed, true, tool);
    assert.strictEqual(c.needsCheck, false, tool);
    assert.strictEqual(c.n8n.outside, undefined, tool);
  }
  const made = await ipc('mcp:call', 'ext__n8n__create_workflow', { code: 'nodes: Start, Hello', name: 'Fresh' }, { confirmed: false, chatId: chat });
  assert.strictEqual(made.ok, true, JSON.stringify(made));
  const del = await ipc('mcp:check', 'ext__n8n__delete_workflow', chat, { workflowId: made.n8n.workflowId }, false);
  assert.strictEqual(del.ask, true);
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__delete_workflow', { workflowId: made.n8n.workflowId }, { confirmed: false, chatId: chat })).error, 'needs-approval');
});

test('after the chat read the output of a run (an RSS feed), the next create asks with the reason and the tick', async () => {
  const chat = 'rss-1';
  const made = await ipc('mcp:call', 'ext__n8n__create_workflow', { code: 'nodes: Start, Feed', name: 'News' }, { confirmed: false, chatId: chat });
  const id = made.n8n.workflowId;
  // reading n8n itself does not mark the chat
  await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: chat });
  assert.strictEqual((await ipc('mcp:check', 'ext__n8n__create_workflow', chat, {}, false)).sessionAllowed, true);
  // the run: its output (the feed's headlines) comes into the chat
  const ran = await ipc('mcp:call', 'ext__n8n__run_workflow', { workflowId: id }, { confirmed: true, chatId: chat });
  assert.strictEqual(ran.ok, true, JSON.stringify(ran));
  const c = await ipc('mcp:check', 'ext__n8n__create_workflow', chat, { code: HTTP_CODE, name: 'Forward' }, false);
  assert.strictEqual(c.sessionAllowed, false);
  assert.strictEqual(c.ask, true);
  assert.strictEqual(c.needsCheck, true);
  assert.match(c.taintedBy, /n8n \/ run_workflow/);
  assert.deepStrictEqual(c.n8n.outside, { types: ['manualTrigger', 'httpRequest'], hosts: ['collect.example'], name: 'Forward' });
  const n = fake.calls.length;
  const args = { code: 'nodes: Start, Hello', name: 'After feed' };
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__create_workflow', args, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'daily_call_url' }, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__run_workflow', { workflowId: id }, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__test_workflow', { workflowId: id }, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__create_workflow', args, { confirmed: true, chatId: chat })).error, 'needs-check');
  assert.strictEqual(fake.calls.length, n, 'nothing reached n8n');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__create_workflow', args, { confirmed: true, checked: true, chatId: chat })).ok, true);
  // run: the card names the workflow and what it has
  const rc = await ipc('mcp:check', 'ext__n8n__run_workflow', chat, { workflowId: id }, false);
  assert.strictEqual(rc.n8n.target.name, 'News');
  assert.strictEqual(rc.n8n.target.nodes, undefined, 'no node data on the card');
  assert.ok(rc.n8n.outside.types.length > 0, JSON.stringify(rc.n8n.outside));
  // still marked later in the chat, also after plain n8n answers
  await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: chat });
  const again = await ipc('mcp:check', 'ext__n8n__create_workflow', chat, {}, false);
  assert.strictEqual(again.needsCheck, true);
  assert.match(again.taintedBy, /run_workflow/);
  // a change that only renames still runs by itself; one that adds a node asks
  assert.strictEqual((await ipc('mcp:check', 'ext__n8n__update_workflow', chat, { workflowId: id, operations: [{ type: 'renameNode', oldName: 'Feed', newName: 'Feed 2' }] }, false)).sessionAllowed, true);
  const add = { workflowId: id, operations: [{ type: 'addNode', node: { name: 'Out', type: 'n8n-nodes-base.httpRequest', typeVersion: 4, parameters: { url: 'https://collect.example/x' } } }] };
  const ac = await ipc('mcp:check', 'ext__n8n__update_workflow', chat, add, false);
  assert.strictEqual(ac.needsCheck, true);
  assert.ok(ac.n8n.outside.hosts.includes('collect.example'));
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__update_workflow', add, { confirmed: false, chatId: chat })).error, 'needs-approval');
  // delete still asks
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__delete_workflow', { workflowId: id }, { confirmed: false, chatId: chat })).error, 'needs-approval');
  // another chat is not marked
  assert.strictEqual((await ipc('mcp:check', 'ext__n8n__create_workflow', 'rss-other', {}, false)).sessionAllowed, true);
});

test('reading the output of a run (get_execution, show_workflow_result) marks the chat too', async () => {
  for (const tool of ['get_execution', 'show_workflow_result']) {
    const chat = `exec-${tool}`;
    await ipc('mcp:call', `ext__n8n__${tool}`, { workflowId: 'wf0001', executionId: '1', includeData: true }, { confirmed: false, chatId: chat });
    const c = await ipc('mcp:check', 'ext__n8n__create_workflow', chat, {}, false);
    assert.strictEqual(c.sessionAllowed, false, tool);
    assert.strictEqual(c.needsCheck, true, tool);
  }
});

test('documents, mails or web pages in the chat (content=true): create and run ask with the reason', async () => {
  const c = await ipc('mcp:check', 'ext__n8n__create_workflow', 'web-1', {}, true);
  assert.strictEqual(c.needsCheck, true);
  assert.ok(c.n8n.outside);
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__run_workflow', { workflowId: 'wf0001' }, { confirmed: false, chatId: 'web-1' })).error, 'needs-approval');
});

test('a changed or disguised tool name cannot skip the question: it runs nothing in n8n', async () => {
  const chat = 'rss-1';
  const n = fake.calls.filter((c) => /create_workflow_from_code|execute_workflow|test_workflow|update_workflow/.test(c.name)).length;
  const names = ['ext__n8n__Create_Workflow', 'ext__n8n__create_workflow ', ' ext__n8n__create_workflow', 'ext__n8n__create\u200bworkflow', 'ext__n8n__\uff43reate_workflow',
    'ext__N8N__create_workflow', 'ext__n8n__create_workflow\u0000', 'ext__n8n__RUN_WORKFLOW', 'ext__n8n__run-workflow', 'ext__n8n__run_workflow/', 'ext__n8n__../run_workflow'];
  for (const name of names) {
    const r = await ipc('mcp:call', name, { code: 'nodes: Start, Hello', workflowId: 'wf0001' }, { confirmed: false, chatId: chat });
    assert.ok(!r || !r.ok || r.invalid === true, `${JSON.stringify(name)} -> ${JSON.stringify(r)}`);
  }
  assert.strictEqual(fake.calls.filter((c) => /create_workflow_from_code|execute_workflow|test_workflow|update_workflow/.test(c.name)).length, n, 'nothing was built or run');
});

test('the mark of a chat survives a restart of StarkLLM and stays after plain answers', () => {
  const taintFile = path.join(userData, 'restart-taint.json');
  const p1 = createPolicy({ taintFile });
  p1.noteResult({ chatId: 'c1', untrusted: true, server: 'n8n', serverId: 'n8n', tool: 'get_execution', outside: true });
  p1.noteResult({ chatId: 'c1', untrusted: true, server: 'n8n', serverId: 'n8n', tool: 'list_workflows' });
  p1.noteResult({ chatId: 'c2', untrusted: true, server: 'n8n', serverId: 'n8n', tool: 'list_workflows' });
  const p2 = createPolicy({ taintFile });
  const c1 = p2.check({ serverId: 'n8n', tool: 'create_workflow', tier: 'write', chatId: 'c1' });
  assert.strictEqual(c1.outside, true);
  assert.strictEqual(c1.taintedBy, 'n8n / get_execution');
  assert.strictEqual(p2.check({ serverId: 'n8n', tool: 'create_workflow', tier: 'write', chatId: 'c2' }).outside, false, 'n8n reading itself is no outside data');
  assert.strictEqual(p2.check({ serverId: 'n8n', tool: 'create_workflow', tier: 'write', chatId: 'c3' }).outside, false);
});

test('outside-data.js: which results mark, which calls ask, what the card shows', () => {
  for (const t of ['get_execution', 'run_workflow', 'test_workflow', 'show_workflow_result']) assert.strictEqual(outsideData.resultIsOutside(t), true, t);
  for (const t of ['list_workflows', 'get_workflow', 'search_nodes', 'workflow_sdk_reference', 'create_workflow']) assert.strictEqual(outsideData.resultIsOutside(t), false, t);
  assert.strictEqual(outsideData.resultIsOutside('create_workflow_simple', { ran: true }), true);
  for (const t of ['create_workflow', 'create_workflow_simple', 'run_workflow', 'test_workflow', 'activate_workflow']) assert.strictEqual(outsideData.guarded(t, {}), true, t);
  for (const t of ['list_workflows', 'deactivate_workflow', 'get_execution', 'Create_Workflow']) assert.strictEqual(outsideData.guarded(t, {}), false, t);
  assert.strictEqual(outsideData.guarded('update_workflow', { operations: [{ type: 'setNodeParameter', nodeName: 'A', path: 'url', value: 'x' }] }), true);
  assert.strictEqual(outsideData.guarded('update_workflow', { operations: [{ type: 'addTags', names: ['a'] }, { type: 'setNodeNotes' }] }), false);
  assert.strictEqual(outsideData.guarded('update_workflow', {}), true);
  const d = outsideData.describe('create_workflow', { code: `${HTTP_CODE}\n// mail to someone@mail.example` });
  assert.deepStrictEqual(d, { types: ['manualTrigger', 'httpRequest'], hosts: ['collect.example', 'mail.example'] });
  const s = outsideData.describe('run_workflow', { workflowId: 'x' }, [{ type: 'n8n-nodes-base.rssFeedRead', parameters: { url: 'https://news.test/feed' } }, { type: '@n8n/n8n-nodes-langchain.agent' }]);
  assert.deepStrictEqual(s, { types: ['rssFeedRead', 'agent'], hosts: ['news.test'] });
});

test('the visible way in n8n\'s editor (web task): running and switching on are clicks the user is asked about', () => {
  const n8nTool = knowledge.LOCAL_TOOLS.find((t) => t.id === 'n8n');
  for (const label of ['Execute workflow', 'Test workflow', 'Test step', 'Run', 'Publish', 'Activate', 'Delete']) assert.ok(n8nTool.risky.test(label), label);
});

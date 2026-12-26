// The n8n connection in the chat (n8n.js through mcp.js): what runs without a question, what waits for the yes in the
// chat, the second tick after content of other sources, the privacy switch, and the token kept out of files and logs.
// Against the stand-in for n8n's MCP server (testdata/fake-n8n-mcp.js). node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-chat-'));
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

test('setup: a wrong address or token is refused; the right one connects; the token stays out of files and logs', async () => {
  assert.strictEqual((await ipc('n8n:save', { url: 'https://n8n.starkllm.test', token: 'x' })).error, 'not-local');
  assert.strictEqual((await ipc('n8n:save', { url: 'http://127.0.0.1:8000', token: 'x' })).error, 'own', 'StarkLLM\'s own engine is no n8n');
  assert.strictEqual((await ipc('n8n:save', { url: base, token: 'has space' })).error, 'bad-token');
  const wrong = await ipc('n8n:save', { url: base, token: 'wrong' });
  assert.strictEqual(wrong.error, 'unauthorized');
  assert.strictEqual(wrong.connected, false);
  const r = await ipc('n8n:save', { url: `${base}/`, token: 'tok-SECRET-123' });
  assert.strictEqual(r.ok, true, JSON.stringify(r));
  assert.strictEqual(r.connected, true);
  assert.strictEqual(r.url, base);
  assert.strictEqual(r.server.name, 'n8n MCP Server');
  assert.strictEqual(kept[n8n.SECRET_KEY], 'tok-SECRET-123', 'in the secret store');
  assert.doesNotMatch(fs.readFileSync(path.join(userData, 'n8n.json'), 'utf8'), /tok-|wrong/);
  // the JSON of n8n's "Connect a client", pasted into the address field
  const json = JSON.stringify({ mcpServers: { 'n8n-mcp': { type: 'http', url: `${base}/mcp-server/http`, headers: { Authorization: 'Bearer tok-SECRET-123' } } } });
  const p = await ipc('n8n:save', { url: json, token: '' });
  assert.strictEqual(p.connected, true, JSON.stringify(p));
  assert.strictEqual(p.url, base);
  assert.strictEqual((await ipc('n8n:save', { url: '{"mcpServers":{}}', token: '' })).error, 'bad-json');
  assert.doesNotMatch(fs.readFileSync(path.join(userData, 'n8n.json'), 'utf8'), /tok-|Bearer/);
  // saving again without a token keeps the saved one
  assert.strictEqual((await ipc('n8n:save', { url: base, token: '' })).connected, true);
});

test('the tools are offered first, as ext__n8n__*', async () => {
  const { tools } = await ipc('mcp:enabled-tools');
  assert.ok(tools.length >= 15);
  assert.strictEqual(tools[0].name, 'ext__n8n__list_workflows');
  assert.ok(tools.every((t) => t.name.startsWith('ext__n8n__') && t.description.length < 600));
});

test('list, create and edit run without a question; runs, test runs, activate and delete wait for the yes', async () => {
  const chat = 'chat-1';
  for (const tool of ['list_workflows', 'create_workflow', 'update_workflow', 'deactivate_workflow', 'restore_backup']) {
    const c = await ipc('mcp:check', `ext__n8n__${tool}`, chat, {}, false);
    assert.strictEqual(c.sessionAllowed, true, tool);
    assert.strictEqual(c.ask, false, tool);
    assert.strictEqual(c.canAllowSession, false, tool);
  }
  // every run and test run waits for the yes, each time (owner, 26 Dec 2026, for 2.9.2)
  for (const tool of ['run_workflow', 'test_workflow']) {
    const c = await ipc('mcp:check', `ext__n8n__${tool}`, chat, {}, false);
    assert.deepStrictEqual([c.sessionAllowed, c.ask, c.canAllowSession, c.n8n.mode], [false, true, false, 'confirm'], tool);
  }
  for (const tool of ['activate_workflow', 'delete_workflow']) {
    const c = await ipc('mcp:check', `ext__n8n__${tool}`, chat, {}, false);
    assert.strictEqual(c.sessionAllowed, false, tool);
    assert.strictEqual(c.ask, true, tool);
    assert.strictEqual(c.tier, 'exec');
    assert.strictEqual(c.n8n.mode, 'confirm');
  }
  // the card runs an auto tool without "confirmed"
  const made = await ipc('mcp:call', 'ext__n8n__create_workflow', { code: 'nodes: Start, Hello', name: 'Flow' }, { confirmed: false, chatId: chat });
  assert.strictEqual(made.ok, true);
  assert.strictEqual(made.n8n.verified, true);
  assert.match(made.result, /^Created and read back from n8n/);
  const ed = await ipc('mcp:call', 'ext__n8n__update_workflow', { workflowId: 'wf0001', operations: [{ type: 'renameNode', oldName: 'Hello', newName: 'Hi' }] }, { confirmed: false, chatId: chat });
  assert.strictEqual(ed.n8n.verified, true);
  assert.match(ed.n8n.backupId, /^wf0001\//, 'the card can offer the restore');

  // activate: not without the yes, and nothing reached n8n
  const n = fake.calls.length;
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__activate_workflow', { workflowId: 'wf0001' }, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__delete_workflow', { workflowId: 'wf0001' }, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual(fake.calls.length, n);
  const on = await ipc('mcp:call', 'ext__n8n__activate_workflow', { workflowId: 'wf0001' }, { confirmed: true, chatId: chat });
  assert.strictEqual(on.n8n.verified, true);
  assert.match(on.result, /^Switched on and read back/);

  // every call is in the call log, with "auto" for those without a question
  const audit = (await ipc('mcp:audit', 50)).entries;
  assert.ok(audit.some((e) => e.server === 'n8n' && e.tool === 'create_workflow' && e.auto === true));
  assert.ok(audit.some((e) => e.tool === 'activate_workflow' && e.outcome === 'refused'));
  assert.ok(audit.some((e) => e.tool === 'activate_workflow' && e.outcome === 'ok' && e.auto === false));
});

test('arguments that do not fit the schema of an n8n tool never reach n8n; the model is told what is wrong (#569)', async () => {
  const n = fake.calls.length;
  const chat = 'chat-569';
  const op = await ipc('mcp:call', 'ext__n8n__update_workflow', { workflowId: 'wf0001', operations: [{ type: 'paintNode' }] }, { confirmed: false, chatId: chat });
  assert.strictEqual(op.invalid, true, JSON.stringify(op));
  assert.match(op.result, /argument "operations\[0\]\.type" must be one of: /);
  const made = await ipc('mcp:call', 'ext__n8n__create_workflow', { name: 'No code' }, { confirmed: false, chatId: chat });
  assert.match(made.result, /did not run the tool ext__n8n__create_workflow: argument "code" is missing/);
  const id = await ipc('mcp:call', 'ext__n8n__test_workflow', { workflowId: 7 }, { confirmed: true, chatId: chat });
  assert.match(id.result, /argument "workflowId" must be a string/);
  assert.strictEqual(fake.calls.length, n, 'nothing reached n8n');
});

test('after documents, mails or web pages came into a chat, changes in n8n ask with the second tick', async () => {
  const chat = 'chat-2';
  const c = await ipc('mcp:check', 'ext__n8n__update_workflow', chat, {}, true);
  assert.strictEqual(c.sessionAllowed, false);
  assert.strictEqual(c.needsCheck, true);
  const read = await ipc('mcp:check', 'ext__n8n__list_workflows', chat, {}, true);
  assert.strictEqual(read.sessionAllowed, true, 'reading still runs by itself');
  const args = { workflowId: 'wf0001', operations: [{ type: 'renameNode', oldName: 'Hi', newName: 'Hey' }] };
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__update_workflow', args, { confirmed: false, chatId: chat })).error, 'needs-approval');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__update_workflow', args, { confirmed: true, chatId: chat })).error, 'needs-check');
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__update_workflow', args, { confirmed: true, checked: true, chatId: chat })).ok, true);
  // n8n's own answers do not make the next n8n step ask (chat-1 read n8n many times above)
  assert.strictEqual((await ipc('mcp:check', 'ext__n8n__update_workflow', 'chat-1', {}, false)).sessionAllowed, true);
});

test('the privacy switch: off while closed, back after', async () => {
  offline = true;
  mcp.stopEverything();
  assert.deepStrictEqual((await ipc('mcp:enabled-tools')).tools.filter((t) => t.name.startsWith('ext__n8n__')), []);
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { chatId: 'c' })).error, 'not-running');
  offline = false;
  mcp.startAgain();
  for (let k = 0; k < 100 && !(await ipc('n8n:get')).connected; k++) await new Promise((r) => realTimeout(r, 20));
  assert.strictEqual((await ipc('n8n:get')).connected, true);
});

test('a failed n8n call says why with a code the chat card translates', () => {
  assert.strictEqual(n8n.errorCode(new Error('connect ECONNREFUSED 127.0.0.1:5678')), 'unreachable');
  assert.strictEqual(n8n.errorCode(new Error('HTTP 401 Unauthorized')), 'unauthorized');
  const card = fs.readFileSync(path.join(__dirname, '../../frontend/src/components/ToolCallCard.jsx'), 'utf8');
  assert.match(card, /r\.code === 'unreachable'/);
  assert.match(card, /r\.code === 'unauthorized'/);
});

test('the simple create tool: first of the create tools, the model size steers, it runs without a question and stays off', async () => {
  const desc = (tools, name) => tools.find((t) => t.name === `ext__n8n__${name}`).description;
  const names = (await ipc('mcp:enabled-tools')).tools.map((t) => t.name);
  assert.ok(names.indexOf('ext__n8n__create_workflow_simple') < names.indexOf('ext__n8n__create_workflow'));
  const small = (await ipc('mcp:enabled-tools', { model: 'qwen3:14b' })).tools;
  assert.match(desc(small, 'create_workflow'), /^NOT for your model: use create_workflow_simple/);
  const big = (await ipc('mcp:enabled-tools', { model: 'llama3.3:70b' })).tools;
  assert.match(desc(big, 'create_workflow'), /^Advanced, for large models/);
  const unknown = (await ipc('mcp:enabled-tools', { model: 'my-model' })).tools;
  assert.match(desc(unknown, 'create_workflow'), /^Advanced/);
  assert.ok(small.every((t) => t.description.length < 600));

  const c = await ipc('mcp:check', 'ext__n8n__create_workflow_simple', 'chat-s', {}, false);
  assert.strictEqual(c.ask, false);
  const made = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'manual_set', fields: { fields: { hello: 'world' } } }, { confirmed: false, chatId: 'chat-s' });
  assert.strictEqual(made.ok, true, JSON.stringify(made));
  assert.strictEqual(made.n8n.verified, true);
  assert.strictEqual(made.n8n.backupId, '', 'a new workflow has no version before to restore');
  assert.match(made.result, /^Created and read back from n8n: workflow "Set fields" .*switched off/);
  assert.strictEqual(fake.workflows.get(made.n8n.workflowId).wf.active, false);
  assert.ok((await ipc('mcp:audit', 50)).entries.some((e) => e.tool === 'create_workflow_simple' && e.outcome === 'ok' && e.auto === true), 'in the call log');
});

test('the simple create tool in the chat: a messy call is normalized before the check, a bad one says NOT CREATED, an unknown n8n tool steers', async () => {
  // shapes the schema alone would refuse (one step instead of a list, a written-out type, numbers as text)
  const messy = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { name: 'Messy', steps: [{ type: 'Schedule Trigger', parameters: { every: 'minutes', minutes: '10' } }, { type: 'http', url: 'https://starkllm.test/x' }] }, { confirmed: false, chatId: 'chat-s' });
  assert.strictEqual(messy.ok, true, JSON.stringify(messy));
  assert.ok(!messy.invalid, messy.result);
  assert.strictEqual(messy.n8n.verified, true, messy.result);
  assert.match(messy.result, /^Created and read back from n8n: workflow "Messy"/);
  assert.match(messy.result, /\nSteps in n8n \(read back\): Schedule \[scheduleTrigger\]; HTTP Request \[httpRequest\]\./, 'the built steps, read back');
  const bad = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { steps: [{ type: 'gmail' }] }, { confirmed: false, chatId: 'chat-s' });
  assert.strictEqual(bad.n8n.verified, false);
  assert.match(bad.result, /^NOT CREATED: step 1: Gmail needs the user's own Gmail account.*Do NOT replace it with another service/);
  assert.match(bad.result, /\nverified: false\. Nothing was created in n8n\./);
  // a tool name this n8n does not serve: no bare "tool-off", the model is told what to call
  const c = await ipc('mcp:check', 'ext__n8n__create_new_workflow', 'chat-s', {}, false);
  assert.strictEqual(c.ok, true, JSON.stringify(c));
  assert.strictEqual(c.ask, false);
  const steer = await ipc('mcp:call', 'ext__n8n__create_new_workflow', { template: 'x' }, { confirmed: false, chatId: 'chat-s' });
  assert.strictEqual(steer.ok, true, JSON.stringify(steer));
  assert.strictEqual(steer.invalid, true);
  assert.strictEqual(steer.n8n.verified, false);
  assert.match(steer.result, /^Error: there is no n8n tool "create_new_workflow"\. To create a workflow call create_workflow_simple/);
});

test('the confirm card shows the workflow\'s name; restoring a backup in the chat is the undo and runs without a question', async () => {
  const made = await ipc('mcp:call', 'ext__n8n__create_workflow', { code: 'nodes: Start, Hello', name: 'Card flow' }, { confirmed: false, chatId: 'chat-c' });
  const id = made.n8n.workflowId;
  const c = await ipc('mcp:check', 'ext__n8n__delete_workflow', 'chat-c', { workflowId: id }, false);
  assert.deepStrictEqual(c.n8n.target, { workflowId: id, name: 'Card flow', active: false });
  const del = await ipc('mcp:call', 'ext__n8n__delete_workflow', { workflowId: id }, { confirmed: true, chatId: 'chat-c' });
  assert.strictEqual(del.n8n.verified, true);
  const rc = await ipc('mcp:check', 'ext__n8n__restore_backup', 'chat-c', { backupId: del.n8n.backupId }, false);
  assert.strictEqual(rc.ask, false, 'the undo runs by itself');
  // the deleted workflow stays deleted here: the Settings test below restores it after the yes in the panel
  // read-only tools get no lookup (nothing more is asked of n8n for them)
  const m = fake.calls.length;
  assert.strictEqual((await ipc('mcp:check', 'ext__n8n__get_workflow', 'chat-c', { workflowId: id }, false)).n8n.target, undefined);
  assert.strictEqual(fake.calls.length, m);
});

test('Settings: the backups per workflow, and a restore after the yes there, in the call log', async () => {
  const list = await ipc('n8n:backups');
  assert.strictEqual(list.connected, true);
  const card = list.workflows.find((w) => w.name === 'Card flow');
  assert.ok(card, JSON.stringify(list.workflows.map((w) => w.name)));
  assert.strictEqual(card.inN8n, false, 'deleted in n8n');
  assert.strictEqual(card.backups[0].action, 'delete');
  assert.match(card.backups[0].time, /Z$/);
  const r = await ipc('n8n:restore', card.backups[0].id);
  assert.strictEqual(r.ok, true, JSON.stringify(r));
  assert.strictEqual(r.verified, true);
  assert.match(r.text, /^Restored as a new workflow and read back from n8n: "Card flow"/);
  assert.strictEqual(fake.workflows.get(r.workflowId).wf.active, false);
  assert.ok((await ipc('mcp:audit', 50)).entries.some((e) => e.tool === 'restore_backup' && e.outcome === 'ok' && e.auto === false));
  assert.strictEqual((await ipc('n8n:restore', '../../x')).error, 'no-backup');
  assert.ok((await ipc('n8n:backups')).workflows.some((w) => w.workflowId === r.workflowId && w.inN8n === true));
});

test('health check: n8n answers; after n8n restarts the refused token is removed and the panel asks for a new one; Reconnect works', async () => {
  const ok = await ipc('n8n:health');
  assert.strictEqual(ok.connected, true);
  assert.match(ok.checkedAt, /^\d{4}-.*Z$/);
  fake.restart(); // n8n's static token is now invalid
  const bad = await ipc('n8n:health');
  assert.strictEqual(bad.connected, false);
  assert.strictEqual(bad.error, 'token-cleared');
  assert.strictEqual(kept[n8n.SECRET_KEY], undefined, 'the dead token is gone from the secret store');
  assert.strictEqual((await ipc('n8n:health')).error, 'no-token', 'nothing is tried with a token that is not there');
  // the user pastes the new one
  const again = await ipc('n8n:save', { url: base, token: fake.oauth.staticToken });
  assert.strictEqual(again.connected, true, JSON.stringify(again));
  // a chat call refused by n8n: the token is removed too, and the tools leave the chat
  fake.oauth.staticToken = 'tok-SECRET-123-second'; // n8n restarted once more: new keys
  const r = await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: 'chat-h' });
  assert.strictEqual(r.code, "unauthorized", JSON.stringify(r));
  assert.strictEqual((await ipc('n8n:get')).error, 'token-cleared');
  assert.deepStrictEqual((await ipc('mcp:enabled-tools')).tools.filter((t) => t.name.startsWith('ext__n8n__')), []);
  assert.strictEqual(kept[n8n.SECRET_KEY], undefined);
  // the timer does not retry what needs the user; n8n not running is retried and comes back by itself
  await n8n.autoCheck();
  assert.strictEqual((await ipc('n8n:get')).error, 'token-cleared');
  assert.strictEqual((await ipc('n8n:save', { url: base, token: fake.oauth.staticToken })).connected, true);
  await fake.close();
  assert.strictEqual((await ipc('n8n:health')).error, 'unreachable');
  base = await fake.listen(); // the same address is not guaranteed: save it again, like a user would after moving n8n
  assert.strictEqual((await ipc('n8n:save', { url: base, token: '' })).connected, true);
  assert.doesNotMatch(logs.join('\n'), /tok-SECRET/);
});

test('disconnect forgets the address and the token; the token never reached a log or the call log', async () => {
  const r = await ipc('n8n:disconnect');
  assert.strictEqual(r.connected, false);
  assert.strictEqual(kept[n8n.SECRET_KEY], undefined);
  assert.ok(!fs.existsSync(path.join(userData, 'n8n.json')));
  assert.ok(logs.length > 0);
  assert.doesNotMatch(logs.join('\n'), /tok-SECRET|wrong/);
  assert.doesNotMatch(fs.readFileSync(path.join(userData, 'audit.jsonl'), 'utf8'), /tok-SECRET/);
});

// The n8n connection (n8n-core.js; docs/connections.md, "n8n") against a stand-in for n8n's MCP server
// (testdata/fake-n8n-mcp.js): the address rules, the tools, the backups, and that nothing is reported as saved
// without the read-back. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const core = require('../n8n-core');
const client = require('../mcp-client');
const { createFakeN8n, TOOL_NAMES } = require('../testdata/fake-n8n-mcp');

// ── the address ──
test('the address: this PC and the home network, a host the user added only with https, never StarkLLM itself', () => {
  const ok = (text, opts) => core.checkAddress(text, opts);
  assert.deepStrictEqual(ok(''), { base: 'http://127.0.0.1:5678', endpoint: 'http://127.0.0.1:5678/mcp-server/http', zone: 'this_pc' });
  assert.strictEqual(ok('http://localhost:5678/').endpoint, 'http://localhost:5678/mcp-server/http');
  assert.strictEqual(ok('http://127.0.0.1:5678/mcp-server/http').base, 'http://127.0.0.1:5678', 'the MCP address pasted from n8n works too');
  assert.strictEqual(ok('http://[::1]:5678').zone, 'this_pc');
  assert.strictEqual(ok('http://192.168.1.20:5678').zone, 'lan');
  assert.strictEqual(ok('http://10.0.0.5:5678').zone, 'lan');
  assert.strictEqual(ok('http://n8n.local:5678').zone, 'lan');
  assert.strictEqual(ok('https://192.168.1.20/n8n').endpoint, 'https://192.168.1.20/n8n/mcp-server/http', 'n8n under a path');

  assert.deepStrictEqual(ok('https://n8n.example.org'), { error: 'not-local' });
  assert.deepStrictEqual(ok('http://8.8.8.8:5678'), { error: 'not-local' });
  assert.deepStrictEqual(ok('http://n8n.example.org', { hosts: ['n8n.example.org'] }), { error: 'needs-https' });
  assert.strictEqual(ok('https://N8N.example.org/', { hosts: ['n8n.example.org'] }).zone, 'added');
  assert.deepStrictEqual(ok('https://other.example.org', { hosts: ['n8n.example.org'] }), { error: 'not-local' });
  assert.deepStrictEqual(ok('https://n8n.example.org.evil.com', { hosts: ['n8n.example.org'] }), { error: 'not-local' });

  assert.deepStrictEqual(ok('http://0.0.0.0:5678'), { error: 'binds-all' });
  assert.deepStrictEqual(ok('http://user:pw@127.0.0.1:5678'), { error: 'invalid' });
  assert.deepStrictEqual(ok('http://127.0.0.1:5678/?x=1'), { error: 'invalid' });
  assert.deepStrictEqual(ok('file:///C:/n8n'), { error: 'invalid' });
  assert.deepStrictEqual(ok('javascript:alert(1)'), { error: 'invalid' });
  assert.deepStrictEqual(ok('http://127.0.0.1:8000', { ownPorts: [8000, 3000] }), { error: 'own' });
  assert.deepStrictEqual(ok('http://localhost:3000', { ownPorts: [8000, 3000] }), { error: 'own' });
  assert.strictEqual(ok('http://127.0.0.1:5678', { ownPorts: [8000] }).zone, 'this_pc');
});

test('hosts the user adds: names and addresses only, at most ten', () => {
  assert.deepStrictEqual(core.cleanHosts('N8N.example.org, bad/host  x..y  ok.test.'), ['n8n.example.org', 'ok.test']);
  assert.deepStrictEqual(core.cleanHosts(['a.org', 'a.org', 'http://b.org', '']), ['a.org']);
  assert.strictEqual(core.cleanHosts(Array.from({ length: 20 }, (_, k) => `h${k}.org`)).length, 10);
});

// ── the tools ──
test('the tools the assistant gets fit the engine (description < 600, schema < 3000) and only what this n8n has', () => {
  const all = core.toolsFor(TOOL_NAMES.map((name) => ({ name, inputSchema: { type: 'object', $schema: 'x', properties: { a: { type: 'string' } } } })));
  assert.strictEqual(all.length, core.TOOLS.length);
  for (const t of all) {
    assert.ok(t.description.length < 560, `${t.name} description`);
    assert.ok(JSON.stringify(t.parameters).length < 3000, `${t.name} schema`);
    assert.ok(!('$schema' in t.parameters), `${t.name}: no $schema`);
    assert.match(`ext__n8n__${t.name}`, /^ext__[a-z0-9-]{1,40}__[A-Za-z0-9_.-]{1,64}$/);
  }
  const confirm = all.filter((t) => t.mode === 'confirm').map((t) => t.name).sort();
  // restore is the undo (owner, 12 Dec 2026); runs and test runs ask every time (owner, 26 Dec 2026, for 2.9.2)
  assert.deepStrictEqual(confirm, ['activate_workflow', 'delete_workflow', 'run_workflow', 'test_workflow']);
  // an older n8n with the first MCP tools only
  const old = core.toolsFor(['search_workflows', 'get_workflow_details', 'execute_workflow'].map((name) => ({ name }))).map((t) => t.name);
  assert.deepStrictEqual(old, ['list_workflows', 'get_workflow', 'list_backups']);
});

test('n8n\'s answers: errors in every shape are errors', () => {
  assert.deepStrictEqual(core.parseResult({ content: [{ type: 'text', text: 'x is archived' }], isError: true }), { error: 'x is archived' });
  assert.match(core.parseResult({ structuredContent: { error: 'Failed to parse', hint: 'read' } }).error, /Failed to parse read/);
  assert.match(core.parseResult({ structuredContent: { success: false, error: 'no trigger' } }).error, /no trigger/);
  assert.deepStrictEqual(core.parseResult({ content: [{ type: 'text', text: '{"a":1}' }] }), { data: { a: 1 } });
  assert.deepStrictEqual(core.parseResult({ structuredContent: { workflowId: 'w1', error: '' } }), { data: { workflowId: 'w1', error: '' } });
});

// ── with the stand-in server ──
async function setup(t, opts = {}) {
  const fake = createFakeN8n(opts);
  const base = await fake.listen();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-'));
  const conn = new client.HttpConnection({ url: `${base}/mcp-server/http`, headers: { Authorization: `Bearer ${opts.useToken || fake.token}` } });
  t.after(async () => { await fake.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const backups = core.createBackups({ dir, keep: opts.keep || core.KEEP });
  return { fake, base, dir, conn, backups };
}
const connector = (s) => core.createConnector({ conn: s.conn, backups: s.backups, base: s.base, sleep: async () => {}, pollTries: 5 });
const lastCall = (fake, name) => [...fake.calls].reverse().find((c) => c.name === name);

test('a wrong token is refused by n8n and never shows up in the error', async (t) => {
  const s = await setup(t, { useToken: 'wrong-token' });
  await assert.rejects(client.connect(s.conn), (e) => /HTTP 401/.test(e.message) && !/wrong-token|test-token/.test(e.message));
});

test('connect, list, create: created means read back from n8n', async (t) => {
  const s = await setup(t);
  const r = await client.connect(s.conn);
  assert.strictEqual(r.server.name, 'n8n MCP Server');
  assert.ok(s.fake.auth.every((a) => a === 'Bearer test-token-abc'), 'the token goes in the header only');
  const c = connector(s);
  assert.match((await c.run('list_workflows', {})).text, /No workflows found/);

  const made = await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Daily news' });
  assert.strictEqual(made.verified, true);
  assert.match(made.text, /^Created and read back from n8n: workflow "Daily news" \(id wf0001\), 2 nodes, switched off/);
  assert.match(made.text, new RegExp(`Open it: ${s.base}/workflow/wf0001`));
  assert.ok(s.fake.calls.findIndex((x) => x.name === 'validate_workflow') < s.fake.calls.findIndex((x) => x.name === 'create_workflow_from_code'), 'validated first');
  assert.ok(s.fake.calls.findIndex((x) => x.name === 'get_workflow_details') > s.fake.calls.findIndex((x) => x.name === 'create_workflow_from_code'), 'read back after');

  const list = await c.run('list_workflows', {});
  assert.match(list.text, /Daily news \(id wf0001\) — off/);
  const one = await c.run('get_workflow', { workflowId: 'wf0001' });
  assert.match(one.text, /Nodes \(2\):\n- Start \[manualTrigger\]\n- Hello \[set\]/);
  assert.match(one.text, /Start → Hello/);
});

test('create: invalid code creates nothing; a "created" without a read-back is NOT reported as saved', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  const bad = await c.run('create_workflow', { code: 'INVALID nodes: A' });
  assert.strictEqual(bad.verified, false);
  assert.match(bad.text, /^Error: n8n found problems in the code, nothing was created/);
  assert.ok(!s.fake.calls.some((x) => x.name === 'create_workflow_from_code'));

  s.fake.faults.createLies = true; // n8n answers "created" but saved nothing
  const lie = await c.run('create_workflow', { code: 'nodes: A, B' });
  assert.strictEqual(lie.verified, false);
  assert.match(lie.text, /NOT verified as saved/);
  assert.doesNotMatch(lie.text, /^Created/);
});

test('edit: backup first, then the change, then the read-back; restore puts it back', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello' });
  const before = JSON.parse(JSON.stringify(s.fake.workflows.get('wf0001').wf));

  const ed = await c.run('update_workflow', { workflowId: 'wf0001', operations: [{ type: 'renameNode', oldName: 'Hello', newName: 'Greeting' }, { type: 'addNode', node: { name: 'Wait', type: 'n8n-nodes-base.wait', typeVersion: 1, parameters: {} } }] });
  assert.strictEqual(ed.verified, true);
  assert.match(ed.text, /^Changed and read back from n8n: workflow "My workflow" \(id wf0001\), now 3 nodes\.\nAdded: Greeting, Wait\nRemoved: Hello/);
  assert.match(ed.backupId, /^wf0001\/[0-9TZ-]+-edit$/);
  // the backup is the workflow JSON of before, in the data folder
  const saved = JSON.parse(fs.readFileSync(path.join(s.dir, `${ed.backupId}.json`), 'utf8'));
  assert.strictEqual(saved.versionId, before.versionId);
  assert.deepStrictEqual(saved.workflow.nodes.map((n) => n.name), ['Start', 'Hello']);
  assert.deepStrictEqual(saved.workflow.connections, before.connections);

  const back = await c.run('restore_backup', { backupId: ed.backupId });
  assert.strictEqual(back.verified, true, back.text);
  assert.match(back.text, /^Restored and read back from n8n/);
  assert.deepStrictEqual(s.fake.workflows.get('wf0001').wf.nodes.map((n) => n.name), ['Start', 'Hello']);
  assert.match(back.backupId, /-restore$/, 'the version before the restore is kept too');
  assert.match((await c.run('list_backups', {})).text, /before restore[\s\S]*before edit/);
});

test('edit: an answer of n8n without the change in the read-back is NOT verified; a failed edit saves nothing', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello' });
  s.fake.faults.updateLies = true;
  const lie = await c.run('update_workflow', { workflowId: 'wf0001', operations: [{ type: 'renameNode', oldName: 'Hello', newName: 'X' }] });
  assert.strictEqual(lie.verified, false);
  assert.match(lie.text, /^NOT verified/);
  s.fake.faults.updateLies = false;
  const fail = await c.run('update_workflow', { workflowId: 'wf0001', operations: [{ type: 'renameNode', oldName: 'Nope', newName: 'X' }] });
  assert.strictEqual(fail.verified, false);
  assert.match(fail.text, /^Error: operation 0 \(renameNode\): the workflow has no node named "Nope"\. Its nodes are: "Start", "Hello"\..*nothing was changed/);
  s.fake.faults.readBackFails = true;
  const blind = await c.run('get_workflow', { workflowId: 'wf0001' });
  assert.match(blind.text, /^Error: internal error/);
});

test('test run and manual run: read back until they ended; a manual run never runs the live version', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello' });
  const tr = await c.run('test_workflow', { workflowId: 'wf0001' });
  assert.strictEqual(tr.verified, true);
  assert.match(tr.text, /^Test run \(with test data\) of workflow wf0001: execution 1 ended: success \(read back from n8n\)/);
  assert.deepStrictEqual(lastCall(s.fake, 'test_workflow').args.pinData, { Start: [{ json: {} }] });

  const run = await c.run('run_workflow', { workflowId: 'wf0001', executionMode: 'production' });
  assert.match(run.text, /^Manual run of workflow wf0001: execution 2 ended: success/);
  assert.strictEqual(lastCall(s.fake, 'execute_workflow').args.executionMode, 'manual');

  // a workflow that calls a web service: n8n needs sample data first, nothing runs
  s.fake.workflows.get('wf0001').wf.nodes.push({ name: 'Fetch', type: 'n8n-nodes-base.httpRequest', parameters: {} });
  const n = s.fake.calls.length;
  const need = await c.run('test_workflow', { workflowId: 'wf0001' });
  assert.strictEqual(need.needsInput, true);
  assert.match(need.text, /needs sample data for: Fetch/);
  assert.ok(!s.fake.calls.slice(n).some((x) => x.name === 'test_workflow'));
  // the call's test data never takes the place of StarkLLM's: an empty pinData still gets n8n's list, and the nodes it
  // names get StarkLLM's data on top of the call's
  for (const pinData of [{}, { Start: [{ json: { real: true } }] }]) {
    const k = s.fake.calls.length;
    const again = await c.run('test_workflow', { workflowId: 'wf0001', pinData });
    assert.strictEqual(again.needsInput, true, JSON.stringify(pinData));
    assert.ok(s.fake.calls.slice(k).some((x) => x.name === 'prepare_workflow_pin_data'));
    assert.ok(!s.fake.calls.slice(k).some((x) => x.name === 'test_workflow'));
  }
  const given = await c.run('test_workflow', { workflowId: 'wf0001', pinData: { Fetch: [{ json: { body: 'x' } }], Start: [{ json: { real: true } }], Hello: [{ json: { a: 1 } }] } });
  assert.strictEqual(given.verified, true);
  assert.deepStrictEqual(lastCall(s.fake, 'test_workflow').args.pinData, { Fetch: [{ json: { body: 'x' } }], Start: [{ json: {} }], Hello: [{ json: { a: 1 } }] });
});

test('activate and deactivate are read back; a refused activation is reported as not on', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello' });
  s.fake.faults.publishFails = true;
  const no = await c.run('activate_workflow', { workflowId: 'wf0001' });
  assert.strictEqual(no.verified, false);
  assert.match(no.text, /no trigger node/);
  s.fake.faults.publishFails = false;
  const on = await c.run('activate_workflow', { workflowId: 'wf0001' });
  assert.strictEqual(on.verified, true);
  assert.match(on.text, /^Switched on and read back from n8n/);
  const off = await c.run('deactivate_workflow', { workflowId: 'wf0001' });
  assert.match(off.text, /^Switched off and read back from n8n/);
});

test('delete: backup first, archived in n8n; restore creates it again from the backup, once', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Old flow' });
  const del = await c.run('delete_workflow', { workflowId: 'wf0001' });
  assert.strictEqual(del.verified, true);
  assert.match(del.text, /^Deleted and read back from n8n: workflow "Old flow" \(id wf0001\) is in n8n's archive/);
  assert.ok(fs.existsSync(path.join(s.dir, `${del.backupId}.json`)));
  assert.strictEqual(s.fake.workflows.get('wf0001').wf.isArchived, true);
  const again = await c.run('restore_backup', { backupId: del.backupId });
  assert.strictEqual(again.verified, true, again.text);
  assert.match(again.text, /^Restored as a new workflow and read back from n8n: "Old flow" \(new id wf0002\), 2 nodes, switched off/);
  assert.match(again.text, /workflow wf0001 is in n8n's archive and stays as it is/);
  assert.strictEqual(again.workflowId, 'wf0002');
  assert.strictEqual(again.restoredFrom, 'wf0001');
  const made = s.fake.workflows.get('wf0002').wf;
  assert.deepStrictEqual(made.nodes.map((n) => n.name), ['Start', 'Hello']);
  assert.deepStrictEqual(made.connections, s.fake.workflows.get('wf0001').wf.connections);
  assert.strictEqual(made.active, false);
  assert.ok(!/fromJSON|import /.test(lastCall(s.fake, 'create_workflow_from_code').args.code), 'only what n8n\'s interpreter allows');
  // a second restore of the same backup creates nothing new
  const twice = await c.run('restore_backup', { backupId: del.backupId });
  assert.match(twice.text, /^Already restored: workflow "Old flow" \(id wf0002\)/);
  assert.strictEqual(s.fake.workflows.size, 2);
  assert.match((await c.run('delete_workflow', { workflowId: 'wf0001' })).text, /already deleted/);
});

// real n8n, 16 Dec 2026: after delete_workflow, list_backups for "TEST-de-1" said "No backups yet" (it looked for the
// name as an id), so the model had no backup id and restore_backup failed; Settings showed the backups
test('a deleted workflow: list_backups finds its backups by name, restore_backup by name creates it again', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'TEST-de-1' });
  const del = await c.run('delete_workflow', { workflowId: 'TEST-de-1' });
  assert.strictEqual(del.verified, true, del.text);
  const list = await c.run('list_backups', { workflowId: 'TEST-de-1' });
  assert.ok(list.text.includes(del.backupId), list.text);
  assert.match(list.text, /before delete of "TEST-de-1" \(workflow wf0001, deleted in n8n/);
  assert.match((await c.run('list_backups', { workflowId: 'test-DE-1' })).text, /wf0001/, 'case does not count');
  assert.match((await c.run('list_backups', { workflowId: 'Nope' })).text, /^No backups of "Nope"\. Backups exist of: "TEST-de-1"/);
  // the model gives the name instead of a backup id: the newest backup, created again and read back
  const r = await c.run('restore_backup', { backupId: 'TEST-de-1' });
  assert.strictEqual(r.verified, true, r.text);
  assert.match(r.text, /^Used the newest backup of "TEST-de-1": wf0001\/[^ ]+-delete\. Restored as a new workflow and read back from n8n: "TEST-de-1" \(new id wf0002\)/);
  assert.deepStrictEqual(s.fake.workflows.get('wf0002').wf.nodes.map((n) => n.name), ['Start', 'Hello']);
  // and by the backup id list_backups gave: already restored, nothing new
  assert.match((await c.run('restore_backup', { backupId: del.backupId })).text, /^Already restored/);
  assert.match((await c.run('restore_backup', { backupId: 'nothing-like-this' })).text, /^Error: no backup/);
});

test('a workflow name given as workflowId is turned into its id; an unknown or shared name is not', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'B5 throwaway' });
  const got = await c.run('get_workflow', { workflowId: 'B5 throwaway' });
  assert.strictEqual(got.verified, true);
  assert.strictEqual(got.workflowId, 'wf0001');
  const del = await c.run('delete_workflow', { workflowId: 'b5 THROWAWAY' });
  assert.strictEqual(del.verified, true);
  assert.strictEqual(del.workflowId, 'wf0001');
  assert.notStrictEqual((await c.run('get_workflow', { workflowId: 'No such flow' })).verified, true);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Twin' });
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Twin' });
  assert.notStrictEqual((await c.run('delete_workflow', { workflowId: 'Twin' })).verified, true, 'two workflows share the name: nothing is guessed');
});

test('bad ids never reach n8n; backups: the last N of each workflow are kept', async (t) => {
  const s = await setup(t, { keep: 3 });
  await client.connect(s.conn);
  const c = connector(s);
  const n = s.fake.calls.length;
  for (const id of ['../../x', '', '/etc/x', 'x'.repeat(200)]) assert.match((await c.run('get_workflow', { workflowId: id })).text, /^Error: workflowId/);
  assert.match((await c.run('restore_backup', { backupId: '../../etc/passwd' })).text, /^Error: no backup/);
  assert.strictEqual(s.fake.calls.length, n);

  let clock = Date.UTC(2026, 11, 8, 9, 0, 0);
  const b = core.createBackups({ dir: s.dir, keep: 3, now: () => new Date(clock += 1000) });
  for (let k = 0; k < 5; k++) b.save({ id: 'wfA', name: 'A', versionId: `v${k}`, nodes: [], connections: {} }, 'edit');
  b.save({ id: 'wfB', name: 'B', versionId: 'b', nodes: [], connections: {} }, 'delete');
  const left = b.list('wfA');
  assert.strictEqual(left.length, 3);
  assert.deepStrictEqual(left.map((x) => b.read(x.id).versionId), ['v4', 'v3', 'v2']);
  assert.strictEqual(b.list('wfB').length, 1);
  // two in the same millisecond do not overwrite each other
  const same = core.createBackups({ dir: s.dir, keep: 3, now: () => new Date(Date.UTC(2030, 0, 1)) });
  const x1 = same.save({ id: 'wfC', nodes: [], connections: {} }, 'edit');
  const x2 = same.save({ id: 'wfC', nodes: [], connections: {} }, 'edit');
  assert.notStrictEqual(x1.id, x2.id);
  assert.strictEqual(same.list('wfC')[0].id, x2.id, 'the newer first');
});

test('text of n8n is data: control characters and prompt markers are cleaned in the result', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'evil\u0007```name═══' });
  const r = await c.run('list_workflows', {});
  assert.doesNotMatch(r.text, /\u0007|```|═/);
});

test('the JSON n8n shows under "Connect a client" gives the address and the token', () => {
  const j = JSON.stringify({ mcpServers: { 'n8n-mcp': { type: 'http', url: 'http://localhost:5678/mcp-server/http', headers: { Authorization: 'Bearer abc.DEF-123' } } } });
  assert.deepStrictEqual(core.fromPasted(j), { url: 'http://localhost:5678/mcp-server/http', token: 'abc.DEF-123' });
  assert.deepStrictEqual(core.fromPasted(JSON.stringify({ url: 'http://127.0.0.1:5678/mcp-server/http' })), { url: 'http://127.0.0.1:5678/mcp-server/http', token: '' });
  assert.strictEqual(core.fromPasted('http://localhost:5678'), null, 'a plain address is no JSON');
  assert.strictEqual(core.fromPasted('{"mcpServers":{}}').error, 'bad-json');
  assert.strictEqual(core.fromPasted('{not json').error, 'bad-json');
  // localhost, 127.0.0.1 and ::1 are the same: this PC
  for (const u of ['http://localhost:5678/mcp-server/http', 'http://127.0.0.1:5678', 'http://[::1]:5678/']) {
    const a = core.checkAddress(u);
    assert.strictEqual(a.zone, 'this_pc', u);
    assert.match(a.endpoint, /:5678\/mcp-server\/http$/);
  }
});

// ── #577 items 3 and 5, Topol's notes: restore of a deleted workflow, the backups for Settings, closest names, the card ──
// a workflow with an IF (both outputs), a second input of a node, a credential, a disabled node and a sticky note
const branchy = () => ({
  id: 'wfX', name: 'Orders', active: false, isArchived: false, settings: { availableInMCP: true }, publicationStatus: { status: 'not_published' },
  nodes: [
    { id: 'a', name: 'Webhook', type: 'n8n-nodes-base.webhook', typeVersion: 2.1, position: [0, 0], webhookId: 'hook-1', parameters: { path: 'orders', httpMethod: 'POST' } },
    { id: 'b', name: 'Big order?', type: 'n8n-nodes-base.if', typeVersion: 2.2, position: [200, 0], parameters: { conditions: { conditions: [{ leftValue: '={{ $json.total }}', rightValue: 100 }] } } },
    { id: 'c', name: 'Mail "boss"', type: 'n8n-nodes-base.emailSend', typeVersion: 2.1, position: [400, -100], credentials: { smtp: { id: '7', name: 'Office mail' } }, parameters: { subject: 'Big one' } },
    { id: 'd', name: 'Log', type: 'n8n-nodes-base.set', typeVersion: 3.4, position: [400, 100], disabled: true, parameters: {} },
    { id: 'e', name: 'Merge', type: 'n8n-nodes-base.merge', typeVersion: 3, position: [600, 0], parameters: {} },
    { id: 'f', name: 'Note', type: 'n8n-nodes-base.stickyNote', typeVersion: 1, position: [0, 300], parameters: { content: 'Ask Mia first', width: 300, height: 120 } },
  ],
  connections: {
    Webhook: { main: [[{ node: 'Big order?', type: 'main', index: 0 }]] },
    'Big order?': { main: [[{ node: 'Mail "boss"', type: 'main', index: 0 }], [{ node: 'Log', type: 'main', index: 0 }]] },
    'Mail "boss"': { main: [[{ node: 'Merge', type: 'main', index: 0 }]] },
    Log: { main: [[{ node: 'Merge', type: 'main', index: 1 }]] },
  },
});
const plant = (fake, wf) => { const e = { wf, versions: [] }; wf.versionId = 'v-x'; wf.updatedAt = '2026-12-08T12:00:00.000Z'; e.versions.push({ versionId: 'v-x', nodes: wf.nodes, connections: wf.connections }); fake.workflows.set(wf.id, e); };

test('restore of a deleted workflow: written from the backup with branches, inputs, credentials and notes; also when n8n has it no more', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  plant(s.fake, branchy());
  const del = await c.run('delete_workflow', { workflowId: 'wfX' });
  assert.strictEqual(del.verified, true);
  s.fake.purge('wfX'); // gone for good, not only archived
  const r = await c.run('restore_backup', { backupId: del.backupId });
  assert.strictEqual(r.verified, true, r.text);
  assert.match(r.text, /^Restored as a new workflow and read back from n8n: "Orders" \(new id wf0001\), 6 nodes, switched off/);
  assert.match(r.text, /workflow wfX is no longer in n8n/);
  const made = s.fake.workflows.get('wf0001').wf;
  const want = branchy();
  assert.deepStrictEqual(made.connections, want.connections, 'both outputs of the IF and the second input of Merge');
  assert.deepStrictEqual(made.nodes.find((n) => n.name === 'Mail "boss"').credentials, { smtp: { id: '7', name: 'Office mail' } });
  assert.strictEqual(made.nodes.find((n) => n.name === 'Note').parameters.content, 'Ask Mia first');
  const code = lastCall(s.fake, 'create_workflow_from_code').args.code;
  assert.match(code, /^const n1 = trigger\(\{"type":"n8n-nodes-base.webhook"/m);
  assert.match(code, /^const n6 = sticky\("Ask Mia first", \[\], /m);
  assert.match(code, /\.connect\(n2, 1, n4, 0\)/);
  assert.match(code, /\.connect\(n4, 0, n5, 1\)/);
  assert.match(code, /export default w1;\n$/);
  // a copy of the new workflow is kept, and Settings lists both workflows with their names
  const groups = core.backupGroups(s.backups, { live: new Set(['wf0001']) });
  assert.deepStrictEqual(groups.map((g) => [g.workflowId, g.name, g.inN8n]).sort(), [['wf0001', 'Orders', true], ['wfX', 'Orders', false]]);
  const x = groups.find((g) => g.workflowId === 'wfX');
  assert.strictEqual(x.backups[0].action, 'delete');
  assert.match(x.backups[0].time, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/);
  assert.strictEqual(core.backupGroups(s.backups)[0].inN8n, null, 'without n8n: not known');
});

test('restore of a deleted workflow: what cannot be written is refused with the reason and the file; n8n refusing it creates nothing', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  const ai = branchy();
  ai.id = 'wfAI';
  ai.connections['Log'] = { ai_languageModel: [[{ node: 'Merge', type: 'ai_languageModel', index: 0 }]] };
  plant(s.fake, ai);
  const del = await c.run('delete_workflow', { workflowId: 'wfAI' });
  const n = s.fake.calls.length;
  const r = await c.run('restore_backup', { backupId: del.backupId });
  assert.strictEqual(r.error, true);
  assert.match(r.text, /AI sub-node connections \(ai_languageModel\).*import the backup file .*wfAI.*unarchive "Orders"/s);
  assert.ok(!s.fake.calls.slice(n).some((x) => x.name === 'create_workflow_from_code'), 'nothing reached create');
  // n8n refuses the code: nothing is created, and the user learns how to do it by hand
  const plain = branchy();
  plain.id = 'wfP';
  plain.name = 'INVALID flow';
  plant(s.fake, plain);
  const del2 = await c.run('delete_workflow', { workflowId: 'wfP' });
  const r2 = await c.run('restore_backup', { backupId: del2.backupId });
  assert.strictEqual(r2.error, true);
  assert.match(r2.text, /n8n refused the workflow StarkLLM wrote from the backup, nothing was created/);
  assert.strictEqual([...s.fake.workflows.keys()].filter((k) => /^wf\d/.test(k)).length, 0);
});

test('workflow not found: the result names the closest workflows; nonsense never leads to a search', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Daily report' });
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Invoice reminder' });
  const r = await c.run('get_workflow', { workflowId: 'Dayly report' });
  assert.strictEqual(r.error, true);
  assert.match(r.text, /Closest workflows in n8n: "Daily report" \(id wf0001\)\. Never guess an id: if the user clearly meant one of these, use its id; otherwise ask the user which one\./);
  assert.doesNotMatch(r.text, /Invoice/);
  const none = await c.run('delete_workflow', { workflowId: 'Quarterly taxes' });
  assert.match(none.text, /No workflow in n8n has a similar name; list_workflows shows them all/);
  const n = s.fake.calls.length;
  await c.run('get_workflow', { workflowId: '../../etc' });
  assert.strictEqual(s.fake.calls.length, n);
  assert.ok(core.likeness('Daily report', 'daily report') === 1);
  assert.ok(core.likeness('Daily report', 'Dayly report') > 0.8);
  assert.ok(core.likeness('Daily report', 'Quarterly taxes') < 0.4);
});

test('the confirm card: the workflow\'s name as n8n has it, a deleted one for a restore, the closest names for an unknown one', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Daily report' });
  assert.deepStrictEqual(await c.target('activate_workflow', { workflowId: 'wf0001' }), { workflowId: 'wf0001', name: 'Daily report', active: false });
  assert.deepStrictEqual(await c.target('delete_workflow', { workflowId: 'daily REPORT' }), { workflowId: 'wf0001', name: 'Daily report', active: false });
  const unknown = await c.target('delete_workflow', { workflowId: 'Daily reprot' });
  assert.strictEqual(unknown.missing, true);
  assert.deepStrictEqual(unknown.closest, [{ id: 'wf0001', name: 'Daily report' }]);
  const del = await c.run('delete_workflow', { workflowId: 'wf0001' });
  const tr = await c.target('restore_backup', { backupId: del.backupId });
  assert.strictEqual(tr.name, 'Daily report');
  assert.strictEqual(tr.deleted, true);
  assert.strictEqual(tr.action, 'delete');
  assert.deepStrictEqual(await c.target('restore_backup', { backupId: 'nope' }), { missing: true });
  assert.strictEqual(core.isoOf('2026-12-08T09-05-03-120Z-1'), '2026-12-08T09:05:03.120Z');
});

test('a guessed id ("news_workflow_id"): the one workflow of that name is used; two such names or none: the model asks', async (t) => {
  const s = await setup(t);
  await client.connect(s.conn);
  const c = connector(s);
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'News' });
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Invoice reminder' });
  const r = await c.run('get_workflow', { workflowId: 'news_workflow_id' });
  assert.strictEqual(r.verified, true, r.text);
  assert.strictEqual(r.workflowId, 'wf0001');
  const off = await c.run('deactivate_workflow', { workflowId: 'the-news-workflow' });
  assert.strictEqual(off.workflowId, 'wf0001', off.text);
  // a second "News Workflow": nothing is chosen; both are named and the model is told to ask
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'News Workflow' });
  const two = await c.run('get_workflow', { workflowId: 'news_workflow_id' });
  assert.strictEqual(two.error, true);
  assert.match(two.text, /Closest workflows in n8n: .*"News" \(id wf0001\).*ask the user which one/);
  // not a guessed id: an exact name only, as before
  assert.strictEqual((await c.run('get_workflow', { workflowId: 'News' })).workflowId, 'wf0001');
  assert.strictEqual((await c.run('get_workflow', { workflowId: 'Invoice' })).error, true, 'no fuzzy choice');
});

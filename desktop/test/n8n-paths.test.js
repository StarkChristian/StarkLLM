// The paths of setNodeParameter (n8n-paths.js) and the schedule's time (n8n-schedule.js, set_workflow_schedule). Real n8n
// 2.49.9, 16 Dec 2026, S12: n8n refused "rule.interval[0].triggerAtHour" and then "rule" as "invalid or contains unsafe
// segments" (it takes JSON Pointers only), so moving a schedule from 8:00 to 7:30 failed. S11: a made-up node name
// ("Summary Node") failed without the real names.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const core = require('../n8n-core');
const client = require('../mcp-client');
const { segments, flatten, prepare, checkNodeNames } = require('../n8n-paths');
const schedule = require('../n8n-schedule');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');

const wf = { nodes: [{ name: 'Schedule', parameters: { rule: { interval: [{ field: 'days', triggerAtHour: 8, triggerAtMinute: 0 }] }, other: 1 } }] };

test('paths: indexes and dotted names are read; __proto__, constructor and prototype never', () => {
  assert.deepStrictEqual(segments('rule.interval[0].triggerAtHour'), ['rule', 'interval', 0, 'triggerAtHour']);
  assert.deepStrictEqual(segments('parameters.rule.interval.0.triggerAtMinute'), ['rule', 'interval', 0, 'triggerAtMinute']);
  for (const bad of ['__proto__.x', 'rule.__proto__', 'rule.constructor.prototype', 'rule..x', 'rule[x]', '[0].a', '', 'a'.repeat(301)]) {
    assert.strictEqual(segments(bad), null, bad);
  }
  const op = { type: 'setNodeParameter', nodeName: 'Schedule', path: 'rule.interval[0].triggerAtHour', value: 7 };
  const out = flatten(op, wf);
  assert.deepStrictEqual(out, { ...op, path: 'rule', value: { interval: [{ field: 'days', triggerAtHour: 7, triggerAtMinute: 0 }] } });
  assert.strictEqual(wf.nodes[0].parameters.rule.interval[0].triggerAtHour, 8, 'the read workflow stays as it was');
  // what StarkLLM cannot follow goes to n8n unchanged
  for (const same of [
    { ...op, path: 'rule.interval[5].x' }, { ...op, nodeName: 'Nope' }, { ...op, path: 'rule.__proto__[0].x' }, { ...op, path: 'missing[0].x' },
    { type: 'setNodeParameter', nodeName: 'Schedule', path: 'other', value: 2 }, { type: 'renameNode', oldName: 'A', newName: 'B' },
  ]) assert.strictEqual(flatten(same, wf), same);
  assert.ok(!({}).polluted);
});

test('update_workflow: 8:00 -> 7:30 with indexes in the paths works against an n8n that refuses them', async (t) => {
  const fake = createFakeN8n();
  const base = await fake.listen();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-paths-'));
  t.after(async () => { await fake.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const conn = new client.HttpConnection({ url: `${base}/mcp-server/http`, headers: { Authorization: `Bearer ${fake.token}` } });
  await client.connect(conn);
  const c = core.createConnector({ conn, backups: core.createBackups({ dir }), base, sleep: async () => {}, pollTries: 5 });
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Morning' });
  const entry = fake.workflows.get('wf0001');
  entry.wf.nodes[0].parameters = JSON.parse(JSON.stringify(wf.nodes[0].parameters));
  const name = entry.wf.nodes[0].name;
  const r = await c.run('update_workflow', { workflowId: 'wf0001', operations: [
    { type: 'setNodeParameter', nodeName: name, path: 'rule.interval[0].triggerAtHour', value: 7 },
    { type: 'setNodeParameter', nodeName: name, path: 'rule.interval[0].triggerAtMinute', value: 30 },
  ] });
  assert.match(r.text, /^Changed and read back from n8n/, r.text);
  assert.deepStrictEqual(entry.wf.nodes[0].parameters.rule.interval[0], { field: 'days', triggerAtHour: 7, triggerAtMinute: 30 });
  assert.strictEqual(entry.wf.nodes[0].parameters.other, 1);
  // an unsafe path never reaches n8n: the model is told how to write a path
  const calls = fake.calls.length;
  const bad = await c.run('update_workflow', { workflowId: 'wf0001', operations: [{ type: 'setNodeParameter', nodeName: name, path: 'rule.__proto__[0].x', value: 1 }] });
  assert.match(bad.text, /^Error: operation 0: the path "rule\.__proto__\[0\]\.x" is not a safe parameter path\..*"\/rule\/interval\/0\/triggerAtHour".*Nothing was changed\./);
  assert.ok(!fake.calls.slice(calls).some((x) => x.name === 'update_workflow'));
  // the bare top-level name ("rule"), "parameters.rule" and a pointer all reach n8n as the pointer it takes
  for (const [p, h] of [['rule', 6], ['parameters.rule', 5], ['/rule', 9]]) {
    const r = await c.run('update_workflow', { workflowId: 'wf0001', operations: [{ type: 'setNodeParameter', nodeName: name, path: p, value: { interval: [{ field: 'days', triggerAtHour: h, triggerAtMinute: 0 }] } }] });
    assert.match(r.text, /^Changed and read back from n8n/, `${p}: ${r.text}`);
    assert.strictEqual(entry.wf.nodes[0].parameters.rule.interval[0].triggerAtHour, h);
    assert.strictEqual(fake.calls.filter((x) => x.name === 'update_workflow').pop().args.operations[0].path, '/rule');
  }
});

test('paths: every common way to write one becomes the JSON Pointer n8n 2.49.9 takes; unsafe ones are refused here', () => {
  const op = (path, value = 1) => ({ type: 'setNodeParameter', nodeName: 'Schedule', path, value });
  const one = (path) => prepare([op(path)], wf);
  assert.strictEqual(one('rule').operations[0].path, '/rule');
  assert.strictEqual(one('other').operations[0].path, '/other');
  assert.strictEqual(one('parameters.other').operations[0].path, '/other');
  assert.strictEqual(one('/parameters/other').operations[0].path, '/other');
  assert.strictEqual(one('options.timeout').operations[0].path, '/options/timeout');
  assert.strictEqual(one('a~b.c/d').operations[0].path, '/a~0b/c~1d');
  assert.deepStrictEqual(segments('/rule/interval/0/triggerAtMinute'), ['rule', 'interval', 0, 'triggerAtMinute']);
  // an index StarkLLM can follow: the whole top-level parameter, changed in a copy
  const idx = prepare([op('rule.interval[0].triggerAtHour', 7), op('/rule/interval/0/triggerAtMinute', 30)], wf).operations;
  assert.deepStrictEqual(idx.map((o) => o.path), ['/rule', '/rule']);
  assert.deepStrictEqual(idx[1].value, { interval: [{ field: 'days', triggerAtHour: 7, triggerAtMinute: 30 }] });
  // an index it cannot follow goes to n8n as a pointer (n8n indexes existing elements itself)
  assert.strictEqual(prepare([op('rule.interval[3].x')], wf).operations[0].path, '/rule/interval/3/x');
  for (const bad of ['__proto__', 'rule.__proto__', '/rule/constructor', '/prototype/x', 'rule..x', '/rule//x', '/', '', '/a~2', 'rule[x]']) {
    assert.match(prepare([op(bad)], wf).error || '', /is not a safe parameter path/, bad);
  }
  // other operations pass unchanged; a node with its own "parameters" parameter keeps it in the path
  const other = { type: 'renameNode', oldName: 'A', newName: 'B' };
  assert.strictEqual(prepare([other], wf).operations[0], other);
  const mcp = { nodes: [{ name: 'MCP', parameters: { parameters: { a: 1 } } }] };
  assert.strictEqual(prepare([{ type: 'setNodeParameter', nodeName: 'MCP', path: 'parameters.a', value: 2 }], mcp).operations[0].path, '/parameters/a');
  assert.ok(!({}).polluted);
});

test('node names: an unknown one stops the batch with the real names and the closest; case and spaces are forgiven', () => {
  const w = { nodes: [{ name: 'Every day' }, { name: 'Fetch URL' }, { name: 'Summary' }] };
  const r = checkNodeNames([{ type: 'addConnection', source: 'Summary Node', target: 'Fetch URL' }], w);
  assert.match(r.error, /^operation 0 \(addConnection\): the workflow has no node named "Summary Node"\. Its nodes are: "Every day", "Fetch URL", "Summary"\. Closest: "Summary"\. Use a node name exactly as listed/);
  const ok = checkNodeNames([{ type: 'setNodeParameter', nodeName: 'fetch  url', path: 'url', value: 'x' }], w);
  assert.strictEqual(ok.operations[0].nodeName, 'Fetch URL');
  // names are followed through the batch
  assert.ok(!checkNodeNames([
    { type: 'addNode', node: { name: 'Write', type: 'n8n-nodes-base.readWriteFile' } }, { type: 'addConnection', source: 'Summary', target: 'Write' },
    { type: 'renameNode', oldName: 'Write', newName: 'Save' }, { type: 'setNodeParameter', nodeName: 'Save', path: 'x', value: 1 },
  ], w).error);
  assert.match(checkNodeNames([{ type: 'removeNode', nodeName: 'Summary' }, { type: 'setNodeParameter', nodeName: 'Summary', path: 'x', value: 1 }], w).error, /operation 1/);
});

// a workflow shaped like n8n 2.49.9 keeps a Schedule Trigger (v1.2)
const scheduleWf = (rule) => ({ nodes: [
  { id: 'a1', name: 'Every morning', type: 'n8n-nodes-base.scheduleTrigger', typeVersion: 1.2, position: [0, 0], parameters: { rule } },
  { id: 'a2', name: 'Fetch weather', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: [200, 0], parameters: { url: 'https://wetter.mine.de/api', options: {} } },
], connections: { 'Every morning': { main: [[{ node: 'Fetch weather', type: 'main', index: 0 }]] } } });

test('schedule times: "7:30" and its other spellings; every interval with a time of day; cron with a plain time', () => {
  for (const [v, h, m] of [['7:30', 7, 30], ['07:30', 7, 30], ['7.30', 7, 30], ['7', 7, 0], ['7 Uhr', 7, 0], ['7:30 pm', 19, 30], ['12 am', 0, 0], ['19:30:00', 19, 30], [8, 8, 0]]) {
    assert.deepStrictEqual(schedule.parseTime(v), { hour: h, minute: m }, String(v));
  }
  for (const v of ['25:00', '7:60', 'morning', '13 pm', '', null]) assert.strictEqual(schedule.parseTime(v), null, String(v));
  const r = schedule.withTime({ interval: [{ field: 'days', triggerAtHour: 8 }, { field: 'weeks', triggerAtDay: [1], triggerAtHour: 8 }] }, 7, 30);
  assert.deepStrictEqual(r.rule.interval, [{ field: 'days', triggerAtHour: 7, triggerAtMinute: 30 }, { field: 'weeks', triggerAtDay: [1], triggerAtHour: 7, triggerAtMinute: 30 }]);
  assert.deepStrictEqual(r.before.map((x) => schedule.hhmm(x.hour, x.minute)), ['08:00', '08:00']);
  // n8n leaves out its defaults: no rule is every day at 0:00
  assert.deepStrictEqual(schedule.withTime(undefined, 7, 30).rule, { interval: [{ field: 'days', triggerAtHour: 7, triggerAtMinute: 30 }] });
  assert.strictEqual(schedule.withTime({ interval: [{ field: 'cronExpression', expression: '0 8 * * 1-5' }] }, 7, 30).rule.interval[0].expression, '30 7 * * 1-5');
  assert.match(schedule.withTime({ interval: [{ field: 'hours', hoursInterval: 6 }] }, 7, 30).error, /no time of day \(every 6 hours\).*Ask the user/);
  assert.match(schedule.withTime({ interval: [{ field: 'cronExpression', expression: '*/5 * * * *' }] }, 7, 30).error, /no time of day/);
});

test('set_workflow_schedule: 8:00 -> 7:30 on a real-shaped Schedule Trigger, read back; wrong cases say what to do', async (t) => {
  const fake = createFakeN8n();
  const base = await fake.listen();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-sched-'));
  t.after(async () => { await fake.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const conn = new client.HttpConnection({ url: `${base}/mcp-server/http`, headers: { Authorization: `Bearer ${fake.token}` } });
  await client.connect(conn);
  const c = core.createConnector({ conn, backups: core.createBackups({ dir }), base, sleep: async () => {}, pollTries: 5 });
  assert.ok(core.TOOLS.some((x) => x.name === 'set_workflow_schedule'));
  await c.run('create_workflow', { code: 'nodes: Start, Hello', name: 'Morning weather' });
  const entry = fake.workflows.get('wf0001');
  Object.assign(entry.wf, scheduleWf({ interval: [{ field: 'days', triggerAtHour: 8 }] }));
  const r = await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: '7:30' });
  assert.match(r.text, /^Changed and read back from n8n: the schedule "Every morning" of workflow "Morning weather" \(id wf0001\) runs at 07:30 \(it was 08:00\)\./, r.text);
  assert.strictEqual(r.verified, true);
  assert.ok(r.backupId);
  assert.deepStrictEqual(entry.wf.nodes[0].parameters.rule, { interval: [{ field: 'days', triggerAtHour: 7, triggerAtMinute: 30 }] });
  assert.deepStrictEqual(entry.wf.nodes[1].parameters, { url: 'https://wetter.mine.de/api', options: {} });
  assert.strictEqual(fake.calls.filter((x) => x.name === 'update_workflow').pop().args.operations[0].path, '/rule');
  // by name, the workflow's name as id, and the wrong cases
  assert.match((await c.run('set_workflow_schedule', { workflowId: 'Morning weather', time: '06:45', nodeName: 'every morning' })).text, /runs at 06:45 \(it was 07:30\)/);
  assert.match((await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: 'early' })).text, /^Error: time must be a time of day like "07:30"/);
  assert.match((await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: '7:30', nodeName: 'Fetch weather' })).text, /"Fetch weather" is not a Schedule Trigger \[httpRequest\]\. The workflow's Schedule Triggers: "Every morning"/);
  assert.match((await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: '7:30', nodeName: 'Morning Trigger' })).text, /no node named "Morning Trigger"\. Its nodes are: "Every morning", "Fetch weather"/);
  entry.wf.nodes[0].parameters.rule = { interval: [{ field: 'hours', hoursInterval: 6 }] };
  assert.match((await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: '7:30' })).text, /no time of day \(every 6 hours\)/);
  entry.wf.nodes = entry.wf.nodes.slice(1);
  assert.match((await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: '7:30' })).text, /has no Schedule Trigger/);
  // an n8n that says yes but keeps the old time: not verified
  Object.assign(entry.wf, scheduleWf({ interval: [{ field: 'days', triggerAtHour: 8 }] }));
  fake.faults.updateLies = true;
  const lie = await c.run('set_workflow_schedule', { workflowId: 'wf0001', time: '7:30' });
  assert.strictEqual(lie.verified, false);
  assert.match(lie.text, /^NOT verified: the read-back does not show the new time.*runs at 08:00.*wanted 07:30/);
});

test('update_workflow (S11): a made-up node name never reaches n8n; the model gets the real names to retry with', async (t) => {
  const fake = createFakeN8n();
  const base = await fake.listen();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-names-'));
  t.after(async () => { await fake.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  const conn = new client.HttpConnection({ url: `${base}/mcp-server/http`, headers: { Authorization: `Bearer ${fake.token}` } });
  await client.connect(conn);
  const c = core.createConnector({ conn, backups: core.createBackups({ dir }), base, sleep: async () => {}, pollTries: 5 });
  await c.run('create_workflow', { code: 'nodes: Start, Summary', name: 'Daily' });
  const add = (source) => c.run('update_workflow', { workflowId: 'wf0001', operations: [
    { type: 'addNode', node: { name: 'Save', type: 'n8n-nodes-base.readWriteFile', typeVersion: 1, parameters: {} } }, { type: 'addConnection', source, target: 'Save' }] });
  const bad = await add('Summary Node');
  assert.match(bad.text, /^Error: operation 1 \(addConnection\): the workflow has no node named "Summary Node"\. Its nodes are: "Start", "Summary", "Save"\. Closest: "Summary"\./);
  assert.ok(!fake.calls.some((x) => x.name === 'update_workflow'));
  const good = await add('summary');
  assert.match(good.text, /^Changed and read back from n8n.*\nAdded: Save/s);
  assert.deepStrictEqual(fake.workflows.get('wf0001').wf.connections.Summary.main[0].map((x) => x.node), ['Save']);
  assert.match(core.TOOLS.find((x) => x.name === 'update_workflow').description, /use its node names exactly as shown/);
});

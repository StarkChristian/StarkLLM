// setNodeParameter with an array index (n8n-paths.js; Topol, real n8n, 16 Dec 2026, S12: n8n refused
// "rule.interval[0].triggerAtHour" as "invalid or contains unsafe segments", so moving a schedule from 8:00 failed)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const core = require('../n8n-core');
const client = require('../mcp-client');
const { segments, flatten } = require('../n8n-paths');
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
  // the stand-in refuses an index path as n8n does: an unsafe path still reaches n8n and fails there
  const bad = await c.run('update_workflow', { workflowId: 'wf0001', operations: [{ type: 'setNodeParameter', nodeName: name, path: 'rule.__proto__[0].x', value: 1 }] });
  assert.match(bad.text, /invalid or contains unsafe segments/);
});

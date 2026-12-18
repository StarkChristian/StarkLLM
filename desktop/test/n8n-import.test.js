// A deleted n8n workflow written back as Workflow SDK code from StarkLLM's backup (n8n-import.js; #577 item 3): only the
// builders and methods n8n's interpreter allows, every value inside JSON, every main connection with its output and
// input, and refusals for what cannot be written. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const imp = require('../n8n-import');

const node = (name, type = 'n8n-nodes-base.set', extra = {}) => ({ id: `id-${name}`, name, type, typeVersion: 3.4, position: [0, 0], parameters: {}, ...extra });
// what n8n's ast-interpreter allows (packages/@n8n/workflow-sdk/src/ast-interpreter/validators.ts)
const ALLOWED_FUNCTIONS = ['workflow', 'node', 'trigger', 'sticky'];
const ALLOWED_METHODS = ['add', 'connect'];
// the code with the JSON strings blanked out: what is left must be only the allowed calls
const outsideStrings = (code) => code.replace(/"(?:[^"\\]|\\.)*"/g, '""');

test('the code uses only what n8n\'s interpreter allows: const, node/trigger/sticky, workflow().add().connect(), export default', () => {
  const wf = {
    name: 'Flow',
    nodes: [node('Start', 'n8n-nodes-base.manualTrigger', { typeVersion: 1 }), node('If', 'n8n-nodes-base.if', { typeVersion: 2.2 }), node('Yes'), node('No'),
      { id: 's', name: 'Sticky', type: 'n8n-nodes-base.stickyNote', typeVersion: 1, position: [1, 2], parameters: { content: 'hi', color: 3 } }],
    connections: { Start: { main: [[{ node: 'If', type: 'main', index: 0 }]] }, If: { main: [[{ node: 'Yes', type: 'main', index: 0 }], [{ node: 'No', type: 'main', index: 0 }]] } },
  };
  const r = imp.toCode(wf);
  assert.ok(!r.error, r.error);
  const bare = outsideStrings(r.code);
  for (const m of bare.matchAll(/(?<![.\w])([A-Za-z_]\w*)\(/g)) assert.ok(ALLOWED_FUNCTIONS.includes(m[1]), `function ${m[1]}`);
  for (const m of bare.matchAll(/\.([A-Za-z_]\w*)\(/g)) assert.ok(ALLOWED_METHODS.includes(m[1]), `method ${m[1]}`);
  assert.doesNotMatch(bare, /\bimport\b|\blet\b|\bvar\b|=>|\bfunction\b/);
  for (const line of bare.split('\n').filter((l) => /^\S/.test(l))) assert.match(line, /^(const [nw]\d+ = |export default w\d+;$)/);
  assert.match(r.code, /^const n1 = trigger\(/m);
  assert.match(r.code, /^const n2 = node\(\{"type":"n8n-nodes-base.if","version":2.2,/m);
  assert.match(r.code, /^const n5 = sticky\("hi", \[\], \{"name":"Sticky","id":"s","position":\[1,2\],"color":3\}\);$/m);
  assert.match(r.code, /\.connect\(n2, 0, n3, 0\)/);
  assert.match(r.code, /\.connect\(n2, 1, n4, 0\)/);
  assert.deepStrictEqual([r.nodes, r.edges, r.name], [5, 3, 'Flow']);
});

test('text of the backup never becomes code: quotes, backticks, ${} and line breaks stay inside JSON strings', () => {
  const evil = 'x"}); process.exit(1); ({"a":"`${1}`\n';
  const wf = { name: evil, nodes: [node(evil, 'n8n-nodes-base.set', { parameters: { v: evil }, notes: evil })], connections: {} };
  const r = imp.toCode(wf);
  assert.ok(!r.error, r.error);
  assert.doesNotMatch(outsideStrings(r.code), /process|exit|`/);
  const line = r.code.split('\n')[0];
  const json = JSON.parse(line.slice('const n1 = node('.length, -2));
  assert.strictEqual(json.config.name, evil);
  assert.strictEqual(json.config.parameters.v, evil);
  assert.strictEqual(r.name, evil.replace(/\n/g, ' ').trim(), 'the workflow\'s name is one line');
});

test('long workflows are split into statements of at most 40 calls (the interpreter\'s depth limit)', () => {
  const nodes = Array.from({ length: 120 }, (_, k) => node(`N${k}`));
  const connections = {};
  for (let k = 0; k + 1 < nodes.length; k++) connections[`N${k}`] = { main: [[{ node: `N${k + 1}`, type: 'main', index: 0 }]] };
  const r = imp.toCode({ name: 'Long', nodes, connections });
  assert.ok(!r.error, r.error);
  const statements = r.code.split(/;\n/).filter((x) => /const w\d+ =/.test(x));
  assert.strictEqual(statements.length, Math.ceil((120 + 119) / 40));
  for (const st of statements) assert.ok((st.match(/\n  \./g) || []).length <= 40);
  assert.match(r.code, /export default w6;\n$/);
});

test('refused, with the reason: no nodes, too many, two of one name, AI sub-node connections, a connection to a node it lacks', () => {
  assert.match(imp.toCode({ nodes: [] }).error, /no nodes/);
  assert.match(imp.toCode({ nodes: Array.from({ length: 201 }, (_, k) => node(`N${k}`)) }).error, /more than 200 nodes/);
  assert.match(imp.toCode({ nodes: [node('A'), node('A')] }).error, /two nodes named "A"/);
  assert.match(imp.toCode({ nodes: [node('A'), { name: 'B' }] }).error, /node 2 of the backup has no name or type/);
  assert.match(imp.toCode({ nodes: [node('A', 'x', { typeVersion: 'v' })] }).error, /no type version/);
  assert.match(imp.toCode({ nodes: [node('A'), node('M')], connections: { M: { ai_languageModel: [[{ node: 'A', index: 0 }]] } } }).error, /AI sub-node connections \(ai_languageModel\)/);
  assert.match(imp.toCode({ nodes: [node('A')], connections: { A: { main: [[{ node: 'Gone', index: 0 }]] } } }).error, /does not have \("Gone"\)/);
});

test('the same graph: names, types and connections count; positions and empty outputs do not', () => {
  const a = { nodes: [node('A'), node('B')], connections: { A: { main: [[{ node: 'B', type: 'main', index: 0 }]] } } };
  const b = { nodes: [node('B', 'n8n-nodes-base.set', { position: [9, 9] }), node('A')], connections: { A: { main: [[{ node: 'B', type: 'main', index: 0 }], []] }, B: { main: [] } } };
  assert.strictEqual(imp.sameGraph(a, b), true);
  assert.strictEqual(imp.sameGraph(a, { ...b, connections: { A: { main: [[], [{ node: 'B', type: 'main', index: 0 }]] } } }), false, 'another output');
  assert.strictEqual(imp.sameGraph(a, { ...b, nodes: [node('A'), node('B', 'n8n-nodes-base.if')] }), false, 'another type');
});

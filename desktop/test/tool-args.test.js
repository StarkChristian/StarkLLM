// Tool calls: the arguments against the tool's input schema before anything runs (#569, tool-args.js), and the web
// task, which does not do a step whose arguments do not fit and stops after a second one in a row.
const test = require('node:test');
const assert = require('node:assert');
const toolArgs = require('../tool-args');
const { runTask } = require('../webtask-core');

const SEARCH = { type: 'object', properties: { query: { type: 'string' }, n_results: { type: 'integer', minimum: 1, maximum: 10 }, folder_ids: { type: 'array', items: { type: 'integer' } } }, required: ['query'] };

test('the check: required, types, null for an optional argument, items, enum, anyOf, additionalProperties', () => {
  assert.deepStrictEqual(toolArgs.check({ query: 'rent' }, SEARCH), []);
  assert.deepStrictEqual(toolArgs.check({ query: 'rent', folder_ids: null }, SEARCH), [], 'null: as if not given');
  assert.deepStrictEqual(toolArgs.check({}, SEARCH), ['argument "query" is missing']);
  assert.deepStrictEqual(toolArgs.check({ query: 'x', n_results: '5' }, SEARCH), ['argument "n_results" must be an integer']);
  assert.deepStrictEqual(toolArgs.check({ query: 'x', n_results: 50 }, SEARCH), ['argument "n_results" must be at most 10']);
  assert.deepStrictEqual(toolArgs.check({ query: 'x', folder_ids: [1, 'two'] }, SEARCH), ['argument "folder_ids[1]" must be an integer']);
  assert.deepStrictEqual(toolArgs.check('not an object', SEARCH), ['argument "query" is missing']);
  const closed = { type: 'object', properties: { mode: { enum: ['a', 'b'] }, size: { anyOf: [{ type: 'integer' }, { type: 'string', maxLength: 3 }] } }, additionalProperties: false };
  assert.deepStrictEqual(toolArgs.check({ mode: 'a', size: 'big' }, closed), []);
  assert.deepStrictEqual(toolArgs.check({ mode: 'c', size: 'large', extra: 1 }, closed),
    ['argument "mode" must be one of: a, b', 'argument "size" matches none of the allowed forms', 'argument "extra" is not a parameter of this tool']);
  assert.deepStrictEqual(toolArgs.check({ anything: 1 }, undefined), [], 'no schema: nothing to check');
  assert.deepStrictEqual(toolArgs.check({ x: 1 }, { $ref: '#/defs/x' }), [], 'what the check does not know is accepted');
  const n = toolArgs.note('ext__files__read', ['a', 'b', 'c', 'd']);
  assert.match(n, /^Error: the app did not run the tool ext__files__read: a; b; c; and 1 more\. Call the tool once more/);
});

test('the app\'s own tools: "3" for a number and "true" for a yes are taken as meant', () => {
  const p = { type: 'object', properties: { element: { type: 'integer' }, press_enter: { type: 'boolean' }, text: { type: 'string' } } };
  assert.deepStrictEqual(toolArgs.coerce({ element: '3', press_enter: 'true', text: '42' }, p), { element: 3, press_enter: true, text: '42' });
  assert.deepStrictEqual(toolArgs.coerce({ element: 'three' }, p), { element: 'three' });
});

const PAGE = {
  'https://shop.example/': { title: 'Shop', text: 'Coffee beans 500 g for 9.90 EUR.', elements: [{ i: 1, role: 'link', label: 'Details', go: 'https://shop.example/' }] },
};

function browser() {
  const clicks = [];
  return {
    clicks,
    hasPage: () => true,
    async open() {},
    async snapshot() { const p = PAGE['https://shop.example/']; return { url: 'https://shop.example/', title: p.title, elements: p.elements, text: p.text, more: false }; },
    async click(i) { clicks.push(i); return {}; },
    async focusInfo() { return { kind: '', label: '' }; },
    async type() { return {}; },
    async select(i, o) { return o; },
    async scroll() {},
    async back() {},
    async read() { return PAGE['https://shop.example/'].text; },
  };
}

function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const c = calls.shift();
    if (!c) return { content: 'no more steps' };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}

test('web task: a step with arguments that do not fit is not done; the model is told and may try once more', async () => {
  const b = browser();
  const llm = script(['click', { element: { i: 1 } }], ['click', { element: '1' }], ['finish', { answer: '9.90 EUR' }]);
  const r = await runTask({ task: 'How much is the coffee?', browser: b, llm, ask: async () => ({ ok: true }) });
  assert.strictEqual(r.status, 'done', JSON.stringify(r));
  assert.deepStrictEqual(b.clicks, [1], 'only the second click, with "1" taken as the number 1');
  assert.match(JSON.stringify(llm.seen[1]), /did not run the tool click: argument \\"element\\" must be an integer/);
});

test('web task: two such steps in a row end the task, and nothing was done', async () => {
  const b = browser();
  const llm = script(['click', {}], ['type_text', { element: 1 }], ['finish', { answer: 'x' }]);
  const r = await runTask({ task: 'How much is the coffee?', browser: b, llm, ask: async () => ({ ok: true }) });
  assert.strictEqual(r.status, 'error');
  assert.match(r.error, /twice chose a step with arguments that do not fit it \(type_text\)/);
  assert.deepStrictEqual(b.clicks, []);
});

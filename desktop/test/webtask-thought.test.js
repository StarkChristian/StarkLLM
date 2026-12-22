// A model that thinks although it is asked not to ("qwen3:4b" of Ollama's library) writes its thought into the reply of
// a web task, up to "</think>". When the output ends before that, the English notes were taken for the answer.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const cs = require('../context-size');
const { withoutThought } = require('../webtask-replies');
const { runTask } = require('../webtask-core');

const NOTES = 'Okay, the user wants to know the price. Let me look at the page. The lamp is';
const snap = { url: 'https://shop.example/', title: 'Shop', elements: [], text: 'Lamp 39,90 EUR.', shortTexts: [], more: false };
const browser = { hasPage: () => true, address: () => snap.url, open: async () => {}, snapshot: async () => snap, focusInfo: async () => ({ kind: '' }), read: async () => snap.text };
const task = (...replies) => runTask({ task: 'What does the lamp cost?', browser, ask: async () => ({ ok: false }), emit: () => {},
  llm: async () => withoutThought(replies.length > 1 ? replies.shift() : replies[0], true) });

test('which models always think is read from their template, as in the engine', async () => {
  const { models, templates } = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'backend', 'tests', 'always_thinks_templates.json'), 'utf8'));
  for (const [name, m] of Object.entries(models)) {
    const post = async () => ({ ok: true, json: async () => ({ template: templates[m.template] }) });
    const sizer = cs.createContextSizer({ post, ollamaUrl: 'x', hardwareFile: '/nonexistent', env: {} });
    await sizer.numCtx(name, [{ role: 'user', content: 'hi' }], []);
    assert.equal(sizer.alwaysThinks(name), m.always_thinks, name);
  }
});

test('the thought is taken out of the reply; a tool call and every other model stay as they are', () => {
  assert.equal(withoutThought({ content: `${NOTES}\n</think>\n\nThe lamp costs 39,90 EUR.` }, true).content, 'The lamp costs 39,90 EUR.');
  assert.equal(withoutThought({ content: NOTES }, true).content, '');
  const call = { content: NOTES, tool_calls: [{ function: { name: 'finish', arguments: { answer: '39,90 EUR' } } }] };
  assert.equal(withoutThought(call, true), call);
  const plain = { content: NOTES };
  assert.equal(withoutThought(plain, false), plain);
  assert.deepEqual(withoutThought(undefined, true).content, '');
});

test('a thought that was cut off never becomes the answer of the task', async () => {
  const cut = await task({ content: NOTES });
  assert.equal(cut.status, 'error');
  assert.doesNotMatch(JSON.stringify(cut), /Okay, the user/);
  const later = await task({ content: NOTES }, { content: NOTES }, { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'The lamp costs 39,90 EUR.' } } }] });
  assert.deepEqual([later.status, later.answer], ['done', 'The lamp costs 39,90 EUR.']);
});

test('the app asks for it in every call without a schema: a reply with a schema has no thought', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(main, /withoutThought\(j\.message, !call\.format && contextSizer\(\)\.alwaysThinks\(model\)\)/);
});

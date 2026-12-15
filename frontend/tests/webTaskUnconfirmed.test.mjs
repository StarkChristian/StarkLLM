// A web task that was to create or save something, and the page shows no evidence of it (desktop/webtask-evidence.js,
// 8 Dec 2026): the app's "not confirmed" comes first, before the model's own words, in every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { reduceWebTask, initialWebTask } from '../src/utils/webTask.js';

const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
const load = (name, swaps) => {
  let src = readFileSync(new URL(`../src/utils/${name}`, import.meta.url), 'utf8');
  for (const [from, to] of swaps) { assert.ok(src.includes(from), from); src = src.replace(from, to); }
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
};
const { webTaskFactLines } = await load('webTaskText.js', [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]);
const LINE = 'Not confirmed: StarkLLM read the page again after the last step and found no sign that anything was saved or created (no saved note, not in a list, no new address). Please check it in the browser window.';

test('"not confirmed" is the first line the app adds, before any other fact', () => {
  const facts = { saved: 'unconfirmed', sent: ['Save'] };
  const state = reduceWebTask(initialWebTask('x'), { type: 'answer', text: 'Workflow angelegt und gespeichert.', facts });
  assert.deepEqual(state.facts, facts);
  const lines = webTaskFactLines(state.facts);
  assert.equal(lines[0], LINE);
  assert.equal(lines.length, 2);
  assert.deepEqual(webTaskFactLines({ saved: 'confirmed' }), []);
});

test('the chat puts "not confirmed" above the answer and keeps it in the history', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.ok(app.includes("const unconfirmed = state.facts && state.facts.saved === 'unconfirmed' ? `${lines.shift()}\\n\\n` : '';"));
  assert.ok(app.includes("state.status === 'done' ? incomplete + unconfirmed + state.answer + found + pageLink"));
  assert.ok(app.includes('answer: incomplete + unconfirmed + state.answer'));
});

test('"not confirmed" in every language of the app', () => {
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const d = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(d[LINE] && d[LINE] !== LINE, code);
    assert.ok(d[LINE].includes('StarkLLM'), code);
  }
});

// #641: the model wrote its answer as text twice instead of finishing the task (desktop/webtask-core.js)
const INCOMPLETE = 'Incomplete answer: the AI model replied with text instead of finishing the task step by step, so this answer may be missing parts and was not checked. Please check it before you rely on it.';

test('"incomplete answer" is the first line, above "not confirmed", and the chat puts it above the answer', () => {
  const state = reduceWebTask(initialWebTask('x'), { type: 'answer', text: 'About 100 EUR.', facts: { answer: 'incomplete', saved: 'unconfirmed' } });
  const lines = webTaskFactLines(state.facts);
  assert.deepEqual(lines, [INCOMPLETE, LINE]);
  assert.deepEqual(webTaskFactLines({ answer: 'incomplete' }), [INCOMPLETE]);
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.ok(app.includes("const incomplete = state.facts && state.facts.answer === 'incomplete' ? `${lines.shift()}\\n\\n` : '';"));
  assert.ok(app.indexOf('const incomplete =') < app.indexOf('const unconfirmed ='), 'taken from the lines first, as webTaskFactLines puts it first');
});

test('"incomplete answer" in every language of the app', () => {
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const d = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(d[INCOMPLETE] && d[INCOMPLETE] !== INCOMPLETE, code);
  }
});

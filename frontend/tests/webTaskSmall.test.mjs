// A task that went in circles is stopped by the desktop app (desktop/webtask-small.js, the loop guard). The chat says
// what was done, where it stopped and why, in the user's language, from the parts the app sends.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
const load = (name, swaps) => {
  let src = readFileSync(new URL(`../src/utils/${name}`, import.meta.url), 'utf8');
  for (const [from, to] of swaps) { assert.ok(src.includes(from), from); src = src.replace(from, to); }
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
};
const { webTaskEndText, webTaskStepText } = await load('webTaskText.js', [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]);
const { reduceWebTask, initialWebTask } = await import('../src/utils/webTask.js');

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const CODES = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
const ON_SITE = 'StarkLLM stopped this task: the AI model chose the same step three times and the page did not change. The step: {step}. Steps done before: {steps}. It stopped on {site}.';
const NO_SITE = 'StarkLLM stopped this task: the AI model chose the same step three times and nothing changed. The step: {step}. Steps done before: {steps}.';

test('a task that went in circles: the step, the steps before it and the site', () => {
  const stop = { why: 'loop', action: 'click', detail: '[1] More', steps: 4, site: 'a.example' };
  assert.equal(webTaskEndText({ error: 'The AI model chose the same step three times (click [1] More) …', stop }),
    'StarkLLM stopped this task: the AI model chose the same step three times and the page did not change. The step: Clicked [1] More. Steps done before: 4. It stopped on a.example.');
  assert.equal(webTaskEndText({ error: 'x', stop: { why: 'loop', action: 'open', detail: 'https://nowhere.example/', steps: 0, site: '' } }),
    'StarkLLM stopped this task: the AI model chose the same step three times and nothing changed. The step: Opened https://nowhere.example/. Steps done before: 0.');
  assert.match(webTaskEndText({ error: 'x', stop: { why: 'loop', action: 'scroll', detail: 'down', steps: 2, site: 'a.example' } }), /The step: Scrolled down\./);
});

test('every other end keeps its text: a blocked site, a known sentence, something from Ollama', () => {
  assert.equal(webTaskEndText({ error: 'casino.example was not opened because you did not allow it.', stop: { why: 'blocked', site: 'casino.example', steps: 1 } }), 'casino.example was not opened because you did not allow it.');
  assert.equal(webTaskEndText({ error: 'The task was not finished in 30 steps.' }), 'The task was not finished in 30 steps.');
  assert.equal(webTaskEndText({ error: 'Ollama 500: out of memory' }), 'Ollama 500: out of memory');
  assert.equal(webTaskEndText({ error: '' }), '');
  assert.equal(webTaskEndText(null), '');
});

test('the steps of the list keep their words', () => {
  assert.equal(webTaskStepText({ action: 'search', detail: 'coffee' }), 'Searched for “coffee”');
  assert.equal(webTaskStepText({ action: 'blocked', detail: 'x.example' }), 'Not opened: x.example (site rules)');
  assert.equal(webTaskStepText({ action: 'something', detail: 'as it is' }), 'as it is');
});

test('the chat keeps why a task ended', () => {
  const stop = { why: 'loop', action: 'click', detail: '[1] More', steps: 1, site: 'a.example' };
  const state = reduceWebTask(initialWebTask('x'), { type: 'error', text: 'The AI model chose …', stop });
  assert.equal(state.status, 'error');
  assert.deepEqual(state.stop, stop);
  assert.equal('stop' in reduceWebTask(initialWebTask('x'), { type: 'error', text: 'other' }), false);
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  // in the task's language (webTaskUnconfirmed.test.mjs, F10)
  assert.match(app, /tIn\(state\.lang, 'The web task was not finished\.'\) \+ \(state\.error \? ` \$\{webTaskEndText\(state, \(text, values\) => tIn\(state\.lang, text, values\)\)\}` : ''\)/);
  const card = readFileSync(new URL('../src/components/WebTaskCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /role="alert">\{webTaskEndText\(task, \(text, values\) => tIn\(task\.lang, text, values\)\)\}<\/p>/);
});

test('both sentences are translated in all nine languages, with their placeholders', () => {
  for (const code of CODES) {
    const d = dict(code);
    for (const text of [ON_SITE, NO_SITE]) {
      assert.ok(d[text] && d[text] !== text, `${code}: ${text}`);
      for (const p of text.match(/\{\w+\}/g)) assert.ok(d[text].includes(p), `${code}: ${p}`);
      assert.ok(d[text].includes('StarkLLM'), code);
    }
    assert.ok(!d[NO_SITE].includes('{site}'), code);
  }
});

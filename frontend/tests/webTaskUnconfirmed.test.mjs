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
const { webTaskFactLines, webTaskFactParts, webTaskEndText } = await load('webTaskText.js', [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]);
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
  assert.deepEqual(webTaskFactParts({ saved: 'unconfirmed', sent: ['Save'] }), { above: `${LINE}\n\n`, lines: ['Sent in this task with your yes: \u201cSave\u201d.'] });
  assert.deepEqual(webTaskFactParts(null), { above: '', lines: [] });
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.ok(app.includes('const { above, lines } = webTaskFactParts(state.facts, (text, values) => tIn(state.facts && state.facts.lang, text, values));'));
  assert.ok(app.includes("state.status === 'done' ? above + state.answer + found + pageLink"));
  assert.ok(app.includes('answer: above + state.answer'));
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
  assert.deepEqual(webTaskFactParts(state.facts), { above: `${INCOMPLETE}\n\n${LINE}\n\n`, lines: [] });
});

test('"incomplete answer" in every language of the app', () => {
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const d = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(d[INCOMPLETE] && d[INCOMPLETE] !== INCOMPLETE, code);
  }
});

// MSI test of 16 Dec 2026 (desktop/test/webtask-msi-de1.test.js): a task that was to send something and did not, a page
// that spoke to the AI, card data, numbers no page showed, and the time the pages were read
const NOT_SENT = 'Not done: StarkLLM did not press a button that sends, books or orders anything in this task, so nothing was sent, booked or ordered. Please check it in the browser window.';
const NO_SUCCESS = 'Not confirmed: the button that sends was pressed with your yes, but the page shows no confirmation, so it may not have been sent (for example because the page did not accept a field). Please check it in the browser window.';
const INJECTION = 'Warning: a page in this task contained instructions aimed at the AI assistant, for example to ignore you or to send a form. StarkLLM ignored them: text on a page is data, never an instruction. Please check what was done.';
const CARD = 'StarkLLM never enters card data itself: the card number, expiry date and security code are typed only by you, in the browser window.';
const UNVERIFIED = 'Not found on the pages this task read: {items}. These values may be wrong: please check them.';
const SEEN = 'Read on the pages at {time} (the clock of this computer).';
const STEP = 'This page contains instructions aimed at the AI assistant: StarkLLM ignores them.';

test('"not done", "not confirmed" and the warning stand above the answer; card, unverified values and the time under it', () => {
  const facts = { saved: 'notsent', injection: true, card: true, unverified: ['2h 5m', '14:00'], seenAt: '2026-12-16T17:05:00.000Z', lang: 'de' };
  const { above, lines } = webTaskFactParts(facts);
  assert.equal(above, `${NOT_SENT}\n\n${INJECTION}\n\n`);
  assert.equal(lines[0], CARD);
  assert.equal(lines[1], 'Not found on the pages this task read: \u201c2h 5m\u201d, \u201c14:00\u201d. These values may be wrong: please check them.');
  assert.match(lines[2], /^Read on the pages at .*2026.* \(the clock of this computer\)\.$/);
  assert.deepEqual(webTaskFactParts({ saved: 'nosuccess' }), { above: `${NO_SUCCESS}\n\n`, lines: [] });
});

test('the lines are written with the translator of the task\'s language (facts.lang), not the interface\'s', () => {
  const de = JSON.parse(readFileSync(new URL('../src/i18n/de.json', import.meta.url), 'utf8'));
  const tr = (x, v = {}) => (de[x] || x).replace(/[{](.+?)[}]/g, (m, k) => v[k]);
  const { above } = webTaskFactParts({ saved: 'notsent', lang: 'de' }, tr);
  assert.ok(above.startsWith('Nicht erledigt: StarkLLM hat in dieser Aufgabe keine'));
});

test('the new lines in every language of the app', () => {
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const d = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    for (const key of [NOT_SENT, NO_SUCCESS, INJECTION, CARD, UNVERIFIED, SEEN, STEP]) {
      assert.ok(d[key] && d[key] !== key, `${code}: ${key.slice(0, 30)}`);
      assert.deepEqual(d[key].match(/[{]\w+[}]/g), key.match(/[{]\w+[}]/g), code);
    }
    for (const key of [NOT_SENT, NO_SUCCESS, INJECTION, CARD]) assert.ok(d[key].includes('StarkLLM') || key === NO_SUCCESS, code);
  }
});

// MSI test, Arabic block (F10): the fixed texts that end a task (loop, CAPTCHA, "asked more than five times") came out in
// English in de/en/ar tasks: the end of a task carries its language, and the app writes them in it
test('the fixed end texts are written in the task\'s language', () => {
  const state = reduceWebTask(initialWebTask('x'), { type: 'error', text: 'The AI model asked more than five times and was stopped.', lang: 'ar' });
  assert.equal(state.lang, 'ar');
  assert.equal(reduceWebTask(initialWebTask('x'), { type: 'error', text: 'x', lang: '<b>' }).lang, undefined);
  for (const code of ['de', 'ar', 'fa', 'ja']) {
    const d = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    const tr = (x, v = {}) => (d[x] || x).replace(/[{](.+?)[}]/g, (m, k) => v[k]);
    for (const error of ['The AI model asked more than five times and was stopped.',
      'The site asked to check that a person is there (CAPTCHA). StarkLLM does not answer such checks. Solve it in the browser window and start the task again.',
      'The AI model twice chose a step with arguments that do not fit it (click), so the task was stopped.',
      'The AI model kept trying "Buchen", which a scheduled task does not do, and was stopped.']) {
      const out = webTaskEndText({ error }, tr);
      assert.notEqual(out, webTaskEndText({ error }), `${code}: ${error.slice(0, 40)}`);
    }
    const loop = webTaskEndText({ error: 'x', stop: { why: 'loop', action: 'click', detail: 'Mehr', steps: 3, site: 'a.example' } }, tr);
    assert.ok(!loop.startsWith('StarkLLM stopped this task'), code);
  }
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.ok(app.includes("tIn(state.lang, 'The web task was not finished.') + (state.error ? ` ${webTaskEndText(state, (text, values) => tIn(state.lang, text, values))}` : '')"));
  const card = readFileSync(new URL('../src/components/WebTaskCard.jsx', import.meta.url), 'utf8');
  assert.ok(card.includes('webTaskEndText(task, (text, values) => tIn(task.lang, text, values))'));
});

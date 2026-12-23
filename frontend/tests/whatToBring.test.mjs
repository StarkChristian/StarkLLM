// What to bring (utils/whatToBring.js, components/BringList.jsx; engine: services/what_to_bring.py): the letter's own
// items first and word for word, the general hints apart and marked, the ticks kept per letter.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bringRows, generalHint, loadTicks, saveTicks } from '../src/utils/whatToBring.js';

const t = (s) => s;
const read = (f) => readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8');
const BRING = {
  from_letter: [{ text: 'Ihren Personalausweis', quote: 'Bitte bringen Sie Ihren Personalausweis mit.', page: 1, line: 4 }],
  general: ['letter', 'unknown'],
};

test("the letter's items come first and word for word, then the general hints", () => {
  const rows = bringRows(BRING, t);
  assert.deepEqual(rows.map((r) => [r.text, r.fromLetter]), [['Ihren Personalausweis', true], ['This letter', false]]);
  assert.equal(rows[0].item.page, 1);
  assert.deepEqual(bringRows(null, t), []);
  assert.deepEqual(bringRows({ from_letter: [], general: ['id', 'letter'] }, t).map((r) => r.text), ['An ID card or passport', 'This letter']);
  assert.equal(generalHint('anything', t), null);
});

test('the ticks stay per letter', () => {
  const data = {};
  const store = { getItem: (k) => data[k] ?? null, setItem: (k, v) => { data[k] = v; } };
  saveTicks('ws-1', new Set(['g:letter']), store);
  assert.deepEqual([...loadTicks('ws-1', store)], ['g:letter']);
  assert.equal(loadTicks('ws-2', store).size, 0);
  assert.equal(loadTicks('ws-1', { getItem: () => '{broken' }).size, 0);
});

test('the inbox shows the list, and the general hints carry their own label', () => {
  assert.match(read('Inbox.jsx'), /f\.bring && !doc\.suspicious && !doc\.replaced && \(\s*<BringList letterKey=\{key\} bring=\{f\.bring\}/);
  const list = read('BringList.jsx');
  assert.match(list, /t\('General hints, not from the letter:'\)/);
  assert.match(list, /t\('The letter does not say what to bring\.'\)/);
});

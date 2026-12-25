// Letter status (owner 29 Nov): the filter of the documents list and the due-day states
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { matchesStatus, dueState, isOpen, isoDay, STATUS_FILTERS, withMark } from '../src/utils/letterStatus.js';

const docs = [
  { id: 1, letter_status: 'paid', due_date: '2026-12-01' },
  { id: 2, letter_status: 'waiting', due_date: '2026-12-05' },
  { id: 3, letter_status: null, due_date: '2026-12-08' },
  { id: 4, letter_status: 'replied', due_date: null },
  { id: 5 },
];
const ids = (filter) => docs.filter((d) => matchesStatus(d, filter)).map((d) => d.id);

test('the filter of the documents list', () => {
  assert.deepEqual(ids('any'), [1, 2, 3, 4, 5]);
  assert.deepEqual(ids('paid'), [1]);
  assert.deepEqual(ids('waiting'), [2]);
  assert.deepEqual(ids('replied'), [4]);
  assert.deepEqual(ids('none'), [3, 5]);
  assert.deepEqual(ids('due'), [2, 3]);
  assert.deepEqual(STATUS_FILTERS, ['any', 'replied', 'waiting', 'paid', 'none', 'due']);
});

test('a paid or replied letter has no due day that matters', () => {
  assert.equal(isOpen(docs[0]), false);
  assert.equal(dueState(docs[0], '2026-12-06'), null);
  assert.equal(dueState({ letter_status: 'replied', due_date: '2026-12-01' }, '2026-12-06'), null);
});

test('overdue, today, soon and later, on the days of this PC', () => {
  assert.equal(dueState(docs[1], '2026-12-06'), 'overdue');
  assert.equal(dueState({ due_date: '2026-12-06' }, '2026-12-06'), 'today');
  assert.equal(dueState(docs[2], '2026-12-06'), 'soon');
  assert.equal(dueState(docs[2], '2026-12-04'), 'later');
  assert.equal(dueState({ due_date: '2027-01-01' }, '2026-12-30'), 'soon');  // over the year's end
  assert.equal(isoDay(new Date(2026, 0, 5)), '2026-01-05');
});

test('the documents list shows the badge in the user\'s calendar and has the filter', () => {
  const src = readFileSync(new URL('../src/components/DocumentManager.jsx', import.meta.url), 'utf8');
  assert.match(src, /matchesStatus\(doc, statusFilter\)/);
  assert.match(src, /<LetterStatusBadge /);
  assert.match(src, /<LetterStatusFilter value=\{statusFilter\}/);
  assert.match(src, /<LetterStatusEditor doc=\{selectedDoc\}/);
  const badge = readFileSync(new URL('../src/components/LetterStatus.jsx', import.meta.url), 'utf8');
  assert.match(badge, /import \{ day \} from '\.\.\/utils\/locale'/);   // Solar Hijri for Persian, the user's calendar
});

test('every text of the letter status is in all eleven languages', () => {
  const src = readFileSync(new URL('../src/components/LetterStatus.jsx', import.meta.url), 'utf8');
  const keys = [...src.matchAll(/\bt\('([^']+)'/g)].map((m) => m[1]);
  assert.ok(keys.includes('Paid') && keys.includes('With a due date'));
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa', 'pt']) {
    const words = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const k of keys) assert.ok(words[k], `${lang}: ${k}`);
  }
});

test('the selected document takes the saved mark, other documents stay', () => {
  const mark = { document_id: 7, status: 'paid', due_date: '2026-12-24' };
  assert.deepEqual(withMark(mark)({ id: 7, filename: 'a.pdf' }), { id: 7, filename: 'a.pdf', letter_status: 'paid', due_date: '2026-12-24' });
  assert.deepEqual(withMark(mark)({ id: 8 }), { id: 8 });
  assert.equal(withMark(mark)(null), null);
});

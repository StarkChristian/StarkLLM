// The package for the tax advisor (StarkLLM 2.8, option 11): the review list with the user's changes, what the export
// request sends, the password check and the file name from the server.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  defaultYear, yearChoices, effectiveRows, overridesFrom, passwordProblem, counts, nameFromDisposition, MIN_PASSWORD,
  bestYear, isSingular, billNote,
} from '../src/utils/taxPack.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');

const ROWS = [
  { key: 'ws-1', category: 'tax', category_source: 'rules', included: true },
  { key: 'ws-2', category: 'housing', category_source: 'rules', included: true },
  { key: 'ws-3', category: 'tax', category_source: 'rules', included: false, excluded_reason: 'scam' },
  { key: 'ws-4', category: 'other', category_source: 'rules', included: true, suggested: 'work' },
];

test('the default year is last year, and the offered years include the years with letters', () => {
  const today = new Date('2026-11-28T12:00:00');
  assert.equal(defaultYear(today), 2025);
  assert.deepEqual(yearChoices([2024, 2019, 2025], today), [2026, 2025, 2024, 2019]);
  assert.deepEqual(yearChoices(undefined, today), [2026, 2025]);
});

test('the user changes a category, leaves a document out and takes a scam back in', () => {
  const changes = {
    'ws-1': { included: false },
    'ws-2': { category: 'other', source: 'user' },
    'ws-3': { included: true },
    'ws-4': { category: 'work', source: 'model' },
  };
  const rows = effectiveRows(ROWS, changes);
  assert.deepEqual(rows.map((r) => [r.key, r.category, r.included, r.category_source]), [
    ['ws-1', 'tax', false, 'rules'],
    ['ws-2', 'other', true, 'user'],
    ['ws-3', 'tax', true, 'rules'],
    ['ws-4', 'work', true, 'model'],
  ]);
  assert.deepEqual(overridesFrom(ROWS, changes), [
    { key: 'ws-1', included: false },
    { key: 'ws-2', category: 'other', source: 'user' },
    { key: 'ws-3', included: true },
    { key: 'ws-4', category: 'work', source: 'model' },
  ]);
  assert.deepEqual(counts(rows), { included: 3, excluded: 1, byCategory: { tax: 1, insurance: 0, housing: 0, work: 1, health: 0, other: 1 } });
});

test('changes back to the original send nothing, and unknown categories are ignored', () => {
  const changes = { 'ws-1': { included: true, category: 'tax' }, 'ws-2': { category: 'banana' }, 'ws-9': { included: false } };
  assert.deepEqual(overridesFrom(ROWS, changes), []);
  assert.equal(effectiveRows(ROWS, changes)[1].category, 'housing');
  assert.equal(effectiveRows(ROWS, changes).every((r) => !r.changed), true);
});

test('the password is optional, but if given it is long enough and repeated', () => {
  assert.equal(passwordProblem('', ''), null);
  assert.equal(passwordProblem('short', 'short'), 'short');
  assert.equal(passwordProblem('x'.repeat(MIN_PASSWORD), 'y'.repeat(MIN_PASSWORD)), 'different');
  assert.equal(passwordProblem('correct horse', 'correct horse'), null);
  assert.equal(passwordProblem('', 'something'), 'short');
});

test('the file name comes from the server, else the fallback', () => {
  assert.equal(nameFromDisposition("attachment; filename*=UTF-8''Steuerunterlagen_2025.zip", 'x.zip'), 'Steuerunterlagen_2025.zip');
  assert.equal(nameFromDisposition("attachment; filename*=UTF-8''Vergi_belgeleri_2025%C3%A7.zip", 'x.zip'), 'Vergi_belgeleri_2025ç.zip');
  assert.equal(nameFromDisposition(null, 'x.zip'), 'x.zip');
  assert.equal(nameFromDisposition("attachment; filename*=UTF-8''%E0%A4%A.zip", 'x.zip'), 'x.zip');
});

test('the dialog opens on the year that has the letters (round 50: 2025 was shown, the letters were from 2026)', () => {
  const today = new Date('2026-11-29T12:00:00');
  assert.equal(bestYear({ 2026: 9 }, today), 2026);
  assert.equal(bestYear({ 2026: 9, 2025: 2 }, today), 2025);        // last year has letters: the tax return year
  assert.equal(bestYear({ 2026: 3, 2024: 5 }, today), 2024);        // else the year with the most letters
  assert.equal(bestYear({ 2026: 4, 2024: 4 }, today), 2026);        // the newer one of two with as many
  assert.equal(bestYear({}, today), 2025);
  assert.equal(bestYear(undefined, today), 2025);
});

test('one document is singular in every UI language (round 50: "1 are left out")', () => {
  for (const lang of ['en', 'de', 'es', 'fr', 'it', 'pt', 'tr']) {
    assert.equal(isSingular(2, lang), false, lang);
  }
  for (const lang of ['en', 'de', 'es', 'fr', 'it', 'pt']) assert.equal(isSingular(1, lang), true, lang);
  assert.equal(isSingular(0, 'en'), false);
  assert.equal(isSingular(0, 'fr'), true);                          // "0 document est exclu"
  const dialog = fs.readFileSync(path.join(src, 'components', 'TaxPackDialog.jsx'), 'utf8');
  assert.ok(dialog.includes("t('{count} documents go into the package, {left} is left out.'"));
  assert.ok(!dialog.includes('{left} are left out. Check the list'));
  // the package comes in Portuguese for a Portuguese UI (not in English)
  assert.match(dialog, /\['en', 'de', 'es', 'fr', 'it', 'pt', 'ru', 'hi', 'id', 'tr', 'zh', 'ja', 'ar', 'fa'\]\.includes\(language\(\)\)/);
  for (const code of ['de', 'es', 'fr', 'it', 'pt', 'tr']) {
    const dict = JSON.parse(fs.readFileSync(path.join(src, 'i18n', `${code}.json`), 'utf8'));
    for (const k of ['{count} document goes into the package, {left} is left out.', 'Saved. {count} document is in the package.']) {
      assert.ok(dict[k], `${code}: ${k}`);
    }
  }
});

test('a bill and its reminder: the list says which letter is counted, and only for documents in the package', () => {
  const rows = [
    { key: 'ws-1', filename: 'r.pdf', included: true, bill_group: 'ws-1', possibly_same: [] },
    { key: 'ws-2', filename: 'm.pdf', included: true, bill_group: 'ws-1', possibly_same: [] },
    { key: 'ws-3', filename: 'x.pdf', included: true, bill_group: null, possibly_same: ['ws-1'] },
    { key: 'ws-4', filename: 'y.pdf', included: true },
  ];
  assert.deepEqual(billNote(rows[1], rows), { same: 'r.pdf' });
  assert.deepEqual(billNote(rows[2], rows), { maybe: 'r.pdf' });
  assert.equal(billNote(rows[3], rows), null);
  const without = rows.map((r) => (r.key === 'ws-1' ? { ...r, included: false } : r));
  assert.equal(billNote(without[1], without), null);
  assert.equal(billNote(without[2], without), null);
  assert.equal(billNote(without[0], without), null);
});

// §53: one digit system per UI language. The app's own numbers follow the locale (Persian digits in the Persian UI,
// Latin digits in the Arabic UI as its dates since #196); file names, IDs and code stay as they are written.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { formatCount, formatValues, formatDay, localeFor } from '../src/i18n/locales.js';

const I18N = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'i18n');
const LATIN = /[0-9]/;
const PERSIAN = /[\u06F0-\u06F9]/;
const ARABIC_INDIC = /[\u0660-\u0669]/;
const fa = localeFor('fa', []);
const ar = localeFor('ar', []);

test('Persian: counts, pages, days and years in Persian digits, like the dates', () => {
  assert.equal(formatCount(5, fa), '\u06F5');
  assert.equal(formatCount(87, fa), '\u06F8\u06F7');
  assert.equal(formatCount(2027, fa, { grouping: false }), '\u06F2\u06F0\u06F2\u06F7');
  assert.match(formatDay('2026-11-18', fa), PERSIAN);
  assert.doesNotMatch(formatDay('2026-11-18', fa), LATIN);
});

test('Arabic keeps the digits its locale gives, the same for counts and dates (#196)', () => {
  const sample = formatCount(52, ar);
  const date = formatDay('2026-11-18', ar);
  assert.equal(ARABIC_INDIC.test(sample), ARABIC_INDIC.test(date));
  assert.equal(LATIN.test(sample), LATIN.test(date));
});

test('a year is never grouped, a large count is', () => {
  assert.equal(formatCount(2027, 'de'), '2027');
  assert.equal(formatCount(2027, 'en-GB'), '2027');
  assert.equal(formatCount(12345, 'de'), '12.345');
  assert.equal(formatCount(19.4, 'de'), '19,4');
  assert.equal(formatCount('not a number', 'de'), 'not a number');
});

test('t() placeholders: numbers in the locale, text (file names, IDs, codes) as written', () => {
  const v = formatValues({ count: 52, page: 1, file: '01-ornek-elektrik-faturasi.png', id: 'OEP2026000418823', code: '403' }, fa);
  assert.equal(v.count, '\u06F5\u06F2');
  assert.equal(v.page, '\u06F1');
  assert.equal(v.file, '01-ornek-elektrik-faturasi.png');
  assert.equal(v.id, 'OEP2026000418823');
  assert.equal(v.code, '403');
  assert.equal(formatValues(undefined, fa), undefined);
});

test('the Persian texts write their counts in Persian digits ("\u06F1 \u0633\u0646\u062F", "\u06F1 \u0631\u0648\u0632 \u0642\u0628\u0644")', () => {
  const d = JSON.parse(fs.readFileSync(path.join(I18N, 'fa.json'), 'utf8'));
  for (const k of ['1 document', '1 day before', '1 day overdue', '1 step', 'Searching 1 knowledge base folder']) {
    assert.match(d[k], PERSIAN, k);
    assert.doesNotMatch(d[k], LATIN, k);
  }
});

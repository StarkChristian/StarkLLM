// Amounts read from letters are shown in the UI locale (23 Dec: "1,800 CNY" next to "4.200 TRY" in one German list).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { formatLetterAmount, letterAmountValue, localeFor } from '../src/i18n/locales.js';

const NB = '\u00A0';
const fa = localeFor('fa', []);

test('a Chinese and a Turkish amount look alike in one list', () => {
  assert.equal(formatLetterAmount('1,800 CNY', 'de'), `1.800${NB}CNY`);
  assert.equal(formatLetterAmount('4.200 TRY', 'de'), `4.200${NB}TRY`);
  assert.equal(formatLetterAmount('1,800 CNY', 'en-GB'), `1,800${NB}CNY`);
  assert.equal(formatLetterAmount('4.200 TRY', 'en-GB'), `4,200${NB}TRY`);
});

test('the region of the system changes no amount, only the language counts (as on Android and iOS)', () => {
  for (const tag of ['de-US', 'de-GB', 'de-CH', 'de-AT', 'de-DE-u-rg-uszzzz', 'de']) {
    assert.equal(formatLetterAmount('1,800 CNY', tag), `1.800${NB}CNY`, tag);
    assert.equal(formatLetterAmount('1,234.56 USD', tag), `1.234,56${NB}USD`, tag);
  }
  assert.equal(formatLetterAmount('4.200 TRY', 'en-DE'), `4,200${NB}TRY`);
  assert.equal(formatLetterAmount('1.234,56 EUR', 'en-DE'), `1,234.56${NB}EUR`);
});

test('cents only when the letter writes them, in the decimal sign of the locale', () => {
  assert.equal(formatLetterAmount('52,40 EUR', 'de'), `52,40${NB}EUR`);
  assert.equal(formatLetterAmount('52,40 EUR', 'en-GB'), `52.40${NB}EUR`);
  assert.equal(formatLetterAmount('1.234.567,89 EUR', 'en-GB'), `1,234,567.89${NB}EUR`);
  assert.equal(formatLetterAmount('1 234,56 EUR', 'de'), `1.234,56${NB}EUR`);
  assert.equal(formatLetterAmount("1'234.50 CHF", 'de'), `1.234,50${NB}CHF`);
  assert.equal(formatLetterAmount('100,00 EUR', 'en-GB'), `100.00${NB}EUR`);
  assert.equal(formatLetterAmount('412,- EUR', 'de'), `412${NB}EUR`);
  assert.equal(formatLetterAmount('63.40 GBP', 'de'), `63,40${NB}GBP`);
});

test('three decimal currencies keep their rule; an unclear one stays as written', () => {
  assert.equal(formatLetterAmount('12.500 KWD', 'en-GB'), `12.500${NB}KWD`);
  assert.equal(formatLetterAmount('12,500 KWD', 'en-GB'), '12,500 KWD');
});

test('in Persian and Arabic the amount keeps Latin digits, as text from a letter', () => {
  for (const loc of [fa, localeFor('ar', [])]) {
    const shown = formatLetterAmount('1,800 CNY', loc);
    assert.doesNotMatch(shown, /[\u06F0-\u06F9\u0660-\u0669]/);
    assert.equal(shown.replace(/[^0-9]/g, ''), '1800');
    assert.ok(shown.endsWith(`${NB}CNY`), shown);
  }
});

test('text that is no number with a currency code is shown as written', () => {
  assert.equal(formatLetterAmount('142,37 \u20AC', 'en-GB'), '142,37 \u20AC');
  assert.equal(formatLetterAmount('12,00', 'en-GB'), '12,00');
  assert.equal(formatLetterAmount('ca. EUR', 'en-GB'), 'ca. EUR');
  assert.equal(formatLetterAmount(null, 'en-GB'), '');
});

test('the value is the backend\'s (dates_service.parse_number)', () => {
  assert.equal(letterAmountValue('1,800', 'CNY'), 1800);
  assert.equal(letterAmountValue('12,5', 'EUR'), 12.5);
  assert.equal(letterAmountValue('0,500', 'EUR'), 0.5);
  assert.equal(letterAmountValue('1,234,567', 'USD'), 1234567);
  assert.equal(letterAmountValue('1,250.500', 'KWD'), 1250.5);
});

test('the lists show amounts through letterAmount, never the text as the backend sends it', () => {
  const dir = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'components');
  for (const file of ['Dashboard.jsx', 'Deadlines.jsx', 'Inbox.jsx']) {
    const src = fs.readFileSync(path.join(dir, file), 'utf8');
    assert.doesNotMatch(src, /<bdi>\{[\w.]*amount\}<\/bdi>/, file);
    assert.match(src, /letterAmount\(/, file);
  }
});

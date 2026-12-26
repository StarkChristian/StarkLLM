// Hints before deadlines in the Persian and Arabic UI (components/DeadlineHints.jsx, utils/deadlineHints.js): the
// sentence of every kind keeps its name, date and "when"; a Persian UI writes the date in the Solar Hijri calendar with
// the Gregorian date of the letter in brackets, all in Persian digits; an Arabic UI writes its locale's date.
// Non-Latin text is written with escapes (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { hintSentence } from '../src/utils/deadlineHints.js';
import { formatCount, formatDay, gregorianDay, localeFor, ownCalendar } from '../src/i18n/locales.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const KINDS = ['notice_ahead', 'objection_ahead', 'payment_ahead', 'appointment_ahead', 'overdue'];
const LONG = { day: 'numeric', month: 'long', year: 'numeric' };
const LATIN_DIGIT = /[0-9]/;

// the app's t() in short: the text of the language, its {placeholders} filled, numbers in the locale's digits
const translator = (code, locale) => {
  const dict = JSON.parse(read(`../src/i18n/${code}.json`));
  return (key, params = {}) => (dict[key] || key).replace(/\{(\w+)\}/g, (_, k) =>
    (typeof params[k] === 'number' ? formatCount(params[k], locale) : String(params[k] ?? `{${k}}`)));
};
// English is the key: the same sentence without a translation
const english = (key, params = {}) => key.replace(/\{(\w+)\}/g, (_, k) => String(params[k] ?? `{${k}}`));
// the card's dateText (DeadlineHints.jsx), with the UI locale handed over
const dateText = (iso, locale) => {
  const shown = formatDay(iso, locale, LONG);
  const letter = gregorianDay(iso, locale, LONG);
  return letter ? `${shown} (${letter})` : shown;
};

test('the card builds its date as this test does: the UI calendar, then the Gregorian one in brackets', () => {
  const card = read('../src/components/DeadlineHints.jsx');
  assert.match(card, /const shown = day\(iso, \{ day: 'numeric', month: 'long', year: 'numeric' \}\);/);
  assert.match(card, /const letter = gregorian\(iso, \{ day: 'numeric', month: 'long', year: 'numeric' \}\);/);
  assert.match(card, /return letter \? `\$\{shown\} \(\$\{letter\}\)` : shown;/);
});

test('Persian: every kind names the sender and the Solar Hijri date with the Gregorian one, in Persian digits', () => {
  const fa = localeFor('fa', []);
  assert.ok(ownCalendar(fa), 'the Persian UI has its own calendar');
  const t = translator('fa', fa);
  const iso = '2027-01-15';
  const date = dateText(iso, fa);
  assert.ok(date.includes('(') && !LATIN_DIGIT.test(date), date);
  for (const kind of KINDS) {
    const when = kind === 'overdue' ? t('{days} days overdue', { days: 3 }) : t('in {days} days', { days: 12 });
    const s = hintSentence({ kind, sender: 'Stadtwerke' }, t, date, when);
    assert.ok(s && !s.includes('{'), `${kind}: ${s}`);
    assert.ok(s.includes('Stadtwerke') && s.includes(formatDay(iso, fa, LONG)) && s.includes(gregorianDay(iso, fa, LONG)), s);
    assert.ok(s.includes(when), s);
    assert.doesNotMatch(s, LATIN_DIGIT, `${kind}: no Latin digit next to the Persian ones`);
    assert.notEqual(s, hintSentence({ kind, sender: 'Stadtwerke' }, english, date, when), `${kind} is translated`);
  }
});

test('Persian: the last day of the year and Nowruz are written in the Solar Hijri calendar', () => {
  const fa = localeFor('fa', []);
  // 20 March 2027 is 29 Esfand 1405, 21 March 2027 is 1 Farvardin 1406
  assert.ok(dateText('2027-03-20', fa).startsWith(formatDay('2027-03-20', fa, LONG)));
  assert.match(formatDay('2027-03-20', fa, LONG), /\u0627\u0633\u0641\u0646\u062f/, 'Esfand');
  assert.match(formatDay('2027-03-21', fa, LONG), /\u0641\u0631\u0648\u0631\u062f\u06cc\u0646/, 'Farvardin');
  assert.match(formatDay('2027-03-21', fa, LONG), /\u06f1\u06f4\u06f0\u06f6/, '1406 in Persian digits');
});

test('Arabic: every kind names the sender and the date of its locale, with the Gregorian one only beside another calendar', () => {
  const ar = localeFor('ar', []);
  const t = translator('ar', ar);
  const iso = '2027-01-15';
  const date = dateText(iso, ar);
  assert.equal(date.includes('('), ownCalendar(ar), date);
  for (const kind of KINDS) {
    const when = kind === 'overdue' ? t('1 day overdue') : t('tomorrow');
    const s = hintSentence({ kind, title: 'Stadtwerke Rheinstadt' }, t, date, when);
    assert.ok(s && !s.includes('{'), `${kind}: ${s}`);
    assert.ok(s.includes('Stadtwerke Rheinstadt') && s.includes(date) && s.includes(when), s);
    assert.notEqual(s, hintSentence({ kind, title: 'Stadtwerke Rheinstadt' }, english, date, when), `${kind} is translated`);
  }
});

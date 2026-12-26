// Hints before deadlines in the Spanish, French, Italian and Portuguese UI (components/DeadlineHints.jsx,
// utils/deadlineHints.js): the sentence of every kind is translated and keeps its name, date and "when"; the date is
// written with the month's name of the language ("15 de enero de 2027"), Gregorian, with no second date in brackets.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { hintSentence } from '../src/utils/deadlineHints.js';
import { formatCount, formatDay, gregorianDay, localeFor, ownCalendar } from '../src/i18n/locales.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const KINDS = ['notice_ahead', 'objection_ahead', 'payment_ahead', 'appointment_ahead', 'overdue'];
const LONG = { day: 'numeric', month: 'long', year: 'numeric' };
const translator = (code, locale) => {
  const dict = JSON.parse(read(`../src/i18n/${code}.json`));
  return (key, params = {}) => (dict[key] || key).replace(/\{(\w+)\}/g, (_, k) =>
    (typeof params[k] === 'number' ? formatCount(params[k], locale) : String(params[k] ?? `{${k}}`)));
};
const english = (key, params = {}) => key.replace(/\{(\w+)\}/g, (_, k) => String(params[k] ?? `{${k}}`));
// the card's dateText (DeadlineHints.jsx; deadlineHintsFaAr.test.mjs checks the card builds it this way)
const dateText = (iso, locale) => {
  const shown = formatDay(iso, locale, LONG);
  const letter = gregorianDay(iso, locale, LONG);
  return letter ? `${shown} (${letter})` : shown;
};

for (const [code, sender, month] of [['es', 'Iberdrola Clientes', /enero/], ['fr', 'EDF Service Client', /janvier/],
  ['it', 'Enel Energia', /gennaio/], ['pt', 'Enel Distribui\u00e7\u00e3o S\u00e3o Paulo', /janeiro/]]) {
  test(`${code}: every kind is translated and names the sender, the date with its month name and when`, () => {
    const locale = localeFor(code, []);
    assert.equal(ownCalendar(locale), false, 'a Gregorian UI');
    const t = translator(code, locale);
    const date = dateText('2027-01-15', locale);
    assert.ok(month.test(date) && /15/.test(date) && /2027/.test(date) && !date.includes('('), date);
    for (const kind of KINDS) {
      const when = kind === 'overdue' ? t('1 day overdue') : t('in {days} days', { days: 2 });
      const s = hintSentence({ kind, sender }, t, date, when);
      assert.ok(s && !s.includes('{'), `${kind}: ${s}`);
      assert.ok(s.includes(sender) && s.includes(date) && s.includes(when), s);
      assert.notEqual(s, hintSentence({ kind, sender }, english, date, when), `${kind} is translated`);
    }
  });
}

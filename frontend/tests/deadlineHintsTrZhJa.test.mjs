// Hints before deadlines in the Turkish, Chinese and Japanese UI (components/DeadlineHints.jsx, utils/deadlineHints.js):
// the sentence of every kind is translated and keeps its name, date and "when"; the date is the UI locale's own
// (Gregorian in all three, so no second date in brackets). Non-Latin text is written with escapes.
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

for (const [code, sender, yearMark] of [['tr', 'Rheinstadt Elektrik A.\u015e.', /2027/], ['zh', '\u4e0a\u6d77\u7535\u529b\u516c\u53f8', /2027\u5e74/],
  ['ja', '\u6771\u4eac\u96fb\u529b', /2027\u5e74/]]) {
  test(`${code}: every kind is translated and names the sender, the date and when`, () => {
    const locale = localeFor(code, []);
    assert.equal(ownCalendar(locale), false, 'a Gregorian UI: the date the letter writes');
    const t = translator(code, locale);
    const iso = '2027-01-15';
    const date = dateText(iso, locale);
    assert.ok(!date.includes('(') && yearMark.test(date), date);
    for (const kind of KINDS) {
      const when = kind === 'overdue' ? t('{days} days overdue', { days: 2 }) : t('in {days} days', { days: 3 });
      const s = hintSentence({ kind, sender }, t, date, when);
      assert.ok(s && !s.includes('{'), `${kind}: ${s}`);
      assert.ok(s.includes(sender) && s.includes(date) && s.includes(when), s);
      assert.notEqual(s, hintSentence({ kind, sender }, english, date, when), `${kind} is translated`);
    }
  });
}

test('Japanese: the day in the Japanese UI is the Gregorian 15 January 2027, not an era year', () => {
  const ja = formatDay('2027-01-15', localeFor('ja', []), LONG);
  assert.match(ja, /2027\u5e741\u670815\u65e5/);
  assert.doesNotMatch(ja, /\u4ee4\u548c/, 'no era name: the app writes the Gregorian year');
});

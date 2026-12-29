// The deadline calendar (docs/design/proactive.md, 3.1): months in the UI's own calendar (Persian: Solar Hijri), the
// week start of the language, the entries by day, and the List | Calendar switch of the deadline tab.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  addDays, byDay, calendarOf, dayMark, firstDayOfWeek, monthDays, monthGrid, moveDay, partsOf, shiftMonth, weekHeader, weekday,
} from '../src/utils/deadlineCalendar.js';
import { withLookBack } from '../src/utils/deadlineScope.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('a Gregorian month has its days, and the grid starts on the first weekday of the locale', () => {
  const jan = monthDays('2027-01-17');
  assert.equal(jan[0], '2027-01-01');
  assert.equal(jan.at(-1), '2027-01-31');
  assert.equal(monthDays('2028-02-10').length, 29, 'leap year');
  assert.equal(monthDays('2027-02-10').length, 28);
  const weeks = monthGrid('2027-01-06', 'gregory', 1);  // Monday first; 1 Jan 2027 is a Friday
  assert.deepEqual(weeks[0], [null, null, null, null, '2027-01-01', '2027-01-02', '2027-01-03']);
  assert.ok(weeks.every((w) => w.length === 7));
  assert.equal(weeks.flat().filter(Boolean).length, 31);
  assert.equal(monthGrid('2027-01-06', 'gregory', 0)[0][5], '2027-01-01', 'Sunday first: Friday is the sixth column');
});

test('Persian: the month is a Solar Hijri month, Esfand has 30 days in a leap year, weeks start on Saturday', () => {
  assert.equal(calendarOf('fa-u-ca-persian'), 'persian');
  assert.equal(calendarOf('de-DE'), 'gregory');
  assert.deepEqual(partsOf('2027-01-06', 'persian'), { year: 1405, month: 10, day: 16 });
  const dey = monthDays('2027-01-06', 'persian');
  assert.equal(dey[0], '2026-12-22', '1 Dey 1405');
  assert.equal(dey.at(-1), '2027-01-20', '30 Dey 1405');
  assert.equal(monthDays('2025-03-01', 'persian').length, 30, 'Esfand 1403 (leap year)');
  assert.equal(monthDays('2026-03-01', 'persian').length, 29, 'Esfand 1404');
  assert.equal(shiftMonth('2026-03-10', 1, 'persian'), '2026-03-21', 'Nowruz: 1 Farvardin 1405');
  assert.equal(firstDayOfWeek('fa-u-ca-persian'), 6);
  assert.equal(firstDayOfWeek('ar'), 6);
  const grid = monthGrid('2027-01-06', 'persian', 6);
  assert.equal(grid[0].find(Boolean), '2026-12-22');
  assert.equal(grid[0].indexOf('2026-12-22'), (weekday('2026-12-22') - 6 + 7) % 7);
});

test('moving between months keeps the first day, across the turn of the year', () => {
  assert.equal(shiftMonth('2027-01-31', 1), '2027-02-01');
  assert.equal(shiftMonth('2027-01-06', -1), '2026-12-01');
  assert.equal(shiftMonth('2026-12-15', 2), '2027-02-01');
  assert.equal(shiftMonth('2027-03-31', 0), '2027-03-01');
  assert.equal(shiftMonth('2027-03-21', -12, 'persian'), '2026-03-21', 'a year back in Solar Hijri months');
  assert.equal(shiftMonth('2027-03-21', -1, 'persian'), '2027-02-20', 'from Farvardin 1406 back to 1 Esfand 1405');
  assert.equal(shiftMonth('2027-03-20', 1, 'persian'), '2027-03-21', 'from the last day of Esfand to Nowruz');
  assert.equal(shiftMonth('2026-12-31', 1), '2027-01-01', 'from the last day of December to New Year');
});

test('the week header starts on the given day, and a day never moves with the time zone', () => {
  assert.deepEqual(weekHeader(1).map(weekday), [1, 2, 3, 4, 5, 6, 0]);
  assert.deepEqual(weekHeader(6).map(weekday), [6, 0, 1, 2, 3, 4, 5]);
  assert.equal(addDays('2027-03-27', 2), '2027-03-29', 'over the change to summer time');
  assert.equal(addDays('2026-10-24', 2), '2026-10-26', 'over the change to winter time');
});

test('the entries by day and the mark of a day: notice first, then overdue, done when all are done', () => {
  const list = [
    { key: 'a', date: '2027-01-06', state: 'upcoming', done: false },
    { key: 'b', date: '2027-01-06', state: 'upcoming', done: false, notice: { base: '2027-03-31' } },
    { key: 'c', date: '2027-01-02', state: 'overdue', done: false, past: true },
    { key: 'd', date: '2027-01-03', state: 'overdue', done: true, past: true },
  ];
  const days = byDay(list);
  assert.deepEqual(days['2027-01-06'].map((d) => d.key), ['a', 'b']);
  assert.equal(dayMark(days['2027-01-06']), 'notice');
  assert.equal(dayMark(days['2027-01-02']), 'overdue');
  assert.equal(dayMark(days['2027-01-03']), 'done');
  assert.equal(dayMark([{ state: 'soon', done: false, cancel: true }]), 'notice');
  assert.equal(dayMark([{ state: 'soon', done: false }]), 'due');
  assert.equal(dayMark(undefined), null);
});

test('the arrow keys move by a day or a week, mirrored right to left', () => {
  assert.equal(moveDay('2027-01-06', 'ArrowRight'), '2027-01-07');
  assert.equal(moveDay('2027-01-06', 'ArrowRight', true), '2027-01-05');
  assert.equal(moveDay('2027-01-06', 'ArrowDown'), '2027-01-13');
  assert.equal(moveDay('2027-01-06', 'ArrowUp'), '2026-12-30');
  assert.equal(moveDay('2027-01-06', 'Enter'), null);
});

test('the calendar asks for the last two months, the calendar file does not', () => {
  assert.equal(withLookBack(''), 'past_days=62');
  assert.equal(withLookBack('workspace_id=3&include_kb=true'), 'workspace_id=3&include_kb=true&past_days=62');
  const tab = read('../src/components/Deadlines.jsx');
  assert.match(tab, /useDeadlines\(token, 20000, view === 'calendar' \? withLookBack\(scope\) : scope\)/);
  assert.match(tab, /saveCalendar\(headers, list, scope\)/, 'the .ics file keeps the plain scope');
  assert.match(tab, /const all = every\.filter\(\(d\) => !d\.past\)/, 'past entries are not counted in the list');
  assert.match(tab, /<DeadlineCalendar deadlines=\{every\}/);
});

test('every entry in the calendar opens its letter at page and line', () => {
  const cal = read('../src/components/DeadlineCalendar.jsx');
  assert.match(cal, /onClick=\{\(\) => onOpen\(d\)\}/);
  assert.match(cal, /t\('Page \{page\}', \{ page: d\.page \}\)/);
  assert.match(cal, /gregorian\(selected\)/, 'the Gregorian date beside a Solar Hijri day');
  assert.match(cal, /role="grid"/);
});

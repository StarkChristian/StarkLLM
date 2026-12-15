// Scheduled web tasks (schedule-core.js): times, missed runs, changes, and "looking only".
const test = require('node:test');
const assert = require('node:assert');
const s = require('../schedule-core');
const { runTask } = require('../webtask-core');

const at = (y, mo, d, h, mi) => new Date(y, mo - 1, d, h, mi, 0, 0);

test('rules are checked', () => {
  assert.deepEqual(s.cleanRule({ every: 'day', time: '8:05' }), { every: 'day', time: '08:05' });
  assert.deepEqual(s.cleanRule({ every: 'week', time: '18:30', weekday: 1 }), { every: 'week', time: '18:30', weekday: 1 });
  for (const bad of [null, { every: 'hour', time: '08:00' }, { every: 'day', time: '25:00' }, { every: 'week', time: '08:00' }, { every: 'week', time: '08:00', weekday: 7 }]) {
    assert.equal(s.cleanRule(bad), null, JSON.stringify(bad));
  }
});

test('the next run: later today, tomorrow, or the next weekday', () => {
  assert.deepEqual(s.nextRun({ every: 'day', time: '08:00' }, at(2026, 12, 1, 7, 0)), at(2026, 12, 1, 8, 0));
  assert.deepEqual(s.nextRun({ every: 'day', time: '08:00' }, at(2026, 12, 1, 8, 0)), at(2026, 12, 2, 8, 0));
  // 1 December 2026 is a Tuesday; the next Monday is the 7th
  assert.deepEqual(s.nextRun({ every: 'week', time: '09:00', weekday: 1 }, at(2026, 12, 1, 12, 0)), at(2026, 12, 7, 9, 0));
  // daylight saving time (Europe, 29 March 2026): the clock time stays
  const n = s.nextRun({ every: 'day', time: '08:00' }, at(2026, 3, 28, 9, 0));
  assert.equal(n.getHours(), 8);
  assert.equal(n.getDate(), 29);
});

test('due: on time, once after the PC was off, never twice, not when paused', () => {
  const sch = { id: 'a', rule: { every: 'day', time: '08:00' }, created: at(2026, 12, 1, 7, 0).getTime(), lastRun: null };
  assert.equal(s.dueSchedules([sch], at(2026, 12, 1, 7, 59)).length, 0);
  assert.equal(s.dueSchedules([sch], at(2026, 12, 1, 8, 0)).length, 1);
  const ran = { ...sch, lastRun: at(2026, 12, 1, 8, 1).getTime() };
  assert.equal(s.dueSchedules([ran], at(2026, 12, 1, 20, 0)).length, 0);
  // the PC was off for three days: one run, not three
  const late = s.dueSchedules([ran], at(2026, 12, 4, 19, 0));
  assert.equal(late.length, 1);
  const after = { ...ran, lastRun: at(2026, 12, 4, 19, 0).getTime() };
  assert.equal(s.dueSchedules([after], at(2026, 12, 4, 23, 0)).length, 0);
  assert.equal(s.dueSchedules([{ ...sch, enabled: false }], at(2026, 12, 1, 9, 0)).length, 0);
});

test('a change is a different answer, not a different spacing; the first run is no change', () => {
  assert.equal(s.changed('', 'easyJet 71 EUR'), false);
  assert.equal(s.changed('easyJet, 71 EUR.', 'easyjet 71 eur'), false);
  assert.equal(s.changed('easyJet, 71 EUR.', 'easyJet, 69 EUR.'), true);
  let x = s.makeSchedule({ task: 'Cheapest flight Berlin–Rome on 12 Dec?', rule: { every: 'day', time: '08:00' }, model: 'qwen3:14b' }, 1000, 's1');
  x = s.recordRun(x, { status: 'done', answer: 'easyJet 71 EUR' }, 2000);
  assert.equal(x.isChange, false);
  x = s.recordRun(x, { status: 'error', answer: 'The site did not answer.' }, 3000);
  assert.equal(x.lastAnswer, 'easyJet 71 EUR'); // a failed run keeps the last answer
  x = s.recordRun(x, { status: 'done', answer: 'easyJet 64 EUR' }, 4000);
  assert.equal(x.isChange, true);
  assert.equal(x.changedAt, 4000);
  assert.equal(x.runs.length, 3);
  assert.equal(s.makeSchedule({ task: '  ', rule: { every: 'day', time: '08:00' } }), null);
});

test('looking only: a scheduled run never clicks "Book" and never types a password', async () => {
  const pages = {
    'https://f.example/': { title: 'Flights', text: 'Berlin to Rome: 71 EUR', elements: [{ i: 1, role: 'button', label: 'Book now' }, { i: 2, role: 'textbox', label: 'Password', kind: 'password' }] },
  };
  let at_ = 'https://f.example/';
  const clicks = [];
  const typed = [];
  const browser = {
    hasPage: () => true,
    async open() {},
    async snapshot() { const p = pages[at_]; return { url: at_, title: p.title, elements: p.elements, text: p.text, more: false }; },
    async click(i) { clicks.push(i); return {}; },
    async focusInfo(i) { return pages[at_].elements.find((e) => e.i === i); },
    async type(i, text) { typed.push(text); return {}; },
  };
  const calls = [
    { name: 'click', arguments: { element: 1 } },
    { name: 'type_text', arguments: { element: 2, text: 'secret' } },
    { name: 'finish', arguments: { answer: 'The cheapest is 71 EUR.' } },
  ];
  let k = 0;
  const res = await runTask({ task: 'cheapest flight', browser, llm: async () => ({ tool_calls: [{ function: calls[k++] }] }), ask: s.lookingOnlyAsk });
  assert.equal(res.status, 'done');
  assert.deepEqual(clicks, []);
  assert.deepEqual(typed, []);
});

// #642: the alert compares the values of the answers, not their sentences
test('a reworded answer with the same price is no change; a new price is, with the old and the new value', () => {
  assert.equal(s.changed('The cheapest fare is easyJet at 71 EUR.', 'easyJet still costs €71 for that flight.'), false);
  assert.equal(s.changed('Der Preis beträgt 71,50 €.', 'Es kostet weiterhin EUR 71.50.'), false);
  assert.equal(s.changed('Price: 1.234,56 €', 'It costs EUR 1,234.56'), false);
  assert.deepEqual(s.changeOf('The cheapest fare is easyJet at 71 EUR.', 'easyJet now costs €69.'), { before: ['71 EUR'], after: ['€69'] });
  assert.equal(s.changeOf('', 'easyJet 71 EUR'), null, 'the first run is no change');
});

test('Persian and Arabic digits and decimal commas read like ASCII', () => {
  // the answers in Arabic script are in fixtures/schedule-values.json (scripts/check-languages.py)
  const cases = require('./fixtures/schedule-values.json');
  for (const [from, to] of cases.digits) assert.equal(s.asciiDigits(from), to);
  assert.equal(s.numberOf('71,50'), '71.5');
  assert.equal(s.numberOf('1.234,56'), '1234.56');
  assert.equal(s.numberOf('1,234.56'), '1234.56');
  assert.equal(s.numberOf('1 234,5'), '1234.5');
  for (const [a, b] of cases.same) assert.equal(s.changed(a, b), false, `${a} / ${b}`);
  for (const [a, b] of cases.changed) assert.equal(s.changed(a, b), true, `${a} / ${b}`);
});

test('dates, times, percentages and status words are values', () => {
  assert.equal(s.changed('The train leaves at 08:30 on 2026-12-15.', 'On 15.12.2026 the train departs at 8:30 am.'), false);
  assert.deepEqual(s.changeOf('Departure 08:30', 'Departure now at 09:10'), { before: ['08:30'], after: ['09:10'] });
  assert.equal(s.changed('Deadline: 15/12/2026', 'The deadline is 2026年12月15日'), false);
  assert.equal(s.changed('Interest rate 3,5 %', 'The rate stays at 3.5%'), false);
  assert.deepEqual(s.changeOf('The lamp is available.', 'The lamp is sold out now.'), { before: ['available'], after: ['sold out'] });
  assert.equal(s.changed('The book is available.', 'You can still get the book, it is available.'), false);
  assert.equal(s.changed('The book is available.', 'The book is not available.'), true, '"not available" is not "available"');
  assert.equal(s.changed('Flug LH 123 ist verspätet.', 'LH 123: verspätet'), false);
  const v = s.valuesOf('€71.50 on 15.12.2026 at 8:30 pm, 12,5 % off, sold out').values.map((x) => x.key);
  assert.deepEqual(v, ['date:2026-12-15', 'time:20:30', 'percent:12.5', 'money:EUR:71.5', 'status:soldout']);
});

test('without a value: plain numbers, and without numbers the text', () => {
  assert.equal(s.changed('There are 3 seats left.', 'Still 3 seats are left.'), false);
  assert.deepEqual(s.changeOf('There are 3 seats left.', 'Only 2 seats are left.'), { before: ['3'], after: ['2'] });
  assert.deepEqual(s.changeOf('No timetable is shown yet.', 'The timetable is online now.'), { before: [], after: [] });
  assert.equal(s.changeOf('No timetable is shown yet.', 'no timetable is shown yet'), null);
  // one answer with a value, the other without: a change (the price is gone)
  assert.deepEqual(s.changeOf('The fare is 71 EUR.', 'The site shows no fare today.'), { before: ['71 EUR'], after: [] });
});

test('recordRun gives the values that changed for the notification', () => {
  let x = s.makeSchedule({ task: 'Fare Berlin–Rome?', rule: { every: 'day', time: '08:00' } }, 1000, 's1');
  x = s.recordRun(x, { status: 'done', answer: 'easyJet: 71 EUR' }, 2000);
  x = s.recordRun(x, { status: 'done', answer: 'The cheapest is still easyJet, €71.' }, 3000);
  assert.equal(x.isChange, false);
  assert.equal(x.change, null);
  x = s.recordRun(x, { status: 'done', answer: 'easyJet went up to €84.' }, 4000);
  assert.equal(x.isChange, true);
  assert.deepEqual(x.change, { before: ['€71'], after: ['€84'] });
});

test('the notification shows the old and the new value', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.ok(src.includes("const { isChange, change, ...kept } = done;"), 'the change is not kept with the schedule');
  assert.ok(src.includes('schedule.changeText(change, result.answer, t)'));
  const t = (text, v) => text.replace(/[{](\w+)[}]/g, (m, k) => v[k]);
  assert.equal(s.changeText({ before: ['€71'], after: ['€84'] }, 'easyJet went up to €84.', t), 'Before: €71. Now: €84.');
  assert.equal(s.changeText({ before: [], after: ['€84'] }, 'x', t), 'Before: \u2013. Now: €84.');
  assert.equal(s.changeText({ before: [], after: [] }, 'The timetable is online now.', t), 'The timetable is online now.');
});

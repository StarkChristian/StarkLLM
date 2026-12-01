// The engine stores times in UTC without a zone: the day a document was added is the day on this PC (quality review A30:
// 1 January 2027, 00:30 in Germany was shown as 31.12.2026).
process.env.TZ = 'Europe/Berlin';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { serverDate, localDay } from '../src/utils/time.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the day on this PC, also just after midnight', () => {
  assert.equal(serverDate('2026-12-31T23:30:00').toLocaleDateString('de-DE'), '1.1.2027');
  assert.equal(localDay('2026-12-31T23:30:00'), '2027-01-01');
  assert.equal(localDay('2026-12-31T22:30:00.123456'), '2026-12-31');
  assert.equal(localDay('2026-12-31T23:30:00+00:00'), '2027-01-01');
  assert.equal(localDay(''), '');
  assert.equal(localDay(null), '');
});

test('the inbox and the home page read the time a document was added as UTC', () => {
  for (const page of ['Inbox', 'Dashboard']) {
    const src = read(`../src/components/${page}.jsx`);
    assert.match(src, /serverDate\(doc\.added\)/, page);
    assert.doesNotMatch(src, /new Date\(doc\.added\)|added \|\| ''\)\.slice\(0, 10\)/, page);
  }
});

test('the calendar file of the home page is asked for in the UI language, and a refund is money the user receives', () => {
  assert.match(read('../src/components/Dashboard.jsx'), /dates\.ics\?lang=\$\{language\(\)\}/);
  for (const page of ['Inbox', 'Dashboard', 'Deadlines']) assert.match(read(`../src/components/${page}.jsx`), /d\.incoming \? t\('You receive'\)/, page);
});

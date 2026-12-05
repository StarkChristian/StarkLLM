// The morning brief and the due-date notice (owner 29 Nov): once a day, the notice off by default and nameless
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { shouldShowBrief, closeBrief, briefSince, briefIsEmpty, dueNotice, noticeShown, notificationsEnabled,
  setNotificationsEnabled, setBriefEnabled } from '../src/utils/morningBrief.js';

const store = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)) }; };

test('the card shows once a day while it is on', () => {
  const s = store();
  assert.equal(shouldShowBrief(s, '2026-12-06'), true);
  closeBrief(s, '2026-12-06', new Date('2026-12-06T07:00:00Z'));
  assert.equal(shouldShowBrief(s, '2026-12-06'), false);
  assert.equal(briefSince(s), '2026-12-06T07:00:00.000Z');
  assert.equal(shouldShowBrief(s, '2026-12-07'), true);
  setBriefEnabled(s, false);
  assert.equal(shouldShowBrief(s, '2026-12-08'), false);
  assert.equal(briefIsEmpty({ overdue: [], due: [], new_documents: { count: 0 }, unfinished_tasks: { count: 0 } }), true);
  assert.equal(briefIsEmpty({ overdue: [{}], due: [], new_documents: { count: 0 }, unfinished_tasks: { count: 0 } }), false);
});

test('the notice is off by default, counts open letters, and comes once a day', () => {
  const s = store();
  const statuses = [
    { status: 'waiting', due_date: '2026-12-01' },
    { status: null, due_date: '2026-12-06' },
    { status: null, due_date: '2026-12-07' },
    { status: 'paid', due_date: '2026-12-06' },
    { status: 'replied', due_date: '2026-12-02' },
    { status: null, due_date: '2026-12-20' },
  ];
  assert.equal(notificationsEnabled(s), false);
  assert.equal(dueNotice(statuses, s, '2026-12-06'), null);
  setNotificationsEnabled(s, true);
  assert.deepEqual(dueNotice(statuses, s, '2026-12-06'), { overdue: 1, today: 1, tomorrow: 1 });
  noticeShown(s, '2026-12-06');
  assert.equal(dueNotice(statuses, s, '2026-12-06'), null);
  assert.deepEqual(dueNotice(statuses, s, '2026-12-31'), { overdue: 4, today: 0, tomorrow: 0 });
  assert.equal(dueNotice([{ status: null, due_date: '2027-01-01' }], s, '2026-12-31').tomorrow, 1);
  assert.equal(dueNotice([], s, '2026-12-31'), null);
});

test('the app has the card and the notifier; the notice names no letter', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /<MorningBrief token=\{token\}/);
  assert.match(app, /<DueNotifier token=\{token\} \/>/);
  const notifier = readFileSync(new URL('../src/components/DueNotifier.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(notifier, /filename/);
  const card = readFileSync(new URL('../src/components/MorningBrief.jsx', import.meta.url), 'utf8');
  assert.match(card, /import \{ day \} from '\.\.\/utils\/locale'/);
});

// Routines (docs/design/safe-agent.md section 8): the morning brief runs when the engine says it is due, shows the
// sections of GET /api/v1/brief, and reports only what happened, never the content.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dueBrief, briefSections, runReport, atFromInput, briefQuery, FIRST_START, wantsNotice, briefNotice } from '../src/utils/routines.js';

const src = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('the brief runs only when it is on and due', () => {
  assert.equal(dueBrief({ routines: [{ id: 1, kind: 'morning_brief', state: 'on', due: null }] }), null);
  assert.equal(dueBrief({ routines: [{ id: 1, kind: 'morning_brief', state: 'paused', due: 'first_start' }] }), null);
  assert.equal(dueBrief({ routines: [{ id: 1, kind: 'morning_brief', state: 'on', due: 'catch_up' }] }).id, 1);
  assert.equal(dueBrief(null), null);
});

test('sections in their order, unknown kinds last, empty ones out, five items at most', () => {
  const items = (n) => Array.from({ length: n }, (_, i) => ({ id: `k${i}`, title: `T${i}` }));
  const s = briefSections({ sections: [
    { kind: 'new_documents', count: 2, items: items(2) },
    { kind: 'open_tasks', count: 1, items: items(1) },
    { kind: 'overdue', count: 9, items: items(7) },
    { kind: 'hint', count: 0, items: [] },
  ] });
  assert.deepEqual(s.map((x) => x.kind), ['overdue', 'new_documents', 'open_tasks']);
  assert.equal(s[0].items.length, 5);
  assert.equal(s[0].count, 9);
  assert.equal(s[2].known, false);
  assert.deepEqual(briefSections({}), []);
});

test('a run reports cause, outcome and parts only', () => {
  assert.deepEqual(runReport('first_start', [{}, {}]), { cause: 'first_start', outcome: 'done', parts: 2 });
  assert.deepEqual(runReport('run_now', []), { cause: 'run_now', outcome: 'nothing_new', parts: 0 });
});

test('time and query', () => {
  assert.equal(atFromInput(''), FIRST_START);
  assert.equal(atFromInput('07:30'), '07:30');
  assert.equal(atFromInput('7:30'), null);
  assert.equal(briefQuery(4, '2027-01-04T08:00:00'), '?workspace_id=4&since=2027-01-04T08%3A00%3A00');
  assert.equal(briefQuery(undefined, null), '');
});

test('wired into the app and Settings; the card says what it did not use', () => {
  assert.match(src('App.jsx'), /<RoutineRunner token=\{token\}/);
  assert.match(src('components/PrivacyPanel.jsx'), /<RoutineSettings token=\{token\} \/>/);
  assert.match(src('components/MorningBriefCard.jsx'), /Not used: memory, the internet, an AI model\./);
  for (const k of ['notice_ahead', 'objection_ahead', 'payment_ahead', 'appointment_ahead']) assert.match(src('components/MorningBriefCard.jsx'), new RegExp(`${k}: \\(\\) => t\\('`));
  assert.doesNotMatch(src('components/RoutineRunner.jsx'), /title|filename/);   // the report carries no content
});

test('the notice: asked for, something to show, and the page passes no text', () => {
  assert.equal(wantsNotice({ notify: true }, { outcome: 'done' }), true);
  assert.equal(wantsNotice({ notify: false }, { outcome: 'done' }), false);
  assert.equal(wantsNotice({ notify: true }, { outcome: 'nothing_new' }), false);
  assert.equal(briefNotice(), null);                                         // in a browser there is none
  assert.match(src('components/RoutineRunner.jsx'), /notice\.briefReady\(\)/); // called without any argument
});

// The words of an answer reach the page at most every 50 ms, not with every word (#741, utils/streamPace.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { PACE_MS, streamPace } from '../src/utils/streamPace.js';

function clock() {
  let time = 1000;
  const due = [];
  return {
    now: () => time,
    later: (work, ms) => { const job = { at: time + ms, work }; due.push(job); return job; },
    stopLater: (job) => { const k = due.indexOf(job); if (k >= 0) due.splice(k, 1); },
    pass(ms) {
      const end = time + ms;
      for (;;) {
        due.sort((a, b) => a.at - b.at);
        if (!due.length || due[0].at > end) break;
        const job = due.shift();
        time = job.at;
        job.work();
      }
      time = end;
    },
  };
}

test('500 words in one second reach the page about 20 times, the first at once and the last whole', () => {
  const c = clock();
  const drawn = [];
  const pace = streamPace((v) => drawn.push(v), c);
  let text = '';
  for (let k = 0; k < 500; k++) {
    text += ` w${k}`;
    pace.push(text);
    if (k === 0) assert.deepEqual(drawn, [' w0'], 'the first word at once');
    c.pass(2);
  }
  pace.flush();
  assert.ok(drawn.length <= 1000 / PACE_MS + 2, `drawn ${drawn.length} times`);
  assert.ok(drawn.length >= 1000 / PACE_MS - 2, `drawn ${drawn.length} times`);
  assert.equal(drawn.at(-1), text);
  pace.flush();
  c.pass(1000);
  assert.equal(drawn.at(-1), text);
  assert.ok(drawn.length <= 1000 / PACE_MS + 2, 'nothing more after the end');
});

test('a slow model: every word is shown when it comes', () => {
  const c = clock();
  const drawn = [];
  const pace = streamPace((v) => drawn.push(v), c);
  for (let k = 0; k < 5; k++) { pace.push(k); c.pass(200); }
  assert.deepEqual(drawn, [0, 1, 2, 3, 4]);
});

test('cancel: no word comes later (a stopped answer is shown by its own code)', () => {
  const c = clock();
  const drawn = [];
  const pace = streamPace((v) => drawn.push(v), c);
  pace.push('a');
  pace.push('ab');
  pace.cancel();
  c.pass(1000);
  assert.deepEqual(drawn, ['a']);
});

test('App.jsx puts the streamed words through the pace, and shows the rest at the end', () => {
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  const loop = app.slice(app.indexOf('const reader = response.body.getReader();'), app.indexOf('refreshAnswerSources(response.headers'));
  assert.ok(loop.includes('shown.push({ ...answer.fields, content: fullText, streamStatus, loadingMinutes: tooLongLoading.minutes() })'));
  assert.ok(!/setMessages\(prev => patchTurn\(prev, answer\.turnId, \{ \.\.\.answer\.fields, content: fullText/.test(loop), 'no drawing per word');
  assert.ok(loop.indexOf('shown.flush()') > loop.indexOf('shown.push('));
  assert.match(app, /if \(shown\) shown\.cancel\(\);/);
});

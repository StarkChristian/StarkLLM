// "Report this answer" in the app window (components/ReportAnswer.jsx, utils/answerReport.js): the same contract as the
// phone (PUT and DELETE /api/v1/chat/message/{id}/report), kept on this computer, nothing sent anywhere else.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { REPORT_REASONS, MAX_REPORT_NOTE, reportOf, reportRequest } from '../src/utils/answerReport.js';

const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test('a report is a PUT with the reason and a note only when there is one; taking it back is a DELETE', () => {
  const put = reportRequest(7, { reason: 'wrong', note: '  not true  ' }, 'TOKEN');
  assert.equal(put.url, '/api/v1/chat/message/7/report');
  assert.equal(put.init.method, 'PUT');
  assert.deepEqual(JSON.parse(put.init.body), { reason: 'wrong', note: 'not true' });
  assert.equal(put.init.headers.Authorization, 'Bearer TOKEN');
  assert.deepEqual(JSON.parse(reportRequest(7, { reason: 'other', note: '   ' }, 'T').init.body), { reason: 'other' });
  assert.equal(JSON.parse(reportRequest(7, { reason: 'other', note: 'x'.repeat(600) }, 'T').init.body).note.length, MAX_REPORT_NOTE);
  // cut at whole characters: 500 emoji stay 500 emoji, never half of one
  const emoji = JSON.parse(reportRequest(7, { reason: 'other', note: '\u{1F600}'.repeat(501) }, 'T').init.body).note;
  assert.equal(Array.from(emoji).length, MAX_REPORT_NOTE);
  assert.ok(!/[\uD800-\uDBFF]$/.test(emoji), 'no half character at the end');
  assert.equal(Array.from(JSON.parse(reportRequest(7, { reason: 'other', note: 'a' + '\u{1F600}'.repeat(500) }, 'T').init.body).note).length, MAX_REPORT_NOTE);
  const del = reportRequest(7, null, 'TOKEN');
  assert.equal(del.init.method, 'DELETE');
  assert.equal(del.init.body, undefined);
  assert.deepEqual(REPORT_REASONS, ['offensive', 'wrong', 'other']);
});

test('a message shows a report only with a known reason', () => {
  assert.equal(reportOf({ report: null }), null);
  assert.equal(reportOf({}), null);
  assert.equal(reportOf({ report: { reason: 'spam' } }), null);
  assert.deepEqual(reportOf({ report: { reason: 'offensive', note: null, at: 'x' } }), { reason: 'offensive', note: null, at: 'x' });
});

test('the flag is under every saved answer, beside the thumbs', () => {
  const chat = read('components/ChatArea.jsx');
  const thumbs = chat.indexOf("onClick={() => handleFeedback('negative')}");
  const flag = chat.indexOf('<ReportAnswer msg={msg} token={token} className={styles.actionBtn} />');
  assert.ok(thumbs > 0 && flag > thumbs && flag - thumbs < 600, 'right after the thumbs, inside the answer-only block');
  const card = read('components/ReportAnswer.jsx');
  assert.match(card, /if \(!msg\.id \|\| !token\) return null;/, 'no flag for an answer the engine has not saved');
});

test('the dialog: the answer quoted, three reasons, an optional note, where it is kept, and take back', () => {
  const card = read('components/ReportAnswer.jsx');
  assert.match(card, /<DialogBox className=\{box\.box\} onClose=\{\(\) => setOpen\(false\)\} labelledBy=\{`\$\{id\}-title`\}>/);
  assert.match(card, /<blockquote className=\{styles\.quote\} dir="auto" tabIndex=\{0\}>\{msg\.content\}<\/blockquote>/,
    'the quote scrolls, so it can be reached with the keyboard');
  assert.match(card, /<div className=\{box\.overlay\} dir=\{pageDirection\(\)\} lang=\{language\(\)\}>/,
    "the app's direction and language, not those of the answer around it");
  for (const words of ['Offensive or harmful', 'Wrong or misleading', 'Something else', 'Note (optional)',
    'The answer is marked on your computer. Nothing is sent anywhere else.', 'Take back the report', 'Reported',
    'Thank you. The answer is marked on your computer.', 'The report is taken back.']) assert.ok(card.includes(`t('${words}')`), words);
  assert.match(card, /type="radio"/);
  assert.match(card, /maxLength=\{MAX_REPORT_NOTE\}/);
  assert.match(card, /disabled=\{!reason\}/, 'Report waits for a reason');
  assert.match(card, /\{report && <button type="button" className="btn-secondary" onClick=\{\(\) => save\(null\)\}>/);
  assert.match(card, /role="status" aria-live="polite"/);
  // the only call is the engine's own route: nothing goes anywhere else
  assert.deepEqual(card.match(/fetch\(/g), ['fetch(']);
  assert.doesNotMatch(read('utils/answerReport.js'), /https?:\/\//);
});

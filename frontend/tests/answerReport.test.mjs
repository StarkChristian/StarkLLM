// "Report this answer" in the app window (components/ReportAnswer.jsx, utils/answerReport.js): the same contract as the
// phone (PUT and DELETE /api/v1/chat/message/{id}/report), kept on this computer, nothing sent anywhere else.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { REPORT_REASONS, MAX_REPORT_NOTE, quoteText, reportOf, reportRequest } from '../src/utils/answerReport.js';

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

test('the quote shows the words of the answer without markdown marks', () => {
  assert.equal(quoteText('According to [letter-en.png], the letter asks you to **renew the contract** by 15 December.\n\n- Amount: 120 EUR\n- Customer number: K-123'),
    'According to [letter-en.png], the letter asks you to renew the contract by 15 December.\n\u2022 Amount: 120 EUR\n\u2022 Customer number: K-123');
  assert.equal(quoteText('## Next step\r\n> Pay *today*, see [the bill](https://x.example) and `IBAN`.'), 'Next step\nPay today, see the bill and IBAN.');
  assert.equal(quoteText('file_name_2026.pdf costs 2 * 3 EUR; __done__'), 'file_name_2026.pdf costs 2 * 3 EUR; done', 'a mark only around words');
  assert.equal(quoteText('1. first\n2. second'), '1. first\n2. second', 'numbers stay');
  assert.equal(quoteText(''), '');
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
  assert.match(card, /<blockquote className=\{styles\.quote\} dir="auto" tabIndex=\{0\}>\{quoteText\(msg\.content\)\}<\/blockquote>/,
    'the quote scrolls, so it can be reached with the keyboard');
  assert.match(card, /<div className=\{box\.overlay\} dir=\{pageDirection\(\)\} lang=\{language\(\)\}>/,
    "the app's direction and language, not those of the answer around it");
  for (const words of ['Offensive or harmful', 'Wrong or misleading', 'Something else', 'Note (optional)',
    'The answer is marked on your computer. Nothing is sent anywhere else.', 'Take back the report', 'Reported',
    'Thank you. The answer is marked on your computer.', 'The report is taken back.']) assert.ok(card.includes(`t('${words}')`), words);
  assert.match(card, /type="radio"/);
  assert.match(card, /maxLength=\{MAX_REPORT_NOTE\}/);
  assert.match(card, /className=\{`input-field \$\{styles\.note\}`\}/, "the note box looks like the app's other boxes in every theme");
  assert.match(card, /disabled=\{!reason\}/, 'Report waits for a reason');
  assert.match(card, /\{report && <button type="button" className="btn-secondary" onClick=\{\(\) => save\(null\)\}>/);
  assert.match(card, /role="status" aria-live="polite"/);
  // the only call is the engine's own route: nothing goes anywhere else
  assert.deepEqual(card.match(/fetch\(/g), ['fetch(']);
  assert.doesNotMatch(read('utils/answerReport.js'), /https?:\/\//);
});

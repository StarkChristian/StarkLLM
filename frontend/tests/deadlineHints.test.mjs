// Hints before deadlines (src/utils/deadlineHints.js): the sentence, the offer, and what the card hands on.
import test from 'node:test';
import assert from 'node:assert/strict';
import { hintSentence, hintOffer, hintLetter, hintOpen, hintChoice, hintName } from '../src/utils/deadlineHints.js';

const t = (key, p = {}) => key.replace(/\{(\w+)\}/g, (_, k) => String(p[k]));
const hint = {
  key: 'notice_ahead|ws:12:2027-01-31:deadline', kind: 'notice_ahead', stage: 30, deadline_key: 'ws:12:2027-01-31:deadline',
  date: '2027-01-31', days: 30, title: null, sender: 'Telekom', filename: 'vertrag.pdf', action: 'cancel',
  source: { scope: 'ws', document_id: 12, workspace_id: 3, filename: 'vertrag.pdf', page: 2, line: 8 }, text: 'Kündigungsfrist',
};

test('the sentence names the sender, the date and when', () => {
  assert.equal(hintSentence(hint, t, '31 January 2027', 'in 30 days'),
    'The last day to give notice to Telekom is 31 January 2027 (in 30 days).');
  assert.match(hintSentence({ ...hint, kind: 'payment_ahead' }, t, 'D', 'W'), /^A payment to Telekom is due on D/);
  assert.match(hintSentence({ ...hint, kind: 'overdue' }, t, 'D', 'W'), /has passed/);
  assert.equal(hintSentence({ ...hint, kind: 'something_new' }, t, 'D', 'W'), '', 'a kind of a later version shows nothing');
});

test('the name is the title, else the sender, else the file', () => {
  assert.equal(hintName({ ...hint, title: 'Mobilfunk' }), 'Mobilfunk');
  assert.equal(hintName({ ...hint, sender: null }), 'vertrag.pdf');
});

test('the offer is always "can be prepared", and only for a reply letter the hint offers', () => {
  const [line, button] = hintOffer('cancel', t);
  assert.match(line, /can be prepared/);
  assert.equal(button, 'Prepare cancellation letter');
  assert.equal(hintOffer('objection', t)[1], 'Prepare objection letter');
  assert.equal(hintOffer(null, t), null);
  for (const words of [hintOffer('cancel', t), hintOffer('objection', t)].flat()) {
    assert.doesNotMatch(words, /will be sent|has been sent|is cancelled/i);
  }
});

test('the reply dialog and the viewer get the letter of the source', () => {
  assert.deepEqual(hintLetter(hint), { scope: 'ws', id: 12, workspace_id: 3, filename: 'vertrag.pdf', title: null });
  assert.deepEqual(hintOpen(hint), { scope: 'ws', document_id: 12, id: 12, workspace_id: 3, page: 2, text: 'Kündigungsfrist' });
});

test('a choice names the deadline, the kind and the stage', () => {
  assert.deepEqual(hintChoice(hint, 'later'), { deadline_key: 'ws:12:2027-01-31:deadline', kind: 'notice_ahead', stage: 30, state: 'later' });
});

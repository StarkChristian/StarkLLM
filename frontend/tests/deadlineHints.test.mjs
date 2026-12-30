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

test('the hint card can be used without a mouse and with a screen reader', async () => {
  const { readFileSync } = await import('node:fs');
  const card = readFileSync(new URL('../src/components/DeadlineHints.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  // every button of a hint names its letter: the hint sentence is its description
  assert.match(card, /<p className=\{styles\.text\} id=\{about\}>/);
  const list = card.slice(card.indexOf('<ul className={styles.list}'), card.indexOf('</ul>'));
  const buttons = list.match(/<(button|HintButton)\b[\s\S]*?\}>\n/g) || [];  // a tag ends with }> at the end of its line
  assert.ok(buttons.length >= 4, 'prepare, open, not now, not for this letter');
  for (const b of buttons) assert.match(b, /aria-describedby=\{about\}/, b);
  // what a button does is not only in a title, which a keyboard or a finger never shows
  assert.doesNotMatch(card, /\btitle=/);
  assert.match(list, /<HintButton[^]*?name=\{t\('Not now'\)\} text=\{t\('Hide this hint until the date comes closer'\)\}/);
  assert.match(card, /<button className=\{styles\.link\} onClick=\{turnBackOn\} aria-describedby=\{`\$\{uid\}off`\}>/);
  // a real heading the focus can go to when the last card is gone; the focus goes on to the next card
  assert.match(card, /<h2 className=\{styles\.head\}[^>]*ref=\{headRef\} tabIndex=\{-1\}>/);
  assert.match(card, /\(next \|\| headRef\.current\)\?\.focus\(\)/);
  // a status line that is always there says what the action did
  assert.match(card, /<p className=\{styles\.muted\} role="status" aria-live="polite" aria-atomic="true">\{said\}<\/p>/);
  for (const words of ['There are no more hints for this deadline.', 'This hint is hidden until the date comes closer.', 'Hints are on again.']) {
    assert.ok(card.includes(`t('${words}')`), words);
  }
});

test('a deadline with a hint gets no second card among the reminders (one card per deadline)', async () => {
  const { withoutHinted, hintDone } = await import('../src/utils/deadlineHints.js');
  const due = [
    { key: 'ws:12:2027-01-31:deadline' },
    { key: 'ws:13:2027-01-05:deadline:96.00EUR', keys: ['ws:13:2027-01-05:deadline'] },
    { key: 'ws:14:2027-01-09:appointment' },
  ];
  assert.equal(withoutHinted(due, []), due, 'without hints the list stays as it is');
  assert.deepEqual(withoutHinted(due, [hint]).map((d) => d.key), due.slice(1).map((d) => d.key));
  // an older key of the deadline counts as well
  assert.deepEqual(withoutHinted(due, [{ deadline_key: 'ws:13:2027-01-05:deadline' }]).map((d) => d.key),
    ['ws:12:2027-01-31:deadline', 'ws:14:2027-01-09:appointment']);
  assert.deepEqual(withoutHinted(due, null), due);
  assert.deepEqual(hintDone(hint), { key: 'ws:12:2027-01-31:deadline', done: true });
});

test('the Done button of a hint names its letter, explains itself and says what it did', async () => {
  const { readFileSync } = await import('node:fs');
  const card = readFileSync(new URL('../src/components/DeadlineHints.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  assert.match(card, /<HintButton className=\{styles\.button\} onClick=\{\(\) => markDone\(h\)\} aria-describedby=\{about\}\n\s*name=\{t\('Done'\)\} text=\{t\('Mark this deadline done; the letter stays in the inbox'\)\}>/);
  assert.match(card, /const markDone = async \(h\) => \{\n\s*goneAt\(h, t\('The deadline is marked done\.'\)\);/);
});

test('the deadline list finds the key the hints were turned off under, and the call that turns them back on', async () => {
  const { hintsOffKey, hintsBackOn } = await import('../src/utils/deadlineHints.js');
  const d = { key: 'ws:13:2027-01-05:deadline:96.00EUR', keys: ['ws:13:2027-01-05:deadline'] };
  assert.equal(hintsOffKey(d, []), null);
  assert.equal(hintsOffKey(d, null), null);
  assert.equal(hintsOffKey(d, ['ws:13:2027-01-05:deadline']), 'ws:13:2027-01-05:deadline', 'an older key of the deadline');
  assert.equal(hintsOffKey(d, ['ws:13:2027-01-05:deadline:96.00EUR']), d.key);
  assert.equal(hintsOffKey(d, ['ws:14:2027-01-05:deadline']), null, 'another letter');
  assert.deepEqual(hintsBackOn('ws:13:2027-01-05:deadline'), { deadline_key: 'ws:13:2027-01-05:deadline', kind: '*', stage: null, state: 'clear' });
});

test('"Turn them back on" in the deadline list names its letter, keeps the focus in the row and says what it did', async () => {
  const { readFileSync } = await import('node:fs');
  const rows = readFileSync(new URL('../src/components/Deadlines.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  assert.match(rows, /aria-describedby=\{`\$\{uid\}\$\{d\.key\}who \$\{uid\}\$\{d\.key\}off`\}/);
  assert.match(rows, /id=\{`\$\{uid\}\$\{d\.key\}who`\}/);
  assert.match(rows, /onClick=\{\(\) => onOpen\(d\)\} id=\{`\$\{uid\}\$\{d\.key\}open`\}/);
  assert.match(rows, /document\.getElementById\(backFocus\.current\)\?\.focus\(\)/);
  assert.match(rows, /<p className="sr-only" role="status" aria-live="polite" aria-atomic="true">\{said\}<\/p>/);
  assert.match(rows, /setSaid\(t\('Hints are on again\.'\)\)/);
});

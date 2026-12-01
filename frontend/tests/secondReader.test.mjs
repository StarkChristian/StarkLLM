import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { canReadAgain, decisionBody, stateKey, toCheck } from '../src/utils/secondReader.js';

const item = (field, key, status = 'new') => ({ field, key, status, value: key, page: 1, text: key, rule: [] });
const doc = (items, more = {}) => ({ scope: 'ws', id: 7, facts: { letter: true, warnings: [], second: { items } }, ...more });

test('open questions: money and dates first', () => {
  const d = doc([item('references', 'A1'), item('sender', 'x'), item('deadlines', '2027-01-01'), item('amount_due', '5.00 EUR')]);
  assert.deepEqual(toCheck(d).map((i) => i.field), ['amount_due', 'deadlines', 'sender', 'references']);
  assert.equal(d.facts.second.items[0].field, 'references', 'the list of the answer was changed');
});

test('nothing to check in a scam, a replaced letter or a letter of the rules alone', () => {
  const items = [item('amount_due', '5.00 EUR')];
  assert.deepEqual(toCheck(doc(items, { suspicious: true })), []);
  assert.deepEqual(toCheck(doc(items, { replaced: true })), []);
  assert.deepEqual(toCheck({ facts: {} }), []);
  assert.deepEqual(toCheck(null), []);
});

test('a decision names the document, the field and the value', () => {
  assert.deepEqual(decisionBody(doc([]), item('deadlines', '2027-01-01'), false),
    { scope: 'ws', document_id: 7, field: 'deadlines', key: '2027-01-01', correct: false });
});

test('a letter with a warning is never offered to the model', () => {
  assert.equal(canReadAgain(doc([])), true);
  assert.equal(canReadAgain(doc([], { suspicious: true })), false);
  assert.equal(canReadAgain(doc([], { ai_note: true })), false);
  assert.equal(canReadAgain(doc([], { replaced: true })), false);
  assert.equal(canReadAgain({ facts: { letter: false, warnings: [] } }), false);
  assert.equal(canReadAgain({ facts: { letter: true, warnings: ['hidden_text'] } }), false);
});

test('the sentence in Settings', () => {
  assert.equal(stateKey({ mode: 'off', model: 'm' }), 'off');
  assert.equal(stateKey({ mode: 'auto', model: null, reason: 'small' }), 'no_model_small');
  assert.equal(stateKey({ mode: 'auto', model: null, reason: 'something new' }), 'no_model_none');
  assert.equal(stateKey({ mode: 'auto', model: 'm', state: 'slow' }), 'slow');
  assert.equal(stateKey({ mode: 'auto', model: 'm', state: 'idle' }), 'reading_with');
  const settings = readFileSync(new URL('../src/components/SecondReaderSettings.jsx', import.meta.url), 'utf8');
  for (const key of ['off', 'no_model_none', 'no_model_small', 'no_model_slow', 'no_model_memory', 'slow', 'budget', 'reading_with']) {
    assert.match(settings, new RegExp(`\\b${key}:`), `no sentence for ${key}`);
  }
});

test('a value of the second reader is marked in the inbox and is nowhere a deadline by itself', () => {
  const inbox = readFileSync(new URL('../src/components/Inbox.jsx', import.meta.url), 'utf8');
  assert.match(inbox, /<SecondReader doc=\{doc\}/);
  assert.match(inbox, /<CheckMark value=\{f\.sender\} \/>/);
  const deadlines = readFileSync(new URL('../src/components/Deadlines.jsx', import.meta.url), 'utf8');
  assert.match(deadlines, /\(!d\.check \|\| d\.reminders\.length > 0\)/, 'reminders are offered for a date to check');
  assert.match(deadlines, /disabled=\{d\.check\}/, 'the calendar is offered for a date to check');
});

test('every language says "Please check" in its own words', () => {
  const dir = new URL('../src/i18n/', import.meta.url);
  const said = readdirSync(dir).filter((f) => f.endsWith('.json')).map((f) => JSON.parse(readFileSync(new URL(f, dir), 'utf8'))['Please check']);
  assert.equal(said.length, 9);
  assert.equal(new Set(said).size, 9);
  assert.equal(JSON.parse(readFileSync(new URL('fa.json', dir), 'utf8'))['Please check'], '\u0644\u0637\u0641\u0627\u064b \u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f');
});

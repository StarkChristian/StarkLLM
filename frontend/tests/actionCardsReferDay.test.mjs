// Action cards: a referral card (for example "if you think the dismissal is wrong") shows the court day under a
// neutral name ("last day for a claim, if you want to make one"), never under "Do it by", which would read like advice
// to go to court.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const CARDS = read('../src/components/ActionCards.jsx');
const TEXTS = JSON.parse(read('../../backend/app/services/action_cards/texts.json'));

test('a referral card names the court day neutrally, also on the last day', () => {
  const card = CARDS.slice(CARDS.indexOf('function Card('));
  assert.match(card, /const refer = card\.mode === 'refer';/);
  assert.match(card, /<DateLine label=\{labels\[card\.due_label\] \|\| \(refer \? labels\.refer_due : labels\.do_by\)\} iso=\{d\.due\} \/>/);
  assert.match(card, /\(refer \? labels\.refer_due_today : labels\.due_today\)/);
});

test('the neutral names exist in all fourteen languages', () => {
  assert.equal(Object.keys(TEXTS).length, 14);
  for (const [lang, t] of Object.entries(TEXTS)) {
    assert.ok(t.refer_due && t.refer_due_today, lang);
  }
});

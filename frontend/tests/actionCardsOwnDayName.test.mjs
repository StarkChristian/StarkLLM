// Action cards: an objection card names its day "last day for an objection (if you want to make one)" and the rent
// card "time to decide until", never "Do it by". The rent card asks for the day the letter arrived, because the two
// months run from then.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const CARDS = read('../src/components/ActionCards.jsx');
const TEXTS = JSON.parse(read('../../backend/app/services/action_cards/texts.json'));
const card = (id) => JSON.parse(read(`../../backend/app/services/action_cards/cards/${id}.json`));

test('a card with its own name for the day uses it, also on the last day', () => {
  const view = CARDS.slice(CARDS.indexOf('function Card('));
  assert.match(view, /labels\[card\.due_label\] \|\|/);
  assert.match(view, /labels\[`\$\{card\.due_label\}_today`\] \|\|/);
});

test('the rent card asks for the day the letter arrived', () => {
  assert.match(CARDS, /const ASKS_RECEIVED = new Set\(\[[^\]]*'two_months'[^\]]*\]\);/);
});

test('every own day name exists with its last-day line in all fourteen languages', () => {
  for (const id of ['de.ao.objection', 'de.sgg.objection', 'de.bgb.rent_increase']) {
    const label = card(id).due_label;
    for (const [lang, t] of Object.entries(TEXTS)) {
      assert.ok(t[label] && t[`${label}_today`], `${id} ${lang}`);
    }
  }
});

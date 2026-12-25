// Action cards: the withdrawal card's date box asks for the day the goods arrived (card.asks), with its own hint and
// label from the engine, in every language; other cards keep asking for the day the letter arrived.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const CARDS = read('../src/components/ActionCards.jsx');
const TEXTS = JSON.parse(read('../../backend/app/services/action_cards/texts.json'));

test('the date box sends the day the card asks for, with that day\'s hint', () => {
  assert.match(CARDS, /const name = card\.missing \|\| card\.asks \|\| 'received';/);
  assert.match(CARDS, /labels\[`\$\{name\}_hint`\] \|\| labels\.received_hint/);
  assert.match(CARDS, /labels\[`input_\$\{name\}`\]/);
});

test('the goods day has a hint and a label in all eleven languages', () => {
  assert.equal(Object.keys(TEXTS).length, 11);
  for (const [lang, t] of Object.entries(TEXTS)) {
    for (const key of ['goods_hint', 'input_goods', 'basis_fourteen_days_goods']) {
      assert.ok(t[key] && t[key].trim(), `${lang}.${key}`);
    }
  }
});

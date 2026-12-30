// Action cards: the withdrawal card's date box asks for the day the goods arrived and the day the contract was made
// (card.asks), with its own hint and labels from the engine, in every language; other cards keep asking for the day the
// letter arrived. Only the days filled in are sent.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const CARDS = read('../src/components/ActionCards.jsx');
const TEXTS = JSON.parse(read('../../backend/app/services/action_cards/texts.json'));

test('the date box has one field per day the card asks for and sends only the filled ones', () => {
  assert.match(CARDS, /const names = card\.missing \? \[card\.missing\] : \(card\.asks \|\| \['received'\]\);/);
  assert.match(CARDS, /names\.map\(\(name\) => \(/);
  assert.match(CARDS, /labels\[`\$\{names\[0\]\}_hint`\] \|\| labels\.received_hint/);
  assert.match(CARDS, /labels\[`input_\$\{name\}`\]/);
  assert.match(CARDS, /Object\.entries\(values\)\.filter\(\(\[, v\]\) => v\)/);
});

test('the goods and contract days have a hint and labels in all fourteen languages', () => {
  assert.equal(Object.keys(TEXTS).length, 14);
  for (const [lang, t] of Object.entries(TEXTS)) {
    for (const key of ['goods_hint', 'input_goods', 'basis_fourteen_days_goods', 'input_contract', 'basis_fourteen_days_contract']) {
      assert.ok(t[key] && t[key].trim(), `${lang}.${key}`);
    }
  }
});

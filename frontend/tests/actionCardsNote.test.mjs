// Action cards: when the letter says there is no right of withdrawal, the engine sends a neutral note (mode "note")
// instead of the withdrawal card. The view shows it as one line with where to check it: no date, no draft.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const CARDS = read('../src/components/ActionCards.jsx');
const NOTE = JSON.parse(read('../../backend/app/services/action_cards/cards/note.de.no_withdrawal.json'));

test('a note is shown as a note, without date or draft', () => {
  assert.match(CARDS, /if \(card\.mode === 'note'\) return <Note card=\{card\} labels=\{labels\} \/>;/);
  const note = CARDS.slice(CARDS.indexOf('function Note('), CARDS.indexOf('function Card('));
  assert.ok(note.includes('card.do') && note.includes('card.refer_to') && note.includes('card.sources'));
  assert.ok(!note.includes('deadline') && !note.includes('Draft') && !note.includes('MissingDate'));
});

test('the note has its line in all fourteen languages', () => {
  assert.equal(NOTE.mode, 'note');
  assert.equal(Object.keys(NOTE.texts).length, 14);
  for (const [lang, t] of Object.entries(NOTE.texts)) {
    for (const key of ['title', 'do', 'why']) assert.ok(t[key] && t[key].trim(), `${lang}.${key}`);
    assert.ok(t.do.includes('Widerrufsbelehrung') || lang === 'de' || t.do.includes('AGB'), lang);
  }
});

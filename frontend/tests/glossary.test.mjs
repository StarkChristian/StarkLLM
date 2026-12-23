// My words (utils/glossary.js; engine: services/glossary.py): a loaded file gives its pairs or nothing, the card asks
// with the word and the translation (and what it replaces), a refused pair is told in plain words.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pairsFromFile, filterPairs, rejectionText, offerQuestion, importText, glossaryOfferAnswered, rememberGlossaryOffer } from '../src/utils/glossary.js';
import { SETTINGS_PAGES, placeOf } from '../src/utils/settingsPages.js';
import { settingById } from '../src/utils/settingsRegister.js';

const t = (s, v = {}) => s.replace(/\{(\w+)\}/g, (_, k) => String(v[k]));

test('a file gives its pairs: an export, a plain list, nothing else', () => {
  const pair = { source: 'Nebenkosten', target: 'service charges' };
  assert.deepEqual(pairsFromFile(JSON.stringify({ format: 'starkllm-glossary', version: 1, pairs: [pair, { source: 1 }] })), [pair]);
  assert.deepEqual(pairsFromFile(JSON.stringify([{ ...pair, id: 'x' }])), [pair]);
  for (const bad of ['', 'not json', '{}', '[]', '{"pairs": [{"source": "a"}]}']) assert.equal(pairsFromFile(bad), null, bad);
});

test('the search finds a word or its translation in any case', () => {
  const pairs = [{ source: 'Nebenkosten', target: 'service charges' }, { source: 'Kaltmiete', target: 'basic rent' }];
  assert.deepEqual(filterPairs(pairs, 'RENT').map((p) => p.source), ['Kaltmiete']);
  assert.equal(filterPairs(pairs, ' ').length, 2);
});

test('the card names the pair and what it replaces', () => {
  assert.equal(offerQuestion({ source: 'Nebenkosten', target: 'service charges', known: null }, t), 'Always translate “Nebenkosten” as “service charges”?');
  assert.equal(offerQuestion({ source: 'Nebenkosten', target: 'service charges', known: 'extra costs' }, t),
    'Always translate “Nebenkosten” as “service charges”? Until now: “extra costs”.');
});

test('every refusal of the engine has its own sentence', () => {
  const texts = ['empty', 'too_long', 'same', 'addresses_ai', 'full', 'other'].map((c) => rejectionText(c, t));
  assert.equal(new Set(texts).size, texts.length);
  assert.match(texts[1], /80/);
  assert.equal(importText({ added: 2, updated: 1, skipped: 0 }, t), 'Loaded: 2 new, 1 changed, 0 skipped.');
});

test('an answered card does not come back for the same message', () => {
  const data = {};
  const store = { getItem: (k) => data[k] ?? null, setItem: (k, v) => { data[k] = v; } };
  assert.equal(glossaryOfferAnswered('Always translate X as Y', store), false);
  rememberGlossaryOffer(' Always translate X as Y ', store);
  assert.equal(glossaryOfferAnswered('Always translate X as Y', store), true);
});

test('My words is a panel of the page Answers, and the chat shows its card', () => {
  assert.deepEqual(placeOf(SETTINGS_PAGES, 'glossary'), { page: 'answers', panel: 'glossary' });
  assert.equal(settingById('glossary').page, 'answers');
  const src = (f) => readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8');
  assert.match(src('Settings.jsx'), /shown === 'glossary' && <GlossaryPanel/);
  assert.match(src('ChatArea.jsx'), /<GlossaryOffer token=\{token\} question=/);
});

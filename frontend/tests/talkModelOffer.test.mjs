// Talk says, before the first turn, what dictation says before its first recording: the speech model in use makes many
// mistakes in a language of the user (Persian, Arabic, Hindi with "base"), with the better model one click away. The
// download is only the user's choice.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { beforeTalk, beforeDictation, declineOffer, poorKey } from '../src/utils/dictation.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const memory = () => {
  const items = {};
  return { getItem: (k) => items[k] ?? null, setItem: (k, v) => { items[k] = String(v); } };
};
const persian = {
  using: 'base', poor: 'fa',
  offers: [{ model: 'small', size_mb: 486, slower: false, poor: 'fa' }],
  choices: [{ model: 'base', size_mb: 148, here: true }],
};

test('Talk offers the better model when the one in use makes many mistakes in a language of the user', () => {
  const store = memory();
  assert.deepEqual(beforeTalk(persian, store), { ...persian.offers[0], before: { using: 'base', language: 'fa' } });
  assert.deepEqual(beforeTalk({ ...persian, poor: 'hi' }, store).before, { using: 'base', language: 'hi' });
});

test('Talk says nothing when the model is good at the language, nothing better can be fetched or the engine is silent', () => {
  const store = memory();
  assert.equal(beforeTalk({ ...persian, poor: null }, store), null);
  assert.equal(beforeTalk({ ...persian, offers: [] }, store), null);
  assert.equal(beforeTalk(null, store), null);
  // the first fetch of the standard model is the microphone's business, as for a dictation: no offer in Talk
  const none = { using: 'base', poor: null, offers: [], choices: [{ model: 'base', size_mb: 148, here: false }] };
  assert.ok(beforeDictation(none, store));
  assert.equal(beforeTalk(none, store), null);
});

test('a "no", in Talk or beside the message box, is kept for that model and language', () => {
  const store = memory();
  declineOffer(poorKey({ using: 'base', language: 'fa' }), store);
  assert.equal(beforeTalk(persian, store), null);
  assert.ok(beforeTalk({ ...persian, poor: 'hi' }, store), 'another language is still said');
  assert.equal(beforeDictation(persian, store)?.before, undefined, 'and dictation does not ask again either');
});

test('the Talk panel asks when it opens, with the dictation texts, and fetches only on "Fetch it"', () => {
  const hook = read('../src/hooks/useSpeechModelOffer.js');
  const talk = read('../src/hooks/useTalkMode.js');
  const panel = read('../src/components/TalkPanel.jsx');
  assert.match(talk, /const opened = \(\) => \{\s*lookTools\(\);\s*modelOffer\.look\(\);/);
  // looking never fetches a model; the only download is in answer(true)
  const look = hook.slice(hook.indexOf('const look'), hook.indexOf('const answer'));
  assert.doesNotMatch(look, /model\/download/);
  const answer = hook.slice(hook.indexOf('const answer'), hook.indexOf('// how far'));
  assert.ok(answer.indexOf('if (!accept)') < answer.indexOf('/api/v1/voice/model/download'));
  assert.match(panel, /<ModelOfferText offer=\{modelOffer\.offer\} \/>/);
  assert.match(panel, /modelOffer\.answer\(true\)\}>\{t\('Fetch it'\)\}/);
  assert.match(panel, /modelOffer\.answer\(false\)\}>\{t\('No, thanks'\)\}/);
  assert.match(panel, /modelOffer\?\.offer && step === 'idle'/);
  // the same words as beside the message box
  assert.match(read('../src/components/DictationNotes.jsx'), /<ModelOfferText offer=\{offer\} \/>/);
  assert.match(read('../src/components/ModelOfferText.jsx'), /With the current speech model, StarkLLM makes many mistakes in \{language\}\./);
});

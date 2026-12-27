// Settings > Answers: answer language, "call me", the limits of the free texts and the card "Keep this for all chats?"
// (utils/answerPersona.js; engine: backend/app/services/answer_persona.py).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  ANSWER_LANGUAGES, CALL_ME_LIMIT, TEXT_LIMIT, counterText, languageNameIn, offerAnswered, offerBody, offerText,
  personaSummary, rememberOfferAnswered,
} from '../src/utils/answerPersona.js';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const t = (text, values = {}) => text.replace(/\{(\w+)\}/g, (_, k) => String(values[k]));

test('the row says what is set instead of only "Filled in"', () => {
  assert.equal(personaSummary({ answer_language: 'fa', call_me: 'Hossein Agha' }, t, 'en'), 'Answers in Persian · Calls you Hossein Agha');
  assert.equal(personaSummary({ answer_language: 'fa', call_me: 'Hossein Agha' }, t, 'de'), 'Answers in Persisch · Calls you Hossein Agha');
  assert.equal(personaSummary({ call_me: 'Anna' }, t, 'en'), 'Calls you Anna');
  assert.equal(personaSummary({ custom_instructions: 'short' }, t, 'en'), 'Filled in');
  assert.equal(personaSummary({ answer_language: null }, t, 'en'), 'Empty');
  assert.equal(personaSummary(null, t, 'en'), '');
});

test('the counter and the limits', () => {
  assert.equal(counterText('abc', TEXT_LIMIT, t), '3 of 1500 characters');
  assert.equal(counterText(null, TEXT_LIMIT, t), '0 of 1500 characters');
  assert.equal(TEXT_LIMIT, 1500);
  assert.equal(CALL_ME_LIMIT, 60);
  assert.deepEqual([...ANSWER_LANGUAGES].sort(), ['ar', 'de', 'en', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh']);
  assert.equal(languageNameIn('fa', 'fr'), 'persan');
});

test('the card asks per offer and "Yes" saves only that value', () => {
  assert.equal(offerText({ kind: 'answer_language', value: 'fa' }, t, 'en'), 'Always answer you in Persian?');
  assert.equal(offerText({ kind: 'call_me', value: 'Hossein Agha' }, t, 'en'), 'Always call you “Hossein Agha”?');
  assert.deepEqual(offerBody({ kind: 'answer_language', value: 'fa' }), { answer_language: 'fa' });
  assert.deepEqual(offerBody({ kind: 'call_me', value: 'Anna' }), { call_me: 'Anna' });
});

test('an answered card does not come back for the same message', () => {
  const box = {}; const store = { getItem: (k) => box[k] ?? null, setItem: (k, v) => { box[k] = v; } };
  assert.equal(offerAnswered('call me Anna', store), false);
  rememberOfferAnswered(' call me Anna ', store);
  assert.equal(offerAnswered('call me Anna', store), true);
  assert.equal(offerAnswered('call me Bob', store), false);
  for (let i = 0; i < 30; i += 1) rememberOfferAnswered(`m${i}`, store);
  assert.equal(JSON.parse(box.starkllm_rule_offers_answered).length, 20);
  assert.equal(offerAnswered('x', { getItem: () => { throw new Error('off'); } }), false);
});

test('the card is wired under the newest answer and saves nothing by itself', () => {
  const chat = read('components/ChatArea.jsx');
  assert.match(chat, /i === messages\.length - 1 && i > 0 && !isGenerating && msg\.role === 'assistant'[^\n]*\n\s*&& <AnswerOffers token=\{token\} question=\{messages\[i - 1\]\.content\} answer=\{msg\.content\} \/>/);
  assert.match(read('components/AnswerOffers.jsx'), /<KeepRuleOffer token=\{token\} question=\{question\} \/>/);
  const card = read('components/KeepRuleOffer.jsx');
  assert.match(card, /fetch\('\/api\/v1\/auth\/rule-offer', \{ method: 'POST'/);
  const put = card.indexOf("'/api/v1/auth/instructions'");
  assert.ok(put > card.indexOf('const keep = async'), 'the setting is written only in "Yes"');
  assert.equal(card.split('/api/v1/auth/instructions').length, 2);
});

test('the settings panel has the new fields, the limits and everyday examples', () => {
  const panel = read('components/SettingsInstructions.jsx');
  assert.equal(panel.split('maxLength={TEXT_LIMIT}').length, 3);
  assert.equal(panel.split('counterText(').length, 3);
  assert.match(panel, /maxLength=\{CALL_ME_LIMIT\}/);
  assert.match(panel, /answer_language: answerLanguage, call_me: callMe/);
  assert.doesNotMatch(panel, /frontend developer|bullet points/);
  assert.match(read('components/SettingsAnswers.jsx'), /state=\{me && personaSummary\(me, t, language\(\)\)\}/);
});

test('saving the texts shows the short saved note until something is changed', () => {
  const panel = read('components/SettingsInstructions.jsx');
  assert.match(panel, /useEffect\(\(\) => \{ if \(state === 'saved'\) setSavedValues\(values\); \}/);
  assert.match(panel, /const showSavedNote = savedValues === values/);
  assert.match(panel, /\{showSavedNote && <p [^>]*role="status">[^]*?t\('Saved'\)/);
  assert.ok(JSON.parse(read('i18n/fa.json'))['Saved']);
});

test('every new text is translated into the nine other languages', () => {
  const texts = ['Answer language', 'The language of my question', 'Call me', '{count} of {max} characters', 'Answers in {language}',
    'Calls you {name}', 'Always answer you in {language}?', 'Always call you “{name}”?', 'Keep this for all chats?',
    'Yes, for all chats', 'Saved. You can change it in Settings > Answers and AI model.',
    'For example: I live in Munich and have two children. I work part-time in a bakery.',
    'For example: Please answer briefly and in simple words. Explain official letters step by step.'];
  for (const code of ['de', 'zh', 'ar', 'fa', 'es', 'fr', 'it', 'tr', 'ja']) {
    const dict = JSON.parse(read(`i18n/${code}.json`));
    for (const text of texts) {
      assert.ok(dict[text], `${code}: ${text}`);
      for (const p of text.match(/\{\w+\}/g) || []) assert.ok(dict[text].includes(p), `${code}: ${p} in ${text}`);
    }
  }
});

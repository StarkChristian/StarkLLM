// Dictation in the message box: the record button cannot start twice, can be cancelled, ends by itself; the file is
// named as what it is; every way it can fail has its own words; the dictated text is put in, replaced and counted.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { MAX_RECORDING_SECONDS, nextStep, recordingFile, microphoneProblem, outcome, languageLabel, addDictated,
  replaceDictated, keptIn, offersOtherLanguage, workingText, offerDeclined, declineOffer, beforeDictation, poorKey } from '../src/utils/dictation.js';
import { createDrafts, draftKey } from '../src/utils/drafts.js';

const INPUT = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8')
  + fs.readFileSync(new URL('../src/hooks/useDictation.js', import.meta.url), 'utf8');
const PANEL = fs.readFileSync(new URL('../src/components/DictationLanguages.jsx', import.meta.url), 'utf8');

test('a double click starts one recording, and a click while the text is written does nothing', () => {
  let [step, action] = nextStep('idle', 'click');
  assert.deepEqual([step, action], ['starting', 'start']);
  assert.deepEqual(nextStep('starting', 'click'), ['starting', null]);
  [step] = nextStep('starting', 'ready');
  assert.deepEqual(nextStep(step, 'click'), ['writing', 'stop']);
  assert.deepEqual(nextStep('writing', 'click'), ['writing', null]);
  assert.deepEqual(nextStep('writing', 'done'), ['idle', null]);
});

test('a recording can be thrown away at every step, and a failed start returns to the beginning', () => {
  assert.deepEqual(nextStep('starting', 'cancel'), ['idle', 'discard']);
  assert.deepEqual(nextStep('recording', 'cancel'), ['idle', 'discard']);
  assert.deepEqual(nextStep('writing', 'cancel'), ['idle', 'abort']);
  assert.deepEqual(nextStep('starting', 'failed'), ['idle', null]);
  assert.deepEqual(nextStep('idle', 'cancel'), ['idle', null]);
});

test('a very long recording ends by itself', () => {
  assert.ok(MAX_RECORDING_SECONDS >= 60 && MAX_RECORDING_SECONDS <= 600);
  assert.deepEqual(nextStep('recording', 'limit'), ['writing', 'stop']);
  assert.match(INPUT, /MAX_RECORDING_SECONDS/);
});

test('the file is named as what the recorder made', () => {
  assert.deepEqual(recordingFile('audio/webm;codecs=opus'), { type: 'audio/webm', name: 'recording.webm' });
  assert.deepEqual(recordingFile('audio/ogg; codecs=opus'), { type: 'audio/ogg', name: 'recording.ogg' });
  assert.deepEqual(recordingFile('audio/mp4'), { type: 'audio/mp4', name: 'recording.m4a' });
  assert.deepEqual(recordingFile(''), { type: 'application/octet-stream', name: 'recording' });
  assert.doesNotMatch(INPUT, /type: 'audio\/webm'/);
});

test('a missing microphone is not called "access denied"', () => {
  assert.equal(microphoneProblem({ name: 'NotFoundError' }), 'none');
  assert.equal(microphoneProblem({ name: 'NotAllowedError' }), 'denied');
  assert.equal(microphoneProblem({ name: 'NotReadableError' }), 'busy');
  assert.equal(microphoneProblem(new TypeError('x')), 'unsupported');
  assert.equal(microphoneProblem(undefined), 'unsupported');
});

test('no text is said, each reason in its own words', () => {
  assert.equal(outcome(200, { text: 'Guten Tag' }), 'ok');
  assert.equal(outcome(200, { text: '' }), 'no_speech');                       // an engine from before: empty text
  assert.equal(outcome(200, { text: '  ', empty: true, reason: 'no_speech' }), 'no_speech');
  assert.equal(outcome(200, { text: '', empty: true, reason: 'unclear' }), 'unclear');
  assert.equal(outcome(413, { detail: 'too_large' }), 'too_large');
  assert.equal(outcome(413, null), 'too_large');
  assert.equal(outcome(422, { detail: 'unreadable' }), 'unreadable');
  assert.equal(outcome(503, { detail: 'no_model' }), 'no_model');
  assert.equal(outcome(410, { detail: 'gone' }), 'gone');
  assert.equal(outcome(500, { detail: 'Traceback ...' }), 'failed');
  assert.equal(outcome(500, { detail: [{ msg: 'x' }] }), 'failed');
  for (const reason of ['no_speech', 'unclear', 'too_large', 'unreadable', 'no_model', 'gone', 'failed']) {
    assert.match(INPUT, new RegExp(`\\b${reason}: `), reason);
  }
  assert.doesNotMatch(INPUT, /error\.message\)/);                              // no raw error text in a toast
});

test('language names in the language of the app', () => {
  assert.equal(languageLabel('fa', 'en'), 'Persian');
  assert.equal(languageLabel('fa', 'de'), 'Persisch');
  assert.equal(languageLabel('', 'de'), '');
});

test('the dictated text joins the message, and written again it takes the place of the first try', () => {
  assert.equal(addDictated('', ' Hallo '), 'Hallo');
  assert.equal(addDictated('Frage:', 'Hallo'), 'Frage: Hallo');
  assert.equal(addDictated('Frage:\n', 'Hallo'), 'Frage:\nHallo');
  assert.equal(addDictated('Frage', '  '), 'Frage');
  assert.equal(replaceDictated('Frage: salam chetori', 'salam chetori', 'guten Tag'), 'Frage: guten Tag');
  assert.equal(replaceDictated('a b a b', 'a b', 'c'), 'a b c');
  assert.equal(replaceDictated('typed something else', 'salam', 'guten Tag'), 'typed something else guten Tag');
});

test('a language counts as used only when the dictated text was really sent', () => {
  assert.equal(keptIn('Wann ist die Rechnung fällig?', 'Wann ist die Rechnung fällig?'), true);
  assert.equal(keptIn('Wann ist die Rechnung vom Amt fällig', 'wann ist die Rechnung fällig'), true);
  assert.equal(keptIn('etwas ganz anderes', 'Wann ist die Rechnung fällig?'), false);
  assert.equal(keptIn('', 'Hallo'), false);
  assert.equal(keptIn('Hallo', ''), false);
});

test('"Change to" is offered whenever it could have been another language, until it is settled', () => {
  assert.equal(offersOtherLanguage({ id: 'a', language: 'fa', uncertain: true, alternatives: ['de'] }), true);
  assert.equal(offersOtherLanguage({ id: 'a', language: 'tr', outside: true, alternatives: ['de'] }), true);
  assert.equal(offersOtherLanguage({ id: 'a', language: 'de', uncertain: false, alternatives: ['fa'] }), true);
  assert.equal(offersOtherLanguage({ id: 'a', language: 'de', settled: true, alternatives: ['fa'] }), false);
  assert.equal(offersOtherLanguage({ id: 'a', language: 'de', uncertain: true, alternatives: [] }), false);
  assert.equal(offersOtherLanguage({ text: 'old engine' }), false);
});

test('the message box: language list sent, microphone released, focus back, engine told when sent', () => {
  assert.match(INPUT, /formData\.append\('languages', 'auto'\)/);
  assert.match(INPUT, /formData\.append\('ui_language', language\(\)\)/);
  assert.match(INPUT, /\/api\/v1\/voice\/again/);
  assert.match(INPUT, /\/api\/v1\/voice\/done/);
  // leaving the chat while recording: the microphone is released and nothing is sent
  assert.match(INPUT, /useEffect\(\(\) => \(\) => \{[^}]*discardRecording\(\)/s);
  assert.match(INPUT, /getTracks\(\)\.forEach/);
  assert.match(INPUT, /textareaRef\.current\?\.focus\(\)/);
  assert.match(INPUT, /t\('Cancel recording'\)/);
});

test('which languages do you speak: before the first recording, ticked already, once, can be skipped', () => {
  const press = INPUT.slice(INPUT.indexOf('const toggleRecording'), INPUT.indexOf('const record ='));
  assert.match(press, /if \(now\?\.ask\) \{ setQuestion\([^;]*; return; \}/);
  assert.ok(press.indexOf('now?.ask') < press.indexOf('found?.before') && press.indexOf('now?.ask') < press.indexOf('record();'));
  const answer = INPUT.slice(INPUT.indexOf('const answerQuestion'), INPUT.indexOf('const answerOffer'));
  assert.match(answer, /questionRef\.current = true;/);
  assert.match(answer, /languages \? \{ languages \} : \{ asked: true \}/);
  assert.match(answer, /toggleRecording\(\);/);                  // the dictation goes on by itself
  const box = fs.readFileSync(new URL('../src/components/LanguageQuestion.jsx', import.meta.url), 'utf8');
  assert.match(box, /useState\(question\.languages\)/);
  assert.match(box, /onAnswer\(null\)/);
  const texts = [...(box + PANEL).matchAll(/\bt\('([^']*)'/g)].map((m) => m[1]);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const known = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const text of texts) assert.ok(known[text], `${lang}: ${text}`);
  }
});

test('a dictation belongs to the chat it was spoken in', () => {
  assert.match(INPUT, /dictation\?\.chat === chat \? dictation : null/);          // "Change to" only there
  assert.match(INPUT, /said\.chat !== chat\) return;/);                            // sending in another chat says nothing about it
  assert.match(INPUT, /keptIn\(before\.textNow\(\), before\.text\)/);
  assert.match(INPUT, /dictationSent\(written\)/);
});

test('another chat is opened while the text is written down: it stands in the box of the chat it was spoken in', () => {
  // the setter of a chat, as hooks/useDraft.js makes it; the recording keeps the one of the chat it began in
  const kept = createDrafts();
  const setterOf = (chat) => { const key = draftKey(1, chat); return (next) => kept.setText(key, next); };
  kept.setText(draftKey(1, 7), 'Hallo.');
  const spokenIn = setterOf(7);
  kept.setText(draftKey(1, 8), 'Anderer Chat');
  spokenIn((before) => addDictated(before, 'Wie hoch ist die Rechnung?'));
  assert.equal(kept.get(draftKey(1, 7)).text, 'Hallo. Wie hoch ist die Rechnung?');
  assert.equal(kept.get(draftKey(1, 8)).text, 'Anderer Chat');
  const hook = fs.readFileSync(new URL('../src/hooks/useDraft.js', import.meta.url), 'utf8');
  assert.match(hook, /const setText = useCallback\(\(next\) => drafts\.setText\(key, next\), \[key\]\);/);
  assert.match(INPUT, /setText\(prev => addDictated\(prev, body\.text\)\)/);
});

test('the language question stands out: a frame in the accent colour and the text size of the page', () => {
  const css = fs.readFileSync(new URL('../src/components/InputBar.module.css', import.meta.url), 'utf8');
  const rule = css.slice(css.indexOf('.languageQuestion {'), css.indexOf('}', css.indexOf('.languageQuestion {')));
  assert.match(rule, /border: 2px solid var\(--accent-bright/);
  assert.match(rule, /font-size: 1rem/);
  const box = fs.readFileSync(new URL('../src/components/LanguageQuestion.jsx', import.meta.url), 'utf8');
  assert.match(box, /className=\{styles\.languageQuestion\} role="group"/);
  assert.match(box, /className=\{styles\.languageSave\}/);
});

test('the settings page shows, changes and forgets the languages and says what is stored', () => {
  assert.match(PANEL, /call\('PUT', 'languages'/);
  assert.match(PANEL, /call\('DELETE', 'languages'/);
  assert.match(PANEL, /languages\/proposal/);
  assert.match(PANEL, /never sound or text/);
});

test('the microphone button: the speech model is loaded at once, the workspace is named, the progress is asked', () => {
  // the first thing after the click, before the microphone opens: the model loads while the user speaks
  assert.match(INPUT, /discardedRef\.current = false;\s+prepare\(\);/);
  assert.match(INPUT, /fetch\(`\/api\/v1\/voice\/prepare\?ui_language=\$\{encodeURIComponent\(language\(\)\)\}`, \{ method: 'POST'/);
  assert.match(INPUT, /formData\.append\('workspace_id'/);
  assert.match(INPUT, /\/api\/v1\/voice\/progress/);
});

test('the standard speech model can be fetched before the first dictation, after a click', () => {
  const box = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(box, /onPointerEnter=\{lookForModel\} onFocus=\{lookForModel\} onClick=\{toggleRecording\}/);
  const look = INPUT.slice(INPUT.indexOf('const lookForModel'), INPUT.indexOf('const answerOffer'));
  assert.match(look, /beforeDictation\(now\?\.models\)/);
  const empty = { getItem: () => null, setItem: () => {} };
  const models = { using: 'base', poor: null, offers: [{ model: 'small', size_mb: 486 }], choices: [{ model: 'base', size_mb: 148, here: false }] };
  assert.deepEqual(beforeDictation(models, empty), { model: 'base', size_mb: 148 });
  assert.equal(beforeDictation({ ...models, choices: [{ model: 'base', size_mb: 148, here: true }] }, empty), null);
  assert.equal(beforeDictation(null, empty), null);
  assert.doesNotMatch(look, /POST|download/);
});

test('what is shown while the engine works says what it really does', () => {
  const download = { model: 'base', state: 'running', received_mb: 60, size_mb: 148 };
  assert.deepEqual(workingText({ download, dictation: { stage: 'loading', done: 0, seconds: 5 } }),
    ['The speech model is being fetched once: {done} of {size} MB', { done: 60, size: 148 }]);
  assert.equal(workingText({ download: { ...download, state: 'done' }, dictation: { stage: 'loading' } })[0], 'The speech model is starting\u2026');
  assert.deepEqual(workingText({ dictation: { stage: 'writing', done: 31.4, seconds: 90 } }), ['Writing down: {done} of {seconds} seconds', { done: 31, seconds: 90 }]);
  assert.equal(workingText({ dictation: { stage: 'writing', done: 2, seconds: 5 } })[0], 'Writing down what you said\u2026');   // too short to count
  assert.equal(workingText(null)[0], 'Writing down what you said\u2026');
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const texts = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const p of [{ download }, { dictation: { stage: 'loading' } }, { dictation: { done: 1, seconds: 30 } }, null]) assert.ok(texts[workingText(p)[0]], lang);
  }
});

test('a larger speech model: offered with its size, fetched only after a click, a no is remembered', () => {
  const kept = new Map();
  const store = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v) };
  assert.equal(offerDeclined('small', store), false);
  declineOffer('small', store);
  assert.equal(offerDeclined('small', store), true);
  assert.equal(offerDeclined('large', store), false);
  // the words of the offer are shared with Talk (ModelOfferText.jsx)
  const notes = ['DictationNotes', 'ModelOfferText'].map((f) => fs.readFileSync(new URL(`../src/components/${f}.jsx`, import.meta.url), 'utf8')).join('\n');
  assert.match(notes, /\{size\} MB\) and works without the internet/);
  assert.match(notes, /answerOffer\(true\)\}>\{t\('Fetch it'\)\}/);
  for (const source of [INPUT, PANEL]) assert.equal((source.match(/voice\/model\/download/g) || []).length, 1);
});

test('a language the speech model is poor at: said before the first dictation, a no is kept per model', () => {
  const kept = new Map();
  const store = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v) };
  const large = { model: 'large', size_mb: 1620, slower: true, poor: null };
  const small = { model: 'small', size_mb: 486, slower: false, poor: 'fa' };
  const models = { using: 'base', poor: 'fa', offers: [large, small], choices: [{ model: 'base', size_mb: 148, here: false }] };
  const first = beforeDictation(models, store);
  assert.deepEqual(first, { ...large, before: { using: 'base', language: 'fa' } });
  declineOffer(poorKey(first.before), store);
  declineOffer('large', store);
  assert.equal(beforeDictation(models, store).before, undefined);           // told once
  assert.ok(beforeDictation({ ...models, poor: 'ar' }, store).before);      // another language is told
  assert.equal(beforeDictation({ ...models, poor: 'ar' }, store).model, 'small');
  // the press of the microphone waits for the answer of the user, and "Dictate anyway" starts
  const press = INPUT.slice(INPUT.indexOf('const toggleRecording'), INPUT.indexOf('const record ='));
  assert.match(press, /found\?\.before && !offerDeclined\(poorKey\(found\.before\)\)\) \{ setOffer\(found\); return; \}/);
  assert.match(INPUT, /if \(wanted\.before\) record\(\);/);
  const notes = ['DictationNotes', 'ModelOfferText'].map((f) => fs.readFileSync(new URL(`../src/components/${f}.jsx`, import.meta.url), 'utf8')).join('\n');
  const texts = [...notes.matchAll(/t\('((?:With the current|Writing down takes|It still makes|Dictate anyway)[^']*)'/g)].map((m) => m[1]);
  assert.equal(texts.length, 4);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const known = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const text of texts) assert.ok(known[text], `${lang}: ${text}`);
  }
});

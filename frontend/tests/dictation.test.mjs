// Dictation in the message box: the record button cannot start twice, can be cancelled, ends by itself; the file is
// named as what it is; every way it can fail has its own words; the dictated text is put in, replaced and counted.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { MAX_RECORDING_SECONDS, nextStep, recordingFile, microphoneProblem, outcome, languageLabel, addDictated,
  replaceDictated, keptIn, offersOtherLanguage, workingText, offerDeclined, declineOffer } from '../src/utils/dictation.js';

const INPUT = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8')
  + fs.readFileSync(new URL('../src/utils/useDictation.js', import.meta.url), 'utf8');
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

test('the chip is offered only when the engine was unsure or heard another language', () => {
  assert.equal(offersOtherLanguage({ id: 'a', language: 'fa', uncertain: true, alternatives: ['de'] }), true);
  assert.equal(offersOtherLanguage({ id: 'a', language: 'tr', outside: true, alternatives: ['de'] }), true);
  assert.equal(offersOtherLanguage({ id: 'a', language: 'de', uncertain: false, alternatives: ['fa'] }), false);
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

test('the settings page shows, changes and forgets the languages and says what is stored', () => {
  assert.match(PANEL, /call\('PUT', 'languages'/);
  assert.match(PANEL, /call\('DELETE', 'languages'/);
  assert.match(PANEL, /languages\/proposal/);
  assert.match(PANEL, /never sound or text/);
});

test('the microphone button: the speech model is loaded at once, the workspace is named, the progress is asked', () => {
  // the first thing after the click, before the microphone opens: the model loads while the user speaks
  assert.match(INPUT, /discardedRef\.current = false;\s+prepare\(\);/);
  assert.match(INPUT, /fetch\('\/api\/v1\/voice\/prepare', \{ method: 'POST'/);
  assert.match(INPUT, /formData\.append\('workspace_id'/);
  assert.match(INPUT, /\/api\/v1\/voice\/progress/);
});

test('the standard speech model can be fetched before the first dictation, after a click', () => {
  const box = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(box, /onPointerEnter=\{lookForModel\} onFocus=\{lookForModel\} onClick=\{toggleRecording\}/);
  const look = INPUT.slice(INPUT.indexOf('const lookForModel'), INPUT.indexOf('const answerOffer'));
  assert.match(look, /!base\.here/);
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
  const notes = fs.readFileSync(new URL('../src/components/DictationNotes.jsx', import.meta.url), 'utf8');
  assert.match(notes, /\{size\} MB\) and works without the internet/);
  assert.match(notes, /answerOffer\(true\)\}>\{t\('Fetch it'\)\}/);
  for (const source of [INPUT, PANEL]) assert.equal((source.match(/voice\/model\/download/g) || []).length, 1);
});

// 2.8.1 (MSI, 10 Dec 2026): "The model is loading…" while the model has not written its first word.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { splitStreamStatus, streamAnswer } from '../src/utils/streamStatus.js';

const note = '\u001e{"status":"model_loading"}\u001e';

test('a status note is taken out of the answer', () => {
  assert.deepEqual(splitStreamStatus(note), { text: '', status: 'model_loading' });
  assert.deepEqual(splitStreamStatus(note + note + 'Hello'), { text: 'Hello', status: 'model_loading' });
});

test('an answer without notes is unchanged', () => {
  assert.deepEqual(splitStreamStatus('Hello, world'), { text: 'Hello, world', status: null });
  assert.deepEqual(splitStreamStatus(''), { text: '', status: null });
});

test('a note cut in two waits for its second half', () => {
  const half = note.slice(0, 10);
  assert.deepEqual(splitStreamStatus(half), { text: '', status: null });
  assert.deepEqual(splitStreamStatus(half + note.slice(10) + 'Hi'), { text: 'Hi', status: 'model_loading' });
});

test('the page asks for the notes and shows the loading line in every language', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /stream_status: true/);
  assert.match(app, /streamAnswer\(\)/);
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /t\('The model is loading…'\)/);
  assert.match(area, /streamStatus === 'summarizing'\) return t\('Summarizing… This takes about as long as an answer\.'\)/);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const texts = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(texts['The model is loading…'], code);
    assert.ok(texts['Summarizing… This takes about as long as an answer.'], code);
  }
});

test('the line while Ollama is started again, in every language', () => {
  assert.deepEqual(splitStreamStatus('\u001e{"status":"ollama_starting"}\u001e'), { text: '', status: 'ollama_starting' });
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /streamStatus === 'ollama_starting'\) return t\('Starting Ollama \(the local AI runtime\)…'\)/);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const texts = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(texts['Starting Ollama (the local AI runtime)…'] && texts['Starting Ollama (the local AI runtime)…'] !== 'Starting Ollama (the local AI runtime)…', code);
  }
});

// a slow PC, a model that thinks for minutes: the thought is never sent to the page, so the page's wait for a word
// (180 s without a piece) ended an answer that was still being thought out. The engine now sends a note while it thinks.
test('a note that the model thinks is no text, and every piece that arrives starts the wait for a word again', () => {
  const add = streamAnswer();
  assert.deepEqual(add('\u001e{"status":"thinking"}\u001e'), { text: '', status: 'thinking' });
  assert.deepEqual(add('\u001e{"status":"thinking"}\u001eHello'), { text: 'Hello', status: 'thinking' });
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  // the wait starts again before the piece is looked at: a status note counts like a word
  assert.match(app, /await reader\.read\(\);[\s\S]{0,200}resetTimeout\(\);[\s\S]{0,300}addPiece\(decoder\.decode/);
  // a note the page has no line for shows only the dots, not "The model is loading…"
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(area, /streamStatus === 'thinking'/);
});

test('the page stops after ten minutes of loading notes without a word, and only then', async () => {
  const { loadingWatch, LOADING_LIMIT_MS } = await import('../src/utils/streamStatus.js');
  let clock = 0;
  const watch = loadingWatch(() => clock);
  assert.equal(LOADING_LIMIT_MS, 600000);
  assert.equal(watch('summarizing', false), false);          // summarising first does not count
  clock = 300000;
  assert.equal(watch('model_loading', false), false);        // the loading begins here
  clock = 300000 + LOADING_LIMIT_MS - 1;
  assert.equal(watch('model_loading', false), false);
  clock = 300000 + LOADING_LIMIT_MS;
  assert.equal(watch('model_loading', false), true);
});

test('a word ends the watch, however long the loading took', async () => {
  const { loadingWatch, LOADING_LIMIT_MS } = await import('../src/utils/streamStatus.js');
  let clock = 0;
  const watch = loadingWatch(() => clock);
  watch('model_loading', false);
  clock = LOADING_LIMIT_MS * 2;
  assert.equal(watch('model_loading', true), false);
});

test('the chat stops a loading that never ends (App.jsx uses the watch)', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /loadingWatch\(\)/);
  assert.match(app, /tooLongLoading\(streamStatus, Boolean\(fullText\.trim\(\)\)\)/);
});

test('the loading note says how long the model has been loading, from the first minute on (2.10 S1)', async () => {
  const { loadingWatch } = await import('../src/utils/streamStatus.js');
  let clock = 1000;
  const watch = loadingWatch(() => clock);
  assert.equal(watch.minutes(), 0);                     // nothing loads yet
  watch('model_loading', false);
  clock += 59999;
  assert.equal(watch.minutes(), 0);                     // under a minute: the plain note
  clock += 1;
  assert.equal(watch.minutes(), 1);
  clock += 4 * 60000 + 30000;
  watch('model_loading', false);
  assert.equal(watch.minutes(), 5);                     // whole minutes only
  watch('model_loading', true);                         // the first word: no more loading
  assert.equal(watch.minutes(), 0);
  watch('model_loading', false);
  assert.equal(watch.minutes(), 0);                     // a new loading counts from its own start
});

test('the page passes the minutes to the note, which shows them in every language', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /loadingMinutes: tooLongLoading\.minutes\(\)/);
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /msg\.loadingMinutes >= 1 \? t\('The model is loading… \(\{minutes\} min so far\)', \{ minutes: msg\.loadingMinutes \}\)/);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const texts = JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.match(texts['The model is loading… ({minutes} min so far)'] || '', /\{minutes\}/, code);
  }
});

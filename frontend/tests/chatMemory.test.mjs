// The AI's memory of a long chat in the chat window (proposal P5; engine: services/chat_compaction.py): the summary's
// headings in the interface language and back, where the divider stands, the meter, and that the places are wired.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { MODEL_HEADINGS, toLocalHeadings, toModelHeadings, dividerAfter, meterLevel, canSummariseAt, modelSettings } from '../src/utils/chatMemory.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');
const de = JSON.parse(read('i18n', 'de.json'));
const SHOWN = ['How you want answers', 'Facts you gave', 'Goals', 'Decisions and agreements', 'Documents and files', 'Open questions'];
const deShown = SHOWN.map((s) => de[s]);

const SUMMARY = 'STANDING INSTRUCTIONS:\n- Sie-Form\n**FACTS THE USER GAVE:**\n- Kennzeichen K-SL 4711\nOPEN QUESTIONS:\n- none';

test('the headings are shown in the language of the interface and go back to the model as they were', () => {
  const shown = toLocalHeadings(SUMMARY, deShown);
  assert.match(shown, /^Wie Sie Antworten möchten:\n- Sie-Form\nIhre Angaben:\n- Kennzeichen K-SL 4711\nOffene Fragen:/);
  assert.equal(toModelHeadings(shown, deShown), 'STANDING INSTRUCTIONS:\n- Sie-Form\nFACTS THE USER GAVE:\n- Kennzeichen K-SL 4711\nOPEN QUESTIONS:\n- none');
  // a line of the user's own text is never taken for a heading
  assert.equal(toModelHeadings('- Ziele: mehr sparen', deShown), '- Ziele: mehr sparen');
  assert.equal(MODEL_HEADINGS.length, SHOWN.length);
  // the component lists the same texts, in the same order
  const comp = read('components', 'ChatMemory.jsx');
  const at = SHOWN.map((s) => comp.indexOf(`t('${s}')`));
  assert.ok(at.every((pos, k) => pos > 0 && (k === 0 || pos > at[k - 1])), String(at));
});

test('every heading and text of the feature is translated in every language', () => {
  const component = read('components', 'ChatMemory.jsx') + read('components', 'ChatArea.jsx');
  const texts = [...component.matchAll(/\bt\('([^']+)'/g)].map((m) => m[1])
    .filter((s) => /summar|memory|AI keeps|Correct the summary|Undo summary|Start a new chat with this/i.test(s));
  assert.ok(texts.length >= 14, texts.join(' | '));
  const all = [...texts, ...SHOWN];
  for (const file of fs.readdirSync(path.join(src, 'i18n')).filter((f) => f.endsWith('.json'))) {
    const dict = JSON.parse(read('i18n', file));
    for (const s of all) assert.ok(dict[s], `${file}: ${s}`);
    // the place holder survives the translation
    assert.match(dict['Conversation memory: {percent} %'], /\{percent\}/, file);
  }
});

test('the divider stands after the last message the summary covers, never after the newest one', () => {
  const msgs = [{ id: 1 }, { id: 2 }, { id: 3 }, { id: 4 }];
  assert.equal(dividerAfter(msgs, { upto_message_id: 2 }), 1);
  assert.equal(dividerAfter(msgs, { upto_message_id: 4 }), null);
  assert.equal(dividerAfter(msgs, { upto_message_id: 9 }), null);
  assert.equal(dividerAfter(msgs, null), null);
  assert.equal(dividerAfter(msgs, { upto_message_id: null }), null);
});

test('the meter is quiet until the engine has measured a turn', () => {
  assert.equal(meterLevel(null), null);
  assert.equal(meterLevel({ percent: null }), null);
  assert.equal(meterLevel({ percent: 35 }), 'ok');
  assert.equal(meterLevel({ percent: 75 }), 'high');
  assert.equal(meterLevel({ percent: 96 }), 'full');
});

test('"summarize up to here" is offered under older answers that are saved, not while one is written', () => {
  const msgs = [{ id: 1, role: 'user' }, { id: 2, role: 'assistant' }, { id: 3, role: 'user' }, { role: 'assistant' }];
  assert.equal(canSummariseAt(msgs, 1, false), true);
  assert.equal(canSummariseAt(msgs, 1, true), false);
  assert.equal(canSummariseAt(msgs, 0, false), false);   // a question
  assert.equal(canSummariseAt(msgs, 3, false), false);   // the newest, without an id yet
});

test('a summary made by hand uses the model of the chat', () => {
  const store = { default_model: 'qwen3:8b', llm_provider: 'ollama' };
  const storage = { getItem: (k) => store[k] ?? null };
  assert.deepEqual(modelSettings(storage), { model: 'qwen3:8b', provider: 'ollama', base_url: undefined, api_key: undefined });
  assert.equal(modelSettings({ getItem: () => { throw new Error('private'); } }).provider, 'ollama');
});

test('the chat window shows the meter, the divider, the button and the dialog; the app opens the new chat', () => {
  const area = read('components', 'ChatArea.jsx');
  assert.match(area, /<ChatMemoryMeter memory=\{memory\} \/>/);
  assert.match(area, /\{i === dividerAt && <SummaryDivider memory=\{memory\} \/>\}/);
  assert.match(area, /onSummariseUpTo=\{canSummariseAt\(messages, i, isGenerating\) \? memory\.summariseUpTo : null\}/);
  assert.match(area, /<SummaryDialog memory=\{memory\} \/>/);
  assert.match(read('App.jsx'), /onOpenChat=\{\(id\) => \{.*loadChat\(id\)/);
  const memory = read('components', 'ChatMemory.jsx');
  for (const route of ['/context', "'summary'", "'summary/new-chat'"]) assert.ok(memory.includes(route), route);
});

// The AI's memory of a long chat in the chat window (proposal P5; engine: services/chat_compaction.py): the summary's
// headings in the interface language and back, where the divider stands, the meter, and that the places are wired.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { MODEL_HEADINGS, toLocalHeadings, toModelHeadings, dividerAfter, meterLevel, canSummariseAt, modelSettings, formatTokens, meterView, withContextSize, isPinned, unpinnedDocuments, everyFewMinutes, STILL_OPEN_MS } from '../src/utils/chatMemory.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');
const de = JSON.parse(read('i18n', 'de.json'));
const SHOWN = ['How you want answers', 'Warnings', 'Facts you gave', 'Goals', 'Decisions and agreements', 'Documents and files', 'Open questions'];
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

test('the token meter beside the model picker: tokens used of the current model and what fills them', () => {
  assert.equal(formatTokens(950), '950');
  assert.equal(formatTokens(6240), '6.2k');
  assert.equal(formatTokens(16384), '16k');
  const ctx = { used_tokens: 6240, window: 32768, parts: { history: 4000, documents: 1500, summary: 300, instructions: 440 } };
  // the current model's size counts (the user may have switched models since the last answer)
  const v = meterView(ctx, { max: 16384, min: 2048, chosen: null });
  assert.equal(v.window, 16384);
  assert.equal(v.percent, 38);
  assert.equal(v.level, 'ok');
  assert.deepEqual(v.parts, [['history', 4000], ['documents', 1500], ['summary', 300], ['instructions', 440]]);
  // a size the user chose, never above what the engine allows
  assert.equal(meterView(ctx, { max: 16384, chosen: 8192 }).window, 8192);
  assert.equal(meterView(ctx, { max: 16384, chosen: 65536 }).window, 16384);
  // a new chat: nothing used yet; nothing known at all: no meter
  assert.equal(meterView(null, { max: 16384 }).used, 0);
  assert.equal(meterView(null, null), null);
});

test('Settings > Chat: context sizes per model, the page, the meter and help are wired', () => {
  assert.deepEqual(withContextSize({ a: 8192 }, 'b', '16384'), { a: 8192, b: 16384 });
  assert.deepEqual(withContextSize({ a: 8192, b: 1 }, 'b', ''), { a: 8192 });
  assert.deepEqual(withContextSize({ a: 8192 }, 'a', null), {});
  assert.deepEqual(withContextSize(null, '', 4096), {});
  const settings = read('components', 'Settings.jsx');
  assert.match(settings, /\{ id: 'chat', label: t\('Chat'\) \}/);
  assert.match(settings, /shown === 'chat' && <ChatSettings token=\{token\} currentModel=\{currentModel\} \/>/);
  assert.match(read('utils', 'settingsGroups.js'), /'model', 'chat'/);
  assert.match(read('components', 'Sidebar.jsx'), /<SidebarTokenMeter token=\{token\} chatId=\{activeChatId\} model=\{currentModel\}/);
  assert.match(read('components', 'ChatSettings.jsx'), /<HelpButton topic="chat-memory#settings" \/>/);
  // every text of the page and the meter is translated in every language, with its place holders
  const code = read('components', 'ChatSettings.jsx') + read('components', 'ChatMemory.jsx');
  const texts = [...code.matchAll(/\bt\('([^']+)'/g)].map((m) => m[1]);
  assert.ok(texts.length >= 30, String(texts.length));
  for (const file of fs.readdirSync(path.join(src, 'i18n')).filter((f) => f.endsWith('.json'))) {
    const dict = JSON.parse(read('i18n', file));
    for (const s of texts) {
      assert.ok(dict[s], `${file}: ${s}`);
      for (const ph of s.match(/\{\w+\}/g) || []) assert.ok(dict[s].includes(ph), `${file}: ${s} lost ${ph}`);
    }
  }
});

test('pins: which message is pinned, which documents can still be pinned, and every pin text is translated', () => {
  const ctx = { pins: { messages: [{ id: 7, excerpt: 'Clause 4.2' }], documents: [{ id: 3, filename: 'contract.pdf' }] } };
  assert.equal(isPinned(ctx, 7), true);
  assert.equal(isPinned(ctx, 8), false);
  assert.equal(isPinned(null, 7), false);
  assert.deepEqual(unpinnedDocuments([{ id: 3, filename: 'contract.pdf' }, { id: 4, filename: 'offer.pdf' }], ctx).map((d) => d.id), [4]);
  assert.deepEqual(unpinnedDocuments(null, ctx), []);
  const comp = read('components', 'ChatMemory.jsx');
  const texts = [...comp.matchAll(/\bt\('([^']+)'/g)].map((m) => m[1]).filter((s) => /pin/i.test(s));
  assert.ok(texts.length >= 9, texts.join(' | '));
  for (const file of fs.readdirSync(path.join(src, 'i18n')).filter((f) => f.endsWith('.json'))) {
    const dict = JSON.parse(read('i18n', file));
    for (const s of texts) assert.ok(dict[s], `${file}: ${s}`);
  }
  // the pin sits under each message of the chat, and the dialog lists the pins
  assert.match(read('components', 'ChatArea.jsx'), /pinButton=\{msg\.id && !isGenerating \? <PinButton/);
  assert.match(comp, /<PinnedSection memory=\{memory\} \/>/);
});

test('an open chat says so in time for the engine to keep its model, and stops when it is left', () => {
  let told = 0, run = null, stopped = null;
  const clock = { setInterval: (f, ms) => { run = f; assert.equal(ms, STILL_OPEN_MS); return 7; }, clearInterval: (id) => { stopped = id; } };
  const leave = everyFewMinutes(() => { told += 1; }, clock);
  run();
  assert.equal(told, 2);
  assert.ok(STILL_OPEN_MS < 5 * 60 * 1000, 'Ollama unloads a model after 5 minutes');
  leave();
  assert.equal(stopped, 7);
  assert.match(read('components', 'ChatMemory.jsx'), /everyFewMinutes\(\(\) => fetch\(`\/api\/v1\/chat\/\$\{chatId\}\/open`/);
});

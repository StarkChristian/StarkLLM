// The side question (docs/design/learnharness-ideas.md, idea 1): what can be asked about, what goes to the engine,
// and that the places are wired (answers, the document view, the app).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { SCOPE, MAX_SELECTION, MAX_TURNS, MAX_TURN_CHARS, selectedIn, buttonPlace, chatContext, sideRequest, readStream } from '../src/utils/sideQuestion.js';
import { appSource } from './appSource.mjs';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');

// a selection as the browser gives it: its text, and the element that holds all of it
function selection(text, { scope = '', inScope = true, textNode = false } = {}) {
  const scopeEl = { getAttribute: (name) => (name === SCOPE ? scope : null) };
  const element = { nodeType: 1, closest: (sel) => (inScope && sel === `[${SCOPE}]` ? scopeEl : null) };
  const node = textNode ? { nodeType: 3, parentElement: element } : element;
  return {
    isCollapsed: !text, rangeCount: 1, toString: () => text,
    getRangeAt: () => ({ commonAncestorContainer: node, getClientRects: () => [{ top: 10, bottom: 30, right: 200 }, { top: 40, bottom: 60, right: 120 }] }),
  };
}

test('text selected in an answer or a document can be asked about, text elsewhere cannot', () => {
  assert.deepEqual(selectedIn(selection('  a reminder fee  ', { textNode: true })), { text: 'a reminder fee', source: '', rect: { top: 40, bottom: 60, right: 120 } });
  assert.equal(selectedIn(selection('bill.pdf text', { scope: 'bill.pdf (2/3)' })).source, 'bill.pdf (2/3)');
  assert.equal(selectedIn(selection('the sidebar', { inScope: false })), null);
  assert.equal(selectedIn(selection('')), null);
  assert.equal(selectedIn(selection('x')), null);
  assert.equal(selectedIn(null), null);
  assert.equal(selectedIn(selection('y'.repeat(MAX_SELECTION + 50))).text.length, MAX_SELECTION);
});

test('the button stays inside the window', () => {
  const view = { width: 1000, height: 700 };
  assert.deepEqual(buttonPlace({ top: 40, bottom: 60, right: 300 }, view), { top: 66, left: 215 });
  assert.equal(buttonPlace({ top: 40, bottom: 60, right: 995 }, view).left, 822);
  assert.equal(buttonPlace({ top: 40, bottom: 60, right: 5 }, view).left, 8);
  assert.equal(buttonPlace({ top: 650, bottom: 690, right: 300 }, view).top, 608);   // no room below: above the selection
  assert.equal(buttonPlace(null, view), null);
});

test('the chat on screen goes along as its last turns, shortened', () => {
  const messages = [
    ...Array.from({ length: 10 }, (_, i) => ({ role: i % 2 ? 'assistant' : 'user', content: `turn ${i}` })),
    { role: 'assistant', content: '' },                       // an answer that is still empty
    { role: 'assistant', content: `long\n\n${'z'.repeat(2000)}` },
    { role: 'system', content: 'not a turn' },
  ];
  const context = chatContext(messages);
  assert.equal(context.length, MAX_TURNS);
  assert.equal(context[0].content, 'turn 5');
  const last = context[context.length - 1];
  assert.equal(last.role, 'assistant');
  assert.equal(last.content.length, MAX_TURN_CHARS);
  assert.ok(last.content.startsWith('long zzz') && last.content.endsWith('…'));
  assert.deepEqual(chatContext(undefined), []);
});

test('the request: kept with the chat on screen only, and only a model of the local Ollama is named', () => {
  const base = { workspaceId: 3, chatId: 7, chatVisible: true, messages: [{ role: 'user', content: 'Hi' }], quote: { text: 'fee', source: '' }, question: ' Why? ', model: 'qwen3:8b', provider: 'ollama', language: 'de' };
  assert.deepEqual(sideRequest(base), { workspace_id: 3, chat_id: 7, selection: 'fee', source: '', question: 'Why?', context: [{ role: 'user', content: 'Hi' }], model: 'qwen3:8b', language: 'de' });
  const elsewhere = sideRequest({ ...base, chatVisible: false, quote: { text: 'fee', source: 'bill.pdf' } });   // a document opened from the list
  assert.equal(elsewhere.chat_id, null);
  assert.deepEqual(elsewhere.context, []);
  assert.equal(elsewhere.source, 'bill.pdf');
  assert.equal(sideRequest({ ...base, provider: 'openai_compatible' }).model, undefined);
  assert.equal(sideRequest({ ...base, quote: null }).selection, '');
});

test('the streamed answer is read piece by piece', async () => {
  const pieces = ['A reminder ', 'fee is…'].map((s) => new TextEncoder().encode(s));
  const response = { body: { getReader: () => ({ read: async () => (pieces.length ? { done: false, value: pieces.shift() } : { done: true }) }) } };
  const seen = [];
  assert.equal(await readStream(response, (text) => seen.push(text)), 'A reminder fee is…');
  assert.deepEqual(seen, ['A reminder ', 'A reminder fee is…']);
});

test('answers and the document view are marked, and the app shows the panel once', () => {
  const chat = read('components', 'ChatArea.jsx');
  assert.equal((chat.match(/data-side-ask=\{msg\.role === 'assistant' \? '' : undefined\}/g) || []).length, 2);
  assert.match(chat, /onClick=\{openSideQuestions\}/);
  assert.match(read('components', 'DocumentViewerModal.jsx'), /<div data-side-ask=\{sideSource\}>/);
  const app = appSource();
  assert.equal((app.match(/<SideQuestion /g) || []).length, 1);
  assert.match(app, /<SideQuestion [^>]*chatVisible=\{activeView === 'chat'\}/);
  // the panel asks the engine's own endpoint and never the chat's
  const panel = read('components', 'SideQuestion.jsx');
  assert.match(panel, /\/api\/v1\/chat\/side-question'/);
  assert.doesNotMatch(panel, /fetch\('\/api\/v1\/chat\/'/);
});

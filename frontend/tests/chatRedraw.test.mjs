// A new word of an answer draws that answer, not the whole chat: with 500 questions every word took a quarter of a second,
// because App.jsx and ChatArea.jsx gave each message new functions with every word. The real chat page is drawn here
// (tests/ui/chat-redraw.jsx) into a small stand-in of a page.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { STILL_OPEN_MS } from '../src/utils/chatMemory.js';
import { steadyHandlers } from '../src/utils/steady.js';
import { miniPage } from './ui/miniDom.mjs';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'chat-redraw-'));
test.after(() => fs.rmSync(out, { recursive: true, force: true }));

await build({
  root, configFile: false, logLevel: 'error', publicDir: false, plugins: [react()], ssr: { noExternal: true },
  build: { ssr: path.join(root, 'tests/ui/chat-redraw.jsx'), outDir: out, emptyOutDir: true, minify: false, rollupOptions: { output: { entryFileNames: 'chat.mjs' } } },
});
const page = miniPage();
const { chatIn, toastsIn } = await import(pathToFileURL(path.join(out, 'chat.mjs')));

// speedStats is read by the drawing of a message and by nothing else: the getter counts the drawings
const drawn = new Map();
function message(i) {
  const user = i % 2 === 0;
  const msg = { id: i + 1, role: user ? 'user' : 'assistant', content: user ? `Question ${i}` : `Answer **${i}**`, timestamp: '2026-12-01T10:00:00Z' };
  // the chat has read a document from the start: a new source below does not change the chat's outside-data mark
  // (src/utils/outsideData.js), which every message is drawn with once when it is set
  if (i === 1) msg.kbSources = ['letter.pdf'];
  Object.defineProperty(msg, 'speedStats', { enumerable: true, get: () => { drawn.set(i, (drawn.get(i) || 0) + 1); return null; } });
  return msg;
}

const old = Array.from({ length: 40 }, (_, i) => message(i));
const answer = (content) => ({ role: 'assistant', content, turnId: 'x', timestamp: new Date() });
const show = chatIn(page);
test.after(() => show.close());
const rowsWith = (text) => page.textContent.split(text).length - 1;

test('the words of an answer draw no older message again', () => {
  show([...old, answer('')]);
  assert.equal(drawn.size, 40, 'the test sees the drawing of each message');
  show([...old, answer('One')]);
  drawn.clear();
  for (const words of ['One two', 'One two three', 'One two three\n\n- four']) show([...old, answer(words)]);
  assert.deepEqual([...drawn.keys()], []);
  assert.equal(rowsWith('three'), 1);
});

test('an older message that changed is drawn, and only that one', () => {
  const changed = [...old];
  changed[5] = Object.assign(message(5), { content: 'Answer five', webSources: [{ title: 'New page', url: 'https://example.com' }] });
  drawn.clear();
  show([...changed, answer('One two')]);
  assert.deepEqual([...drawn.keys()], [5]);
  assert.equal(rowsWith('New page'), 1);
  assert.equal(rowsWith('Answer five'), 1);
});

test('steady handlers: the same function, always the newest work; a handler that goes or comes is seen', () => {
  const steady = steadyHandlers();
  const calls = [];
  const one = steady({ send: (x) => calls.push(`one ${x}`), run: null });
  const two = steady({ send: (x) => calls.push(`two ${x}`), run: null });
  assert.equal(one, two);
  one.send('a');
  assert.deepEqual(calls, ['two a']);
  const three = steady({ send: () => {}, run: () => 'ran' });
  assert.notEqual(three, two);
  assert.equal(three.send, two.send);
  assert.equal(three.run(), 'ran');
  assert.equal(steady(null), null);
});

test('the engine hears of an open chat only while it is open: another chat, another workspace, no chat, the page closed', async () => {
  const other = chatIn(miniPage()); // puts its own fetch into globalThis, so it comes first
  const real = { set: globalThis.setInterval, clear: globalThis.clearInterval, fetch: globalThis.fetch };
  const ticking = new Map();
  const told = [];
  globalThis.setInterval = (work, ms) => { const timer = real.set(work, ms); if (ms === STILL_OPEN_MS) ticking.set(timer, work); return timer; };
  globalThis.clearInterval = (timer) => { ticking.delete(timer); real.clear(timer); };
  globalThis.fetch = (url) => { if (String(url).endsWith('/open')) told.push(String(url)); return Promise.reject(new Error('no engine')); };
  const tick = async () => { await new Promise((done) => setImmediate(done)); told.length = 0; ticking.forEach((work) => work()); return [...told]; };
  try {
    other(old, { chatId: 6 });
    assert.deepEqual(await tick(), ['/api/v1/chat/6/open']);
    other(old, { chatId: 7 });
    assert.deepEqual(await tick(), ['/api/v1/chat/7/open']);
    other(old, { chatId: 8, workspaceId: 2 });
    assert.deepEqual(await tick(), ['/api/v1/chat/8/open']);
    other([], { chatId: null });
    assert.deepEqual(await tick(), []);
    other(old, { chatId: 8 });
    assert.equal((await tick()).length, 1);
    other.close();
    assert.deepEqual(await tick(), []);
  } finally {
    Object.assign(globalThis, { setInterval: real.set, clearInterval: real.clear, fetch: real.fetch });
  }
});

test('the notes of the page are one object: a new one with every word made React look through every message (#741)', () => {
  const toasts = toastsIn(miniPage());
  try {
    toasts();
    toasts();
    assert.equal(toasts.seen.length, 2);
    assert.equal(toasts.seen[0], toasts.seen[1]);
    assert.equal(typeof toasts.seen[1].error, 'function');
  } finally {
    toasts.close();
  }
});

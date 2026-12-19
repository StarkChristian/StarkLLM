// 2.8.3: unsent text is kept per chat while the app runs, in memory only (utils/drafts.js, hooks/useDraft.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createDrafts, draftKey } from '../src/utils/drafts.js';

test('every chat has its own text; sent or emptied, it is gone', () => {
  const d = createDrafts();
  d.setText('chat-1', 'Frist?');
  d.setText('chat-2', (before) => `${before}zwei`);
  assert.equal(d.get('chat-1').text, 'Frist?');
  assert.equal(d.get('chat-2').text, 'zwei');
  assert.equal(d.get('chat-3').text, '');
  d.setText('chat-1', '');
  assert.equal(d.get('chat-1').text, '');
  assert.equal(d.get('chat-2').text, 'zwei');
});

test('React gets the same object until something changes, and hears of every change', () => {
  const d = createDrafts();
  let heard = 0;
  const off = d.subscribe(() => { heard += 1; });
  assert.equal(d.get('a'), d.get('a'));
  d.setText('a', 'x');
  assert.equal(d.get('a'), d.get('a'));
  assert.equal(heard, 1);
  off();
  d.setText('a', 'y');
  assert.equal(heard, 1);
});

test('a new chat that gets its number keeps its text, and never takes the place of another text', () => {
  const d = createDrafts();
  assert.notEqual(draftKey(1, null), draftKey(2, null));
  assert.equal(draftKey(1, 7), draftKey(2, 7));
  d.setText(draftKey(1, null), 'weiter');
  d.move(draftKey(1, null), draftKey(1, 7));
  assert.equal(d.get(draftKey(1, 7)).text, 'weiter');
  assert.equal(d.get(draftKey(1, null)).text, '');
  d.setText(draftKey(1, null), 'neu');
  d.move(draftKey(1, null), draftKey(1, 7));
  assert.equal(d.get(draftKey(1, 7)).text, 'weiter');
});

test('the image is kept too; its preview is given back once, when it goes', () => {
  const released = [];
  const d = createDrafts({ release: (url) => released.push(url) });
  d.setImage('a', { file: {}, url: 'blob:1' });
  d.setText('a', 'was ist das?');
  d.move('a', 'b');
  assert.equal(d.get('b').image.url, 'blob:1');
  assert.deepEqual(released, []);
  d.setImage('b', { file: {}, url: 'blob:2' });
  d.setImage('b', null);
  assert.equal(d.get('b').text, 'was ist das?');
  assert.deepEqual(released, ['blob:1', 'blob:2']);
});

test('typed without a pause: every letter is kept at once, the page hears of it once per picture', () => {
  const waiting = [];
  const d = createDrafts({ later: (fn) => waiting.push(fn) });
  let heard = 0;
  d.subscribe(() => { heard += 1; });
  let text = '';
  for (let i = 0; i < 5000; i += 1) {
    text += String.fromCodePoint([0x61, 0xe4, 0x627, 0x6af, 0x4e2d, 0x3042, 0x11f, 0x1f600][i % 8]);
    d.typeText('a', text);
    assert.equal(d.get('a').text, text);
  }
  assert.equal(heard, 0);
  assert.equal(waiting.length, 1);
  waiting.pop()();
  assert.equal(heard, 1);
  d.typeText('a', `${text}!`);
  assert.equal(waiting.length, 1, 'the next picture');
  d.setText('a', '');
  assert.equal(heard, 2, 'sending empties the box at once');
});

test('signing out leaves nothing', () => {
  const d = createDrafts({ release: () => {} });
  d.setText('a', 'x'); d.setImage('b', { url: 'blob:1' }); d.setText('c', 'y');
  d.forget('a');
  assert.equal(d.get('a').text, '');
  d.clear();
  for (const k of ['a', 'b', 'c']) assert.deepEqual(d.get(k), { text: '', image: null });
});

test('nothing is written to the disk; the app clears and moves the texts', () => {
  const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
  for (const p of ['utils/drafts.js', 'hooks/useDraft.js']) assert.doesNotMatch(read(p), /localStorage|sessionStorage|indexedDB|fetch\(/, p);
  assert.match(read('hooks/useDraft.js'), /!token \|\| \(b\.username && b\.username !== username\)\) drafts\.clear\(\)/);
  assert.match(read('App.jsx'), /useDraftKeeper\(\{ token, username, workspaceId: activeWorkspace\?\.id, chatId: activeChatId \}\)/);
  assert.match(read('components/InputBar.jsx'), /= useDraft\(activeWorkspace\?\.id, chatId\)/);
  assert.match(read('components/InputBar.jsx'), /const written = textNow\(\);/, 'what is sent holds the last keys too');
});

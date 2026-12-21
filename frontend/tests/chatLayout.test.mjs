// Chat page F (issue #575): the layout of the chat page is apart from the colour theme. "standard" (F) is the default;
// a later choice (paper sheet, focus) is one more value and CSS of its own, set on <html> before the first render.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { savedChatLayout, applyChatLayout, CHAT_LAYOUT_KEY, CHAT_LAYOUTS, DEFAULT_CHAT_LAYOUT } from '../src/utils/chatLayout.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8').replace(/\r\n/g, '\n');
const store = (v) => ({ getItem: (k) => (k === CHAT_LAYOUT_KEY ? v : null) });

test('standard is the default, and anything unknown falls back to it', () => {
  assert.equal(DEFAULT_CHAT_LAYOUT, 'standard');
  assert.ok(CHAT_LAYOUTS.includes('standard'));
  assert.equal(savedChatLayout(store(null)), 'standard');
  assert.equal(savedChatLayout(store('standard')), 'standard');
  for (const v of ['', 'glass', 'PAPER ', '<x>']) assert.equal(savedChatLayout(store(v)), 'standard', v);
  assert.equal(savedChatLayout(null), 'standard');
  assert.equal(savedChatLayout({ getItem() { throw new Error('denied'); } }), 'standard');
});

test('the layout is an attribute of <html>, set before the first render like the theme', () => {
  const attrs = {};
  const root = { setAttribute: (k, v) => { attrs[k] = v; } };
  assert.equal(applyChatLayout(root, 'nonsense'), 'standard');
  assert.equal(attrs['data-chat-layout'], 'standard');
  const main = read('main.jsx');
  assert.match(main, /applyChatLayout\(document\.documentElement, savedChatLayout\(localStorage\)\);/);
  assert.ok(main.indexOf('applyChatLayout(') < main.indexOf('createRoot('), 'before the first render');
  assert.ok(main.indexOf("import './themes-extra.css'") < main.indexOf("import './chatLayout.css'"));
});

test('the width of the column and the round box are values of the layout, not of a theme', () => {
  const css = read('chatLayout.css');
  assert.match(css, /--chat-col: 780px;/);
  assert.match(css, /--chat-box-radius: 20px;/);
  for (const [file, rule] of [['components/ChatArea.module.css', 'messageWrapper'], ['components/InputBar.module.css', 'inputWrapper']]) {
    const m = read(file).match(new RegExp(`\\n\\.${rule} \\{[^}]*\\}`));
    assert.match(m[0], /max-width: var\(--chat-col, 780px\);/, file);
  }
  // no theme sets them
  for (const f of ['index.css', 'a11y.css', 'themes-extra.css']) assert.doesNotMatch(read(f), /--chat-col|--chat-box-radius/, f);
});

test('the chats in the left column never lie on each other: a row keeps the height of its title and time', () => {
  const css = fs.readFileSync(new URL('../src/components/Sidebar.module.css', import.meta.url), 'utf8');
  assert.match(css, /\.chatList > \* \{ flex-shrink: 0; \}/);
});

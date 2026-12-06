// A file name without spaces (170 characters, test of 1 December) made a horizontal scroll bar in the chat: in the line
// that says the file is ready, in a message and in the source below an answer. Measured in a browser at 375 to 1440 px,
// left to right and right to left; these are the rules that keep it.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const css = fs.readFileSync(new URL('../src/components/ChatArea.module.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const rule = (cls) => css.match(new RegExp(`(^|\\n)\\.${cls}\\s*\\{([^}]*)\\}`))[2];

test('a message breaks a word that is longer than its line', () => {
  assert.match(rule('content'), /overflow-wrap:\s*break-word/);
  assert.match(rule('content'), /min-width:\s*0/);
});

test('so does the source below an answer', () => {
  assert.match(rule('sourceGroup'), /overflow-wrap:\s*anywhere/);
});

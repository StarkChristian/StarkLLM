// 2.8.3: Ctrl+Enter starts a new line in every field with several lines, and choosing a Japanese or Chinese word with
// Enter sends nothing (utils/lineBreakKey.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { handleKey } from '../src/utils/lineBreakKey.js';

function press(key, extra = {}, field = {}) {
  const done = [];
  const e = {
    key, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false, isComposing: false, keyCode: 13, ...extra,
    target: { tagName: 'TEXTAREA', readOnly: false, disabled: false, ...field },
    preventDefault: () => done.push('no default'), stopImmediatePropagation: () => done.push('page does not see it'),
  };
  handleKey(e, { execCommand: (...a) => done.push(a.join('|')) });
  return done;
}
const LINE = ['no default', 'page does not see it', 'insertText|false|\n'];

test('Ctrl+Enter and Cmd+Enter put a line break in a field with several lines, and the page does not send', () => {
  assert.deepEqual(press('Enter', { ctrlKey: true }), LINE);
  assert.deepEqual(press('Enter', { metaKey: true }), LINE);
});

test('Enter, Shift+Enter, AltGr+Enter and fields with one line are left alone', () => {
  assert.deepEqual(press('Enter'), []);
  assert.deepEqual(press('Enter', { shiftKey: true }), []);
  assert.deepEqual(press('Enter', { ctrlKey: true, altKey: true }), []);
  assert.deepEqual(press('Enter', { ctrlKey: true }, { tagName: 'INPUT' }), []);
  assert.deepEqual(press('k', { ctrlKey: true }), []);
});

test('a field that cannot be changed is not changed', () => {
  assert.deepEqual(press('Enter', { ctrlKey: true }, { readOnly: true }), LINE.slice(0, 2));
});

test('while a word is being chosen, no page hears Enter, Escape or the arrows; the browser still does', () => {
  for (const key of ['Enter', 'Escape', 'ArrowDown']) assert.deepEqual(press(key, { isComposing: true }), ['page does not see it']);
  assert.deepEqual(press('Enter', { keyCode: 229 }), ['page does not see it']);
  assert.deepEqual(press('Enter', { isComposing: true }, { tagName: 'INPUT' }), ['page does not see it']);
});

test('it is installed for the whole app, and the help names the key in every language', () => {
  const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
  assert.match(read('../src/main.jsx'), /\ninstallLineBreakKey\(\);/);
  for (const lang of readdirSync(new URL('../help/', import.meta.url)).filter((f) => /^[a-z]{2}$/.test(f))) {
    for (const article of ['chat', 'search']) assert.match(read(`../help/${lang}/${article}.md`), /`Shift\+Enter`[^`]*`Ctrl\+Enter`/, `${lang}/${article}`);
  }
});

test('the message box grows with its lines: nothing in its style overrides the height it gets', () => {
  const css = readFileSync(new URL('../src/components/InputBar.module.css', import.meta.url), 'utf8');
  const rule = css.match(/\n\.textarea \{([^}]*)\}/)[1];
  assert.match(rule, /flex: none;/);
  assert.match(rule, /max-height: 200px;/);
});

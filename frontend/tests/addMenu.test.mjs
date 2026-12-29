// The "+" of the message box (components/AddMenu.jsx, utils/addMenu.js): one button for files, an image and prompt
// templates; its menu opens on hover, click/tap and from the keyboard, and is announced as a menu.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ADD_MENU_OPEN_DELAY, ADD_MENU_CLOSE_DELAY, menuButtonKey, addMenuItems, clickResult } from '../src/utils/addMenu.js';
import { menuKeys } from '../src/utils/menuKeys.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8');

test('Enter, Space and ArrowDown on the + open the menu at the first item, ArrowUp at the last', () => {
  for (const k of ['Enter', ' ', 'Spacebar', 'ArrowDown']) assert.equal(menuButtonKey(k), 'first', k);
  assert.equal(menuButtonKey('ArrowUp'), 'last');
  for (const k of ['a', 'Tab', 'Escape', 'ArrowLeft', 'Shift']) assert.equal(menuButtonKey(k), null, k);
});

test('the menu has the add actions in a fixed order; the image only where images can be asked about', () => {
  assert.deepEqual(addMenuItems({ image: true }), ['file', 'image', 'template']);
  assert.deepEqual(addMenuItems({ image: false }), ['file', 'template']);
  assert.deepEqual(addMenuItems({ image: true, templates: false }), ['file', 'image']);
});

// chat page F (issue #575): web task, compare and terminal moved from the toolbar into the menu, under "Modes"
test('the modes come after a heading, in a fixed order, and only those that exist here', () => {
  assert.deepEqual(addMenuItems({ image: true, webTask: true, compare: true, terminal: true }),
    ['file', 'image', 'template', '|', 'webtask', 'compare', 'terminal']);
  // no heading without a mode
  assert.deepEqual(addMenuItems({ image: true, webTask: false, compare: false, terminal: false }), ['file', 'image', 'template']);
  // a browser (no desktop bridge): only compare
  assert.deepEqual(addMenuItems({ image: true, compare: true }), ['file', 'image', 'template', '|', 'compare']);
  // the terminal turned off in Settings
  assert.deepEqual(addMenuItems({ webTask: true, compare: true, terminal: false }), ['file', 'template', '|', 'webtask', 'compare']);
});

test('the message box offers web task and terminal only with the bridge, the terminal only when Settings shows it', () => {
  const bar = read('components/InputBar.jsx');
  assert.match(bar, /if \(webTaskAvailable\) \{\s*modes\.webtask = /);
  assert.match(bar, /if \(onSetCompareModel\) \{\s*modes\.compare = /);
  assert.match(bar, /if \(webTaskAvailable && onChooseTerminalFolder && terminalEnabled\(\)\) \{\s*modes\.terminal = /);
  // each mode has one line that says what it does
  for (const k of ['Lucy does the task on websites in her own browser and asks before buying or sending.',
    'Ask a second model on this computer and see both answers.', 'Works in one folder you choose and asks before every change.']) {
    assert.ok(bar.includes(`description: t('${k}')`), k);
  }
  const jsx = read('components/AddMenu.jsx');
  assert.match(jsx, /role="menuitemcheckbox" aria-checked=\{Boolean\(m\.checked\)\}/);
  assert.match(jsx, /role="group" aria-labelledby=/);
  assert.match(jsx, /\{t\('Modes'\)\}/);
  // a mode that is off here stays reachable with the keyboard and says why
  assert.match(jsx, /aria-disabled=\{m\.disabled \? true : undefined\}/);
  assert.match(jsx, /\{m\.disabled \|\| m\.description\}/);
  // the arrow keys reach the modes too
  assert.match(read('utils/menuKeys.js'), /\[role="menuitemcheckbox"\]/);
});

test('a click pins a menu the pointer opened by hovering, otherwise it toggles', () => {
  assert.deepEqual(clickResult(false, null), { open: true, openedBy: 'click' });
  assert.deepEqual(clickResult(true, 'hover'), { open: true, openedBy: 'click' });
  assert.deepEqual(clickResult(true, 'click'), { open: false, openedBy: null });
  assert.deepEqual(clickResult(true, 'key'), { open: false, openedBy: null });
});

test('the hover delays keep the menu from flickering', () => {
  assert.ok(ADD_MENU_OPEN_DELAY >= 60 && ADD_MENU_OPEN_DELAY <= 250);
  assert.ok(ADD_MENU_CLOSE_DELAY > ADD_MENU_OPEN_DELAY && ADD_MENU_CLOSE_DELAY <= 600);
});

// the arrow keys inside the open menu (utils/menuKeys.js, shared with the other small menus)
function fakeMenu(n) {
  const items = Array.from({ length: n }, (_, i) => ({ i, disabled: false, focus() { globalThis.document.activeElement = this; } }));
  const menu = { querySelectorAll: () => items, parentElement: null };
  const key = (k) => {
    const e = { key: k, currentTarget: menu, prevented: false, preventDefault() { this.prevented = true; }, stopPropagation() {} };
    let closed = false;
    menuKeys(e, () => { closed = true; });
    return { e, closed };
  };
  return { items, key };
}

test('arrows move through the items and wrap around, Home/End jump, Escape closes', () => {
  globalThis.document = { activeElement: null };
  const { items, key } = fakeMenu(3);
  items[0].focus();
  key('ArrowDown'); assert.equal(document.activeElement, items[1]);
  key('ArrowDown'); key('ArrowDown'); assert.equal(document.activeElement, items[0]);
  key('ArrowUp'); assert.equal(document.activeElement, items[2]);
  key('Home'); assert.equal(document.activeElement, items[0]);
  key('End'); assert.equal(document.activeElement, items[2]);
  const esc = key('Escape');
  assert.equal(esc.closed, true);
  assert.equal(esc.e.prevented, true);
  delete globalThis.document;
});

test('the + is a menu button with the ARIA a screen reader needs', () => {
  const jsx = read('components/AddMenu.jsx');
  assert.match(jsx, /aria-haspopup="menu"/);
  assert.match(jsx, /aria-expanded=\{open\}/);
  assert.match(jsx, /aria-controls=/);
  assert.match(jsx, /role="menu"/);
  assert.match(jsx, /role="menuitem"/);
  assert.match(jsx, /<HintButton\s+ref=\{buttonRef\}[\s\S]*?name=\{buttonName\}\s+text=\{t\('/);
  assert.doesNotMatch(jsx, /title=\{open \? undefined/);
  assert.match(jsx, /modeIds\.length \? t\('Add to your message, or choose a mode'\) : t\('Add a file, an image or a prompt template'\)/);
  // Escape (and Tab, and choosing an item) give the focus back to the +
  assert.match(jsx, /menuKeys\(e, \(\) => hide\(true\)\)/);
  assert.match(jsx, /buttonRef\.current\?\.focus\(\)/);
  // hover only for a real mouse: a tap opens it with the click
  assert.match(jsx, /pointerType !== 'mouse'/);
});

test('the message box has one + instead of separate file, image and template buttons', () => {
  const jsx = read('components/InputBar.jsx');
  assert.match(jsx, /<AddMenu\b/);
  assert.doesNotMatch(jsx, /aria-label=\{t\('Attach files'\)\}/);
  assert.doesNotMatch(jsx, /aria-label=\{t\('Ask about an image'\)\}/);
  assert.doesNotMatch(jsx, /aria-label=\{t\('Prompt Templates'\)\}/);
  // the hidden file fields the menu items open are still there
  assert.match(jsx, /ref=\{fileInputRef\}/);
  assert.match(jsx, /ref=\{imageInputRef\}/);
});

test('the menu opens upwards from the inline start (right in Arabic and Persian), the + turns into an x', () => {
  const css = read('components/AddMenu.module.css');
  assert.match(css, /\.popup \{[^}]*bottom: 100%/);
  assert.match(css, /\.popup \{[^}]*inset-inline-start:/);
  assert.doesNotMatch(css, /\.popup \{[^}]*\b(left|right):/);
  assert.match(css, /\.plusOpen \.plusIcon \{[^}]*rotate\(45deg\)/);
  assert.match(css, /prefers-reduced-motion: reduce/);
});

test('the rounded message box draws the focus ring itself, not a square around the field', () => {
  const css = read('components/InputBar.module.css');
  assert.match(css, /\.inputWrapper \.textarea:focus-visible \{[^}]*outline: none !important/);
  assert.match(css, /\.inputWrapper:has\(\.textarea:focus-visible\) \{[^}]*outline: 2px solid/);
  assert.match(css, /\.inputWrapper\.multiline \{[^}]*border-radius/);
});

test("the placeholder reads right-to-left in Arabic and Persian, dots at the left end", () => {
  const jsx = read("components/InputBar.jsx");
  // empty: no dir, so the UI's direction; with text: most of the typed words (tests/typingDirection.test.mjs)
  assert.match(jsx, /dir=\{typed\.dir \|\| undefined\}/);
  const css = read("components/InputBar.module.css");
  assert.match(css, /\.textarea \{[^}]*unicode-bidi: isolate/);
  assert.match(css, /\.textarea\.perLine \{[^}]*unicode-bidi: plaintext/);
  assert.match(css, /\.textarea::placeholder \{[^}]*unicode-bidi: plaintext/);
});

// 2.8.3: the menu of the right mouse button in the main window (page-menu.js)
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const i18n = require('../i18n');
const { pageMenuTemplate, attachPageMenu } = require('../page-menu');

const ALL = { canCut: true, canCopy: true, canPaste: true, canSelectAll: true };
const field = (extra = {}) => ({ isEditable: true, selectionText: '', misspelledWord: '', dictionarySuggestions: [], editFlags: ALL, ...extra });
const roles = (entries) => entries.map((e) => e.role).filter(Boolean);

test('a field has cut, copy, paste and select all; what is not possible is grey', () => {
  const menu = pageMenuTemplate(field({ editFlags: { canPaste: true } }));
  assert.deepEqual(roles(menu), ['cut', 'copy', 'paste', 'selectAll']);
  assert.deepEqual(menu.filter((e) => e.role).map((e) => e.enabled), [false, false, true, false]);
});

test('selected text outside a field can be copied; without a selection there is no menu', () => {
  const at = (selectionText) => pageMenuTemplate({ isEditable: false, selectionText, editFlags: ALL });
  assert.deepEqual(roles(at('Frist')), ['copy']);
  assert.deepEqual(at(' \n'), []);
});

test('a word with a mistake: at most five suggestions on top, a click puts the word there', () => {
  const put = [];
  const menu = pageMenuTemplate(field({ misspelledWord: 'Brif', dictionarySuggestions: ['Brief', 'A&B', 'c', 'd', 'e', 'f'] }), { replace: (w) => put.push(w) });
  assert.deepEqual(menu.slice(0, 6).map((e) => e.label || e.type), ['Brief', 'A&&B', 'c', 'd', 'e', 'separator']);
  menu[0].click();
  menu[1].click();
  assert.deepEqual(put, ['Brief', 'A&B']);
  const none = pageMenuTemplate(field({ misspelledWord: 'xqz' }));
  assert.deepEqual([none[0].label, none[0].enabled], ['No suggestions', false]);
});

test('fully offline there are no suggestions, the rest stays', () => {
  const menu = pageMenuTemplate(field({ misspelledWord: 'Brif', dictionarySuggestions: ['Brief'] }), { offline: true });
  assert.deepEqual(menu.map((e) => e.role || e.type), ['cut', 'copy', 'paste', 'separator', 'selectAll']);
});

test('no developer tools, no reload', () => {
  for (const p of [field({ misspelledWord: 'x' }), { isEditable: false, selectionText: 'x', editFlags: ALL }]) {
    for (const e of pageMenuTemplate(p)) assert.ok(!e.role || ['cut', 'copy', 'paste', 'selectAll'].includes(e.role), e.role);
  }
});

test('the menu opens in the window that was clicked and reads the offline switch at that moment', () => {
  let heard; let offline = false; const shown = []; const put = [];
  const win = { webContents: { on: (name, f) => { assert.equal(name, 'context-menu'); heard = f; }, replaceMisspelling: (w) => put.push(w) } };
  attachPageMenu(win, { isOffline: () => offline, Menu: { buildFromTemplate: (entries) => ({ popup: ({ window }) => { assert.equal(window, win); shown.push(entries); } }) } });
  const word = field({ misspelledWord: 'Brif', dictionarySuggestions: ['Brief'] });
  heard({}, word);
  shown[0][0].click();
  assert.deepEqual(put, ['Brief']);
  offline = true;
  heard({}, word);
  assert.equal(shown[1][0].role, 'cut');
  heard({}, { isEditable: false, selectionText: '', editFlags: {} });
  assert.equal(shown.length, 2, 'nothing to offer: no empty menu');
});

test('the main window has it, in every language', () => {
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8'), /attachPageMenu\(mainWindow, \{ Menu, isOffline: \(\) => guard\.isOffline\(\) \}\);/);
  for (const lang of i18n.LANGUAGES.filter((l) => l !== 'en')) {
    const texts = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'locales', `${lang}.json`), 'utf8'));
    for (const k of ['Cut', 'Copy', 'Paste', 'Select all', 'No suggestions']) assert.ok(texts[k] && texts[k] !== k, `${lang}: ${k}`);
  }
});

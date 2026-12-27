// Chat page F (issue #575): every mode that is on (web task, compare models, terminal) is one coloured chip inside the
// message box with a × that turns it off; Knowledge Base and Web search are two small switches in the box.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { activeModeChips, modeIsOn } from '../src/utils/modeChips.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8').replace(/\r\n/g, '\n');
const folder = { folder: 'C:\\work\\invoice-project', name: 'invoice-project' };

test('one chip per mode that is on, in a fixed order, each with its colour', () => {
  assert.deepEqual(activeModeChips({}), []);
  assert.deepEqual(activeModeChips({ useWebTask: true, compareModel: 'llama3.2:3b', useTerminal: true, terminalFolder: folder }).map((c) => [c.id, c.tone]),
    [['webtask', 'web'], ['compare', 'compare'], ['terminal', 'terminal']]);
  assert.equal(activeModeChips({ compareModel: 'llama3.2:3b' })[0].model, 'llama3.2:3b');
  assert.equal(activeModeChips({ useTerminal: true, terminalFolder: folder })[0].folder, 'invoice-project');
});

test('the compare chip is there while the second model is picked; the terminal only with a folder', () => {
  assert.deepEqual(activeModeChips({ comparePicking: true }), [{ id: 'compare', tone: 'compare', picking: true }]);
  // a chosen model wins over the picker
  assert.equal(activeModeChips({ comparePicking: true, compareModel: 'm' })[0].picking, undefined);
  assert.deepEqual(activeModeChips({ useTerminal: true, terminalFolder: null }), []);
  assert.deepEqual(activeModeChips({ useTerminal: false, terminalFolder: folder }), []);
  assert.equal(modeIsOn('terminal', { useTerminal: true, terminalFolder: folder }), true);
  assert.equal(modeIsOn('webtask', { useTerminal: true, terminalFolder: folder }), false);
});

test('the chips are inside the box above the text, names isolated, × of 24 px with a name', () => {
  const bar = read('components/InputBar.jsx');
  const box = bar.slice(bar.indexOf('<div className={`${styles.inputWrapper}'));
  assert.ok(box.indexOf('<ModeChips') < box.indexOf('<textarea'), 'chips above the text');
  assert.ok(box.indexOf('<textarea') < box.indexOf('className={styles.boxRow}'), 'the row of + and switches under the text');
  const chips = read('components/ModeChips.jsx');
  assert.match(chips, /<bdi>\{chip\.model\}<\/bdi>/);
  assert.match(chips, /<bdi>\{chip\.folder\}<\/bdi>/);
  const css = read('components/InputBar.module.css');
  assert.match(css, /\.chipX \{[^}]*width: 24px;[^}]*height: 24px;/);
  // logical properties only: right-to-left needs no rule of its own
  assert.match(css, /\.modeChip \{[^}]*padding-inline: 10px 3px;/);
  assert.doesNotMatch(css, /\.(modeChip|switch|knob|track) \{[^}]*\b(left|right|margin-left|margin-right|padding-left|padding-right):/);
});

test('the switches: knob at the inline start when off, at the inline end when on', () => {
  const css = read('components/InputBar.module.css');
  assert.match(css, /\.knob \{[^}]*inset-inline-start: 2px;/);
  assert.match(css, /\.switch\[aria-checked="true"\] \.knob \{ inset-inline-start: 14px; \}/);
  assert.match(css, /\.switch:disabled \{/);
  // narrow windows (a phone, 400 % zoom): icon and knob, the words stay for screen readers
  assert.match(css, /\.switchLabel \{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset\(50%\)/);
});

test('the new texts are in every UI language', () => {
  const keys = ['Modes', 'Turn off web task', 'Add to your message, or choose a mode',
    'Lucy does the task on websites in her own browser and asks before buying or sending.',
    'Ask a second model on this computer and see both answers.', 'Works in one folder you choose and asks before every change.',
    'Search the Knowledge Base folders for the answer', 'Search the web for the answer', 'Show the terminal in the + menu'];
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const cat = JSON.parse(read(`i18n/${lang}.json`));
    for (const k of keys) assert.ok(cat[k] && (cat[k] !== k || (lang === 'fr' && k === 'Modes')), `${lang}: ${k}`); // French "Modes" is the same word
  }
  const fa = JSON.parse(read('i18n/fa.json'));
  for (const k of keys) assert.doesNotMatch(fa[k], /[\u064A\u0643]/, `fa: Persian yeh and keheh in ${k}`);
});

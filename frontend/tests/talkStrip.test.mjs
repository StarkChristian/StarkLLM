// Talk mode as a compact strip like the message box (owner's feedback, 30 Dec 2026): the button and the step on one
// line, the AI notice as one short line, the options in a "Talk settings" popover and in Settings.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { saveTalkSettings, talkSettings, TALK_SETTINGS_EVENT } from '../src/utils/voiceTurn.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const PANEL = read('../src/components/TalkPanel.jsx');
const OPTIONS = read('../src/components/TalkOptions.jsx');
const CSS = read('../src/components/TalkPanel.module.css');
const HOOK = read('../src/hooks/useTalkMode.js');
const DICTATION = read('../src/components/DictationLanguages.jsx');
const rule = (name) => CSS.slice(CSS.indexOf(`${name} {`), CSS.indexOf('}', CSS.indexOf(`${name} {`)));

test('the strip is as wide as the message box and drawn like it, in the size of its switches', () => {
  const panel = rule('.panel');
  assert.match(panel, /max-width: var\(--chat-col, 780px\);/, 'the width of the message box');
  assert.match(panel, /border-radius: var\(--chat-box-radius, 20px\);/);
  assert.match(panel, /border: 1px solid var\(--field-edge/);
  assert.match(panel, /background-color: var\(--input-bg/);
  assert.match(panel, /font-size: 0\.82rem;/, 'as the Knowledge Base and Web Search switches');
  assert.doesNotMatch(panel, /border: 2px/, 'no frame of its own');
  assert.match(rule('.row'), /align-items: center;/, 'one line');
  assert.match(rule('.talk'), /min-height: 32px;/, 'the height of the switches, not a large button');
});

test('the strip mirrors for Arabic and Persian: logical sides only, the popover at the inline end', () => {
  assert.doesNotMatch(CSS, /(margin|padding|border)-(left|right)|\b(left|right):/);
  assert.match(rule('.popover'), /inset-inline-end: 0;/);
  assert.match(rule('.popover'), /inset-block-end: calc\(100% \+ 6px\);/, 'opens upwards, over the chat');
});

test('the options are not in the strip itself but in a popover behind a gear, and in Settings', () => {
  assert.doesNotMatch(PANEL, /type="checkbox"/, 'no checkbox in the strip');
  assert.match(PANEL, /aria-expanded=\{optionsOpen\} aria-controls=\{optionsId\}/, 'a disclosure a screen reader announces');
  assert.match(PANEL, /aria-label=\{t\('Talk settings'\)\}/);
  assert.match(PANEL, /\{optionsOpen && \(\s*<div ref=\{popover\} id=\{optionsId\} className=\{styles\.popover\} role="group" aria-label=\{t\('Talk settings'\)\}>/);
  assert.match(PANEL, /<TalkOptions settings=\{settings\} change=\{change\}/);
  for (const text of ['Tap to start and stop', 'Send when I stop speaking', 'Always confirm before sending', 'Read answers aloud', 'Interrupt by speaking', 'Show the words while I speak']) {
    assert.ok(OPTIONS.includes(`t('${text}')`), text);
  }
  assert.match(DICTATION, /<h3 className=\{styles\.label\}>\{t\('Talk settings'\)\}<\/h3>\s*<TalkSettings \/>/);
});

test('Esc closes the popover first and puts the focus back on its gear; a click elsewhere closes it', () => {
  assert.match(PANEL, /if \(e\.key === 'Escape' && optionsOpen\) \{[^}]*setOptionsOpen\(false\);\s*gear\.current\?\.focus\(\);\s*return;/);
  assert.ok(PANEL.indexOf("e.key === 'Escape' && optionsOpen") < PANEL.indexOf("if (step === 'idle') onClose(); else cancel();"));
  assert.match(PANEL, /document\.addEventListener\('pointerdown', away\)/);
  assert.match(PANEL, /return \(\) => document\.removeEventListener\('pointerdown', away\);/);
});

test('the AI notice is one short line, and the note about the voice moved into the popover', () => {
  assert.equal((PANEL.match(/className=\{styles\.notice\}/g) || []).length, 2, 'the notice, and the reminder only after a pause');
  assert.doesNotMatch(PANEL, /styles\.privacy/);
  assert.ok(OPTIONS.includes("t('Your voice is written down on this computer and is not kept. The conversation is saved like a typed chat.')"));
  assert.match(rule('.panel > .notice'), /color: var\(--text-secondary/);
});

test('Settings and the strip show the same settings: a change in one is read again by the other', () => {
  const store = new Map();
  const fake = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
  const heard = [];
  const before = globalThis.dispatchEvent;
  globalThis.dispatchEvent = (e) => heard.push(e.type);
  try {
    saveTalkSettings({ tap: true, voice: false, confirm: true }, fake);
  } finally {
    if (before) globalThis.dispatchEvent = before; else delete globalThis.dispatchEvent;
  }
  assert.deepEqual(heard, [TALK_SETTINGS_EVENT]);
  assert.deepEqual(talkSettings(fake), { tap: true, voice: false, confirm: true });
  assert.match(HOOK, /window\.addEventListener\(TALK_SETTINGS_EVENT, again\);/);
  assert.match(HOOK, /const again = \(\) => \{ const saved = talkSettings\(\); shown\.current\.settings = saved; setSettings\(saved\); \};/);
  assert.match(OPTIONS, /export function TalkSettings\(\) \{[\s\S]*saveTalkSettings\(merged\);/);
});

test('"Talk settings" is said in every language', () => {
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh']) {
    const words = JSON.parse(read(`../src/i18n/${code}.json`));
    assert.ok(words['Talk settings'] && words['Talk settings'] !== 'Talk settings', code);
  }
});

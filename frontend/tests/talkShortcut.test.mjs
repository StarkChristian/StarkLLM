// Ctrl+Shift+Space opens Talk mode (docs/design/live-voice.md section 10: a shortcut, shown in the tip and the list).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isTalkKey, shortcutText } from '../src/utils/shortcuts.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const key = (extra = {}) => ({ key: ' ', code: 'Space', ctrlKey: true, metaKey: false, shiftKey: true, altKey: false, repeat: false, ...extra });

test('Ctrl+Shift+Space, on a Mac command+shift+space, and nothing else', () => {
  assert.equal(isTalkKey(key()), true);
  assert.equal(isTalkKey(key({ ctrlKey: false, metaKey: true })), true, 'the command key on a Mac');
  assert.equal(isTalkKey(key({ key: '\u00a0' })), true, 'the place of the key counts, not the character');
  for (const other of [{ shiftKey: false }, { ctrlKey: false }, { altKey: true }, { repeat: true }, { code: 'KeyS', key: 's' }]) {
    assert.equal(isTalkKey(key(other)), false, JSON.stringify(other));
  }
});

test('the shortcut opens Talk, or gives the hold button the focus when Talk is open; never behind a dialog', () => {
  const bar = read('../src/components/InputBar.jsx');
  assert.match(bar, /if \(!isTalkKey\(e\) \|\| document\.querySelector\('\[aria-modal="true"\]'\)\) return;/);
  assert.match(bar, /if \(talking\) \{ setTalkFocus\(\(n\) => n \+ 1\); return; \}/);
  assert.match(bar, /if \(isRecording \|\| isTranscribing\) cancelRecording\(\);\s+\/\/ one microphone at a time\s+setTalking\(true\);/);
  assert.match(bar, /document\.removeEventListener\('keydown', onKey\)/);
  assert.match(bar, /<TalkPanel talk=\{talk\} focusAsk=\{talkFocus\}/);
  const panel = read('../src/components/TalkPanel.jsx');
  assert.match(panel, /useEffect\(\(\) => \{ if \(focusAsk\) button\.current\?\.focus\(\); \}, \[focusAsk\]\);/);
});

test('shown in the tip of the Talk button and in the list of shortcuts, in every language', () => {
  const bar = read('../src/components/InputBar.jsx');
  assert.match(bar, /name=\{t\('Talk'\)\}\s+shortcut=\{shortcutText\(t\('Ctrl\+Shift\+Space'\)\)\}/);
  assert.equal(shortcutText('Strg+Umschalt+Leertaste', true), '\u2318Umschalt+Leertaste', 'on a Mac the command key');
  const list = read('../src/components/SettingsShortcuts.jsx');
  assert.match(list, /\{ keys: \[keyName\('Ctrl'\), 'Shift', 'Space'\], desc: t\('Talk with StarkLLM'\) \}/);
  for (const code of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const words = JSON.parse(read(`../src/i18n/${code}.json`));
    for (const k of ['Ctrl+Shift+Space', 'Talk with StarkLLM']) assert.ok(words[k], `${code}: ${k}`);
  }
});

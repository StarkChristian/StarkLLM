// Chat page F (issue #575): the terminal is in the "+" menu only after "Show the terminal in the + menu" was turned on
// in Settings › Privacy and permissions; off (the default) also turns a terminal that is on in the chat off.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { terminalEnabled, setTerminalEnabled, TERMINAL_SETTING_KEY } from '../src/utils/terminalSetting.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8').replace(/\r\n/g, '\n');
const memory = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };

test('off by default, on and off again', () => {
  const s = memory();
  assert.equal(terminalEnabled(s), false);
  setTerminalEnabled(true, s);
  assert.equal(s.getItem(TERMINAL_SETTING_KEY), '1');
  assert.equal(terminalEnabled(s), true);
  setTerminalEnabled(false, s);
  assert.equal(terminalEnabled(s), false);
  assert.equal(s.getItem(TERMINAL_SETTING_KEY), null);
});

test('a storage that fails (a private window) means off, and nothing throws', () => {
  const broken = { getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); }, removeItem() { throw new Error('denied'); } };
  assert.equal(terminalEnabled(broken), false);
  assert.doesNotThrow(() => setTerminalEnabled(true, broken));
  assert.equal(terminalEnabled(), false); // no localStorage in node
});

test('off forces the terminal of the chat off, and the + menu shows it only when on', () => {
  const app = read('App.jsx');
  assert.match(app, /const \[terminalOn, setUseTerminal\] = useState\(false\); const useTerminal = terminalOn && terminalEnabled\(\);/);
  assert.match(read('components/InputBar.jsx'), /if \(webTaskAvailable && onChooseTerminalFolder && terminalEnabled\(\)\) \{\s*modes\.terminal = /);
});

test('the setting is a labelled checkbox in Settings › Privacy and permissions, translated', () => {
  const panel = read('components/PrivacyPanel.jsx');
  assert.match(panel, /<input type="checkbox" checked=\{terminalShown\} onChange=\{\(e\) => \{ setTerminalEnabled\(e\.target\.checked\); setTerminalShown\(e\.target\.checked\); \}\} \/>\s*\{t\('Show the terminal in the \+ menu'\)\}/);
  const key = 'The terminal works in one project folder you choose and asks before every change of a file and every command. Off: the terminal does not appear in the message box.';
  assert.ok(panel.includes(key));
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const cat = JSON.parse(read(`i18n/${lang}.json`));
    assert.ok(cat[key] && cat[key] !== key, `${lang}`);
  }
});

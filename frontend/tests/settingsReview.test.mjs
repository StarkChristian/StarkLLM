// What the second look at the settings pages found (December 2026): fields the browser drew, pale texts, double headings.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { declared, parse, value } from './themeColours.mjs';

const read = (f) => readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8');

test('a field without a class of its own has the look of the theme', () => {
  const css = read('Settings.module.css');
  const rule = css.match(/:where\(\.content\) input:where\(([^{]*)\{([^}]*)\}/);
  assert.ok(rule, 'the rule for plain fields is missing');
  for (const kind of [':not([type])', '"text"', '"password"', '"number"', 'select', 'textarea']) assert.ok(rule[1].includes(kind), kind);
  assert.match(rule[2], /background: var\(--/);
  assert.match(rule[2], /color: var\(--text-primary\)/);
});

test('messages take their colour from the theme, never a fixed light green or red', () => {
  for (const f of ['ProtectionSettings.jsx', 'EncryptedBackupSettings.jsx', 'AutomaticBackupSettings.jsx', 'BackupRestoreSettings.jsx', 'PhoneSettings.jsx', 'McpServers.jsx', 'ConnectionsPanel.jsx']) {
    assert.doesNotMatch(read(f), /\? '#22c55e' : '#ef4444'/, f);
    assert.doesNotMatch(read(f), /\bcolor: 'var\(--danger\)'/, f);
  }
  for (const f of ['WatchedFolders.module.css', 'MailImportSettings.module.css', 'PrivacyPanel.module.css', 'OtherAppsPanel.module.css']) {
    assert.match(read(f), /\.error \{[^}]*color: var\(--danger-text/, f);
  }
});

test('red text is readable on the raised cards of the default dark theme', () => {
  const vars = declared('doodle-night');
  const rgb = (name) => parse(value(vars, name)).slice(0, 3);
  const lum = (c) => c.map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
  const card = lum([0x2c, 0x39, 0x3f]);   // the entry of a folder or mailbox, as drawn
  assert.ok((lum(rgb('danger-text')) + 0.05) / (card + 0.05) >= 4.5);
});

test('a paused web task is not faded', () => {
  assert.doesNotMatch(read('PrivacyPanel.module.css'), /\.paused \{[^}]*opacity/);
});

test('boxes that scroll sideways can be reached with the keyboard', () => {
  for (const [box] of read('PrivacyPanel.jsx').matchAll(/<div className=\{styles\.tableWrap\}[^>]*>/g)) assert.match(box, /tabIndex=\{0\}/);
  assert.match(read('OtherAppsPanel.jsx'), /<pre className=\{styles\.code\} tabIndex=\{0\}>/);
});

test('Phone and Account do not repeat the heading of their page', () => {
  assert.doesNotMatch(read('PhoneSettings.jsx'), /<h2>\{t\('Phone'\)\}/);
  assert.doesNotMatch(read('Settings.jsx'), /<h2>\{t\('Account Settings'\)\}/);
});

test('the scheduled web tasks use the same state in every drawing, also without the desktop app', () => {
  const code = read('ScheduledWebTasks.jsx');
  const leaves = code.indexOf('return null;');
  assert.ok(leaves > 0 && code.lastIndexOf('useState(') < leaves && code.lastIndexOf('useEffect(') < leaves, 'a hook after the first return');
});

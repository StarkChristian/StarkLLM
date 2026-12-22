// #696: the button "Open the browser" above the menu: when it is there, and what it says.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { browserButtonState } from '../src/utils/browserButton.js';
import { webTaskBridge } from '../src/utils/webTask.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const bridge = { openBrowser() {} };

test('only where the browser window exists', () => {
  assert.equal(browserButtonState({ bridge: null }), 'none');
  assert.equal(browserButtonState({ bridge: {} }), 'none', 'an older desktop app without the call');
  assert.equal(browserButtonState({ bridge }), 'ready');
  // a Mac: the desktop app is there, web tasks are off
  globalThis.window = { starkllmDesktop: { webTask: { ...bridge, available: false } } };
  try { assert.equal(browserButtonState({ bridge: webTaskBridge() }), 'none'); } finally { delete globalThis.window; }
});

test('offline it stays and says so, also while a task still waits', () => {
  assert.equal(browserButtonState({ bridge, offline: true }), 'offline');
  assert.equal(browserButtonState({ bridge, offline: true, task: { chatId: 1, waiting: true } }), 'offline');
});

test('it says that Lucy needs the user; a terminal task is not Lucy', () => {
  assert.equal(browserButtonState({ bridge, task: { chatId: 1, waiting: true } }), 'needs-you');
  assert.equal(browserButtonState({ bridge, task: { chatId: 1, waiting: false } }), 'ready');
  assert.equal(browserButtonState({ bridge, task: { chatId: 1, waiting: true, terminal: true } }), 'ready');
});

test('in the sidebar above the menu, on every page; no yes or no in it', () => {
  const sidebar = read('../src/components/Sidebar.jsx');
  assert.ok(sidebar.indexOf('<BrowserButton ') > 0 && sidebar.indexOf('<BrowserButton ') < sidebar.indexOf('<nav className={styles.nav}'));
  assert.match(read('../src/App.jsx'), /offline=\{offline\} webTask=\{webTaskBusy\}/);
  const button = read('../src/components/BrowserButton.jsx');
  assert.doesNotMatch(button, /\.reply\(|\.start\(|\.resume\(/, 'a question is answered in the chat card only');
  assert.match(button, /aria-describedby/);
});

// On a Mac web tasks and the terminal are off (desktop/platform-features.js): no switch works, and the page says so.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { webTaskBridge, webTasksOffHere, chatRoute } from '../src/utils/webTask.js';

const withBridge = (webTask, fn) => {
  globalThis.window = { starkllmDesktop: { webTask } };
  try { return fn(); } finally { delete globalThis.window; }
};

test('a bridge that is switched off counts as none, and the page knows why', () => {
  withBridge({ available: false, start() {} }, () => {
    assert.equal(webTaskBridge(), null);
    assert.equal(webTasksOffHere(), true);
    assert.equal(chatRoute({ bridge: webTaskBridge(), useWebTask: true, useTerminal: true, terminalFolder: { folder: '/x' } }), 'chat');
  });
  const older = { start() {} }; // a desktop app without the field: as before
  withBridge(older, () => { assert.equal(webTaskBridge(), older); assert.equal(webTasksOffHere(), false); });
  assert.equal(webTaskBridge(), null); // a browser
  assert.equal(webTasksOffHere(), false);
});

test('the message box says it', () => {
  const src = fs.readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(src, /webTasksOffHere\(\) && \(/);
  assert.match(src, /Web tasks and the terminal are not available on the Mac yet\./);
});

// A web task of a temporary chat (frontend hooks/useTemporaryChat.js): the pages it opens never go into the history of
// the window, and closing the chat ends its running task. The preload passes both through.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const b = require('../browser-core');

const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');

test('a page opened by a task of a temporary chat is not kept in the history; other pages are', () => {
  const p = b.createProfile({ now: () => 1000 });
  assert.equal(p.visit('https://bank.example/login', 'Bank', true, true), null);
  assert.deepEqual(p.history(), []);
  p.visit('https://www.aachen.de/', 'Stadt Aachen', true);
  assert.deepEqual(p.history().map((h) => h.url), ['https://www.aachen.de/']);
  assert.equal(p.visit('https://bank.example/account', 'Bank', true, true), null);
  assert.deepEqual(p.history().map((h) => h.url), ['https://www.aachen.de/']);
});

test('the window marks the task of a temporary chat and asks the history to skip its tab', () => {
  const w = read('webtask.js');
  assert.match(w, /temporary: opts\.temporary === true/);
  const skips = w.match(/visit\([^;]*Boolean\(current && current\.temporary && current\.tabId === id\)\)/g) || [];
  assert.equal(skips.length, 2, 'both ways a page changes: a new page and a change inside the page');
  assert.match(w, /ipcMain\.handle\('webtask:temporary-closed'[^\n]*current\.temporary[^\n]*stopTask\(\)/);
});

test('the preload passes the temporary mark and the close', () => {
  const p = read('preload.js');
  assert.match(p, /temporary: Boolean\(opts && opts\.temporary\)/);
  assert.match(p, /temporaryClosed: \(\) => ipcRenderer\.invoke\('webtask:temporary-closed'\)/);
});

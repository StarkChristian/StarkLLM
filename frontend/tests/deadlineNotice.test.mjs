// A click on a deadline notice of the desktop app (desktop/deadline-notice.js) opens the inbox on its deadlines tab,
// also when the inbox is open already; the switch is in Settings > Answers and AI model.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { deadlineBridge, openDeadlines } from '../src/utils/deadlineNotice.js';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('a click opens the deadlines tab of the inbox, made new', () => {
  const store = new Map();
  const storage = { setItem: (k, v) => store.set(k, v) };
  const log = [];
  openDeadlines({ show: (v) => log.push(['show', v]), again: () => log.push(['again']) }, storage);
  assert.equal(store.get('starkllm_inbox_tab'), 'deadlines');
  assert.deepEqual(log, [['again'], ['show', 'inbox']]);
  // the inbox reads the same key when it is made
  assert.match(read('components/Inbox.jsx'), /sessionStorage\.getItem\('starkllm_inbox_tab'\)/);
  assert.match(read('App.jsx'), /<Inbox key=\{inboxKey\}/);
  assert.match(read('App.jsx'), /useDeadlineNotice\(\{ show: setActiveView, again: /);
});

test('only in the desktop app: no bridge in a browser', () => {
  assert.equal(deadlineBridge({}), null);
  const bridge = { get: () => {}, set: () => {}, onOpen: () => {} };
  assert.equal(deadlineBridge({ starkllmDesktop: { deadlineNotices: bridge } }), bridge);
});

test('the switch is drawn in Settings and stored by the desktop app', () => {
  const page = read('components/SettingsAnswers.jsx');
  assert.match(page, /<SettingRow id="deadline-notice"/);
  assert.match(page, /deadlineBridge\(\)\?\.set\(on\)/);
});

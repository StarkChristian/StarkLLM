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
  openDeadlines({ show: (v) => log.push(['show', v]), again: () => log.push(['again']) }, null, storage);
  assert.equal(store.get('starkllm_inbox_tab'), 'deadlines');
  assert.deepEqual(log, [['again'], ['show', 'inbox']]);
  // the inbox reads the same key when it is made
  assert.match(read('components/Inbox.jsx'), /sessionStorage\.getItem\('starkllm_inbox_tab'\)/);
  assert.match(read('App.jsx'), /<Inbox key=\{inboxKey\}/);
  assert.match(read('App.jsx'), /useDeadlineNotice\(\{ show: setActiveView, again: .*select: handleSelectWorkspace, workspaces, activeWorkspaceId/);
});

test('the workspace of the most urgent deadline opens first, then its deadline list', () => {
  const workspaces = [{ id: 3, name: 'Home' }, { id: 9, name: 'Work' }];
  const run = (activeWorkspaceId, place) => {
    const log = [];
    openDeadlines({ show: (v) => log.push(['show', v]), again: () => log.push(['again']), select: (ws) => log.push(['select', ws.id]), workspaces, activeWorkspaceId }, place, { setItem: () => {} });
    return log;
  };
  assert.deepEqual(run(3, { workspaceId: 9 }), [['select', 9], ['again'], ['show', 'inbox']]);
  assert.deepEqual(run(9, { workspaceId: 9 }), [['again'], ['show', 'inbox']]);          // open already
  assert.deepEqual(run(3, { workspaceId: 42 }), [['again'], ['show', 'inbox']]);         // gone, or another account
  assert.deepEqual(run(3, { workspaceId: null }), [['again'], ['show', 'inbox']]);       // knowledge base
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

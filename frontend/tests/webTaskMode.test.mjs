// 2.7.0 rc1 test (§50): after a web task the chat stayed in task mode although "Web task" showed off, and the stop
// button stayed for 40 minutes after the task's window was closed; only a restart helped.
import test from 'node:test';
import assert from 'node:assert/strict';
import { chatRoute, toggledWebTask, busyHere, isEventOf, reduceWebTask, initialWebTask } from '../src/utils/webTask.js';

const bridge = {};

test('only the switches decide whether a question goes to the task runner', () => {
  assert.equal(chatRoute({ bridge, useWebTask: true, offline: false }), 'task');
  assert.equal(chatRoute({ bridge, useWebTask: false, offline: false }), 'chat');
  assert.equal(chatRoute({ bridge, useWebTask: true, offline: true }), 'chat');
  assert.equal(chatRoute({ bridge: null, useWebTask: true, offline: false }), 'chat');
  const folder = { folder: '/p', name: 'p' };
  assert.equal(chatRoute({ bridge, useWebTask: false, useTerminal: true, terminalFolder: folder }), 'task');
  assert.equal(chatRoute({ bridge, useWebTask: false, useTerminal: true, terminalFolder: null }), 'chat');
  assert.equal(chatRoute({ bridge, useWebTask: false, useTerminal: false, terminalFolder: folder }), 'chat');
});

test('turning "Web task" off turns the terminal off too: no task mode is left on', () => {
  const off = toggledWebTask({ useWebTask: true, useTerminal: true });
  assert.deepEqual(off, { useWebTask: false, useTerminal: false });
  assert.equal(chatRoute({ bridge, ...off, terminalFolder: { folder: '/p' } }), 'chat');
  assert.deepEqual(toggledWebTask({ useWebTask: false, useTerminal: true }), { useWebTask: true, useTerminal: true });
  assert.deepEqual(toggledWebTask({ useWebTask: false, useTerminal: false }), { useWebTask: true, useTerminal: false });
});

test('a running task makes only its own chat busy', () => {
  assert.equal(busyHere({ generating: false, task: null, activeChatId: 4 }), false);
  assert.equal(busyHere({ generating: true, task: null, activeChatId: 4 }), true);
  assert.equal(busyHere({ generating: false, task: { chatId: 4 }, activeChatId: 4 }), true);
  assert.equal(busyHere({ generating: false, task: { chatId: '4' }, activeChatId: 4 }), true);
  // a new chat, or another one: usable while the task waits for the user
  assert.equal(busyHere({ generating: false, task: { chatId: 4 }, activeChatId: 9 }), false);
  assert.equal(busyHere({ generating: false, task: { chatId: 4 }, activeChatId: null }), false);
  // a task without a chat (no workspace chat could be made): busy everywhere until it ends
  assert.equal(busyHere({ generating: false, task: { chatId: null }, activeChatId: 9 }), true);
});

test('a closed window takes the question away; the late end of a task that was let go is not this task\'s end', () => {
  let s = reduceWebTask(initialWebTask('t'), { type: 'started' });
  s = reduceWebTask(s, { type: 'ask', qid: 'q1', ask: 'handoff', text: 'Password' });
  s = reduceWebTask(s, { type: 'paused' });
  s = reduceWebTask(s, { type: 'window-closed' });
  assert.equal(s.ask, null);
  assert.equal(s.paused, false);
  assert.equal(reduceWebTask(s, { type: 'ended' }).status, 'error');
  assert.equal(isEventOf('t2', { id: 't1', type: 'ended' }), false);
  assert.equal(isEventOf('t2', { id: 't2', type: 'ended' }), true);
  assert.equal(isEventOf('', { id: 't1', type: 'started' }), true);
  assert.equal(isEventOf('t2', { type: 'ended' }), true);
});

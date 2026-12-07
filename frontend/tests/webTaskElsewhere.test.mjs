// 2.7.0 rc2 test (§51): a web task that waited for an answer was left with "New chat". It went on with no control
// anywhere, and every later web task only said "A web task is already running" until StarkLLM was restarted.
// Now a bar above every other chat shows the running task with "Stop" (and the way back to its chat).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { webTaskElsewhere, busyHere } from '../src/utils/webTask.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const app = fs.readFileSync(path.join(src, 'App.jsx'), 'utf8').replace(/\r\n/g, '\n');
const banner = fs.readFileSync(path.join(src, 'components', 'WebTaskBanner.jsx'), 'utf8').replace(/\r\n/g, '\n');

test('a task waiting in the chat that was left with "New chat" is shown, with its chat, in the new chat', () => {
  const task = { chatId: 7, waiting: true };
  assert.deepEqual(webTaskElsewhere({ task, activeChatId: 9 }), { waiting: true, chatId: 7, stray: false, terminal: false });
  assert.deepEqual(webTaskElsewhere({ task, activeChatId: null }), { waiting: true, chatId: 7, stray: false, terminal: false }, 'a new chat before its first message');
  assert.equal(webTaskElsewhere({ task: { chatId: 7 }, activeChatId: 9 }).waiting, false, 'a task that runs');
});

test('the task\'s own chat has its stop button, not the bar', () => {
  assert.equal(webTaskElsewhere({ task: { chatId: 7, waiting: true }, activeChatId: 7 }), null);
  assert.equal(webTaskElsewhere({ task: { chatId: 7 }, activeChatId: '7' }), null, 'whatever type the id has');
  assert.equal(busyHere({ generating: false, task: { chatId: 7 }, activeChatId: 7 }), true);
  // a task without a chat holds the stop button in every chat
  assert.equal(webTaskElsewhere({ task: { chatId: null }, activeChatId: 9 }), null);
  assert.equal(busyHere({ generating: false, task: { chatId: null }, activeChatId: 9 }), true);
});

test('a task the page does not know ("busy" from the desktop app) can be stopped from the bar', () => {
  assert.deepEqual(webTaskElsewhere({ task: null, stray: true, activeChatId: 3 }), { waiting: false, chatId: null, stray: true, terminal: false });
  assert.equal(webTaskElsewhere({ task: null, stray: false, activeChatId: 3 }), null);
});

test('the chat shows the bar, and its Stop ends the running task', () => {
  assert.match(app, /<WebTaskBanner task=\{webTaskBusy\} stray=\{strayWebTask\} activeChatId=\{activeChatId\}/);
  assert.match(app, /onOpen=\{\(chatId\) => loadChat\(chatId\)\} onStop=\{handleStopWebTaskElsewhere\}/);
  const stop = app.slice(app.indexOf('const handleStopWebTaskElsewhere'), app.indexOf('// ── Global Search Navigation'));
  assert.match(stop, /bridge\.stop\(\);/);
  assert.match(stop, /if \(webTaskStopRef\.current\) webTaskStopRef\.current\(\);/, 'the chat stops waiting after the grace time');
  assert.match(stop, /setStrayWebTask\(false\)/);
  // "busy" from the desktop app makes the bar show
  assert.match(app, /if \(r && r\.error === 'busy'\) setStrayWebTask\(true\);/);
  assert.match(banner, /onClick=\{onStop\}/);
  assert.match(banner, /t\('Stop the web task'\)/);
});

test('the bar knows when the task waits for an answer', () => {
  const update = app.slice(app.indexOf('const updateWebTask'), app.indexOf('const setWebTaskContent'));
  assert.match(update, /const waiting = Boolean\(live\.card\.webTask && live\.card\.webTask\.ask\);/);
  assert.match(update, /setWebTaskBusy\(b => \(b && Boolean\(b\.waiting\) !== waiting \? \{ \.\.\.b, waiting \} : b\)\);/);
});

test('the bar\'s texts are translated', () => {
  const keys = ['A web task is still running.', 'A web task in another chat is waiting for your answer.', 'A web task is running in another chat.', 'Go to the web task', 'Stop the web task'];
  const dir = path.join(src, 'i18n');
  for (const f of fs.readdirSync(dir).filter((x) => x.endsWith('.json'))) {
    const d = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
    for (const k of keys) assert.ok(d[k] && d[k] !== k, `${f}: ${k}`);
  }
});

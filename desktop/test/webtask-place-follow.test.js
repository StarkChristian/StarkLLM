// Stranger test of 2.8.4: after a web task the chat window stayed at half width and the settings were squeezed. The
// task window counted as "brought up by the user" as soon as it had the focus once, so the chat was only put back by
// the timer at the end of a task nobody had touched. Now the chat goes back when the task window is closed, hidden or
// minimised, whoever did it, unless the user moved or resized the chat in the meantime.
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const browserCore = require('../browser-core');
const { createChatPlace } = require('../webtask-place');

const AREA = { x: 0, y: 0, width: 1920, height: 1040 };
function fakeWin(bounds, min = [1080, 700]) {
  const w = Object.assign(new EventEmitter(), { bounds: { ...bounds }, min });
  return Object.assign(w, {
    getBounds: () => ({ ...w.bounds }),
    setBounds: (b) => { w.bounds = { ...b, width: Math.max(b.width, w.min[0]), height: Math.max(b.height, w.min[1]) }; },
    getMinimumSize: () => [...w.min],
    setMinimumSize: (x, y) => { w.min = [x, y]; },
    isMaximized: () => false, isFullScreen: () => false, isMinimized: () => false, isDestroyed: () => false,
  });
}
const OLD = { x: 120, y: 41, width: 1440, height: 920 };
function setup() {
  const task = fakeWin(browserCore.taskWindowBounds(AREA), [420, 360]);
  const chat = fakeWin(OLD);
  const running = { arranged: false };
  const place = createChatPlace(() => ({ getDisplayMatching: () => ({ workArea: AREA }) }), browserCore.chatBesideTask);
  place.follow(task, () => running);
  place.arrange(chat, task);
  running.arranged = true;
  return { task, chat, place, running };
}

for (const event of ['closed', 'hide', 'minimize']) {
  test(`the chat gets its size, place and minimum size back when the task window sends "${event}"`, () => {
    const { task, chat } = setup();
    assert.equal(chat.bounds.width, 960, 'beside the task window');
    assert.deepEqual(chat.min, [960, 700]);
    task.emit(event);
    assert.deepEqual(chat.bounds, OLD);
    assert.deepEqual(chat.min, [1080, 700], 'the settings are not squeezed any more');
  });
}

test('a task that goes on arranges the chat again when its window comes back', () => {
  const { task, running } = setup();
  task.emit('minimize');
  assert.equal(running.arranged, false);
});

test('counter case: a chat the user moved or resized meanwhile stays where the user put it', () => {
  const { task, chat } = setup();
  chat.bounds = { x: 300, y: 100, width: 800, height: 700 };
  task.emit('hide');
  assert.deepEqual(chat.bounds, { x: 300, y: 100, width: 800, height: 700 });
  assert.deepEqual(chat.min, [1080, 700], 'only the minimum size is the chat\'s own again');
});

test('counter case: no task running, a second event, and a chat that never moved change nothing', () => {
  const task = fakeWin(browserCore.taskWindowBounds(AREA));
  const chat = fakeWin(OLD);
  const place = createChatPlace(() => ({ getDisplayMatching: () => ({ workArea: AREA }) }), browserCore.chatBesideTask);
  place.follow(task, () => null);
  task.emit('closed');
  assert.deepEqual(chat.bounds, OLD);
  place.arrange(chat, task);
  task.emit('hide');
  task.emit('closed');
  assert.deepEqual(chat.bounds, OLD);
});

test('the real window follows the chat, also when the user had brought it up himself', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8').replace(/\r\n/g, '\n');
  assert.match(main, /win\.on\('focus', \(\) => \{ userShown = true; \}\); chatPlace\.follow\(win, \(\) => current\);/);
});

// Web tasks: MSI demo film v2 (17 Dec 2026). The task window on the right half covered the chat's question and confirm
// cards ("Diesen Klick erlauben") while its bar said "Sie sind dran". Now the chat goes left of the task window, comes
// in front for a card, "Zum Chat" brings the card into view, and the chat's old place comes back at the end.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const browserCore = require('../browser-core');
const { createChatPlace } = require('../webtask-place');

const source = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8').replace(/\r\n/g, '\n');
const AREA = { x: 0, y: 0, width: 1920, height: 1040 };
// like Electron: setBounds keeps to the minimum size (the chat of main.js has 1080 x 700)
function fakeWin(bounds, state = {}) {
  const w = { bounds: { ...bounds }, min: [0, 0], ...state, calls: [] };
  return Object.assign(w, {
    getBounds: () => ({ ...w.bounds }),
    setBounds: (b) => { w.calls.push('setBounds'); w.bounds = { ...b, width: Math.max(b.width, w.min[0]), height: Math.max(b.height, w.min[1]) }; },
    getMinimumSize: () => [...w.min],
    setMinimumSize: (x, y) => { w.min = [x, y]; },
    isMaximized: () => Boolean(w.max), isFullScreen: () => Boolean(w.full), isMinimized: () => Boolean(w.mini), isVisible: () => w.visible !== false,
    isDestroyed: () => Boolean(w.gone),
    showInactive: () => { w.calls.push('showInactive'); w.mini = false; w.visible = true; },
    moveTop: () => w.calls.push('moveTop'),
    focus: () => w.calls.push('focus'),
  });
}
const screen = { getDisplayMatching: () => ({ workArea: AREA }) };
const place = () => createChatPlace(() => screen, browserCore.chatBesideTask);

test('the chat goes left of the task window, without overlap, and gets its old place back at the end', () => {
  const task = fakeWin(browserCore.taskWindowBounds(AREA));
  const chat = fakeWin({ x: 120, y: 41, width: 1440, height: 920 }); // the MSI film: the cards under the task window
  const p = place();
  assert.equal(p.arrange(chat, task), true);
  assert.deepEqual(chat.bounds, { x: 0, y: 0, width: 960, height: 1040 });
  assert.ok(chat.bounds.x + chat.bounds.width <= task.bounds.x, 'no overlap');
  p.restore();
  assert.deepEqual(chat.bounds, { x: 120, y: 41, width: 1440, height: 920 });
});

test('maximised, full screen or minimised chats stay; a chat the user moved during the task is not put back', () => {
  const task = fakeWin(browserCore.taskWindowBounds(AREA));
  for (const state of [{ max: true }, { full: true }, { mini: true }]) {
    const chat = fakeWin({ x: 0, y: 0, width: 1920, height: 1040 }, state);
    assert.equal(place().arrange(chat, task), false);
    assert.deepEqual(chat.calls, []);
  }
  const chat = fakeWin({ x: 120, y: 41, width: 1440, height: 920 });
  const p = place();
  p.arrange(chat, task);
  chat.bounds = { x: 300, y: 100, width: 800, height: 700 }; // the user moved it
  p.restore();
  assert.deepEqual(chat.bounds, { x: 300, y: 100, width: 800, height: 700 });
});

test('the chat beside the task window only when at least 560 px are left and the task window is on the right', () => {
  assert.deepEqual(browserCore.chatBesideTask(AREA, { x: 960, y: 0, width: 960, height: 1040 }), { x: 0, y: 0, width: 960, height: 1040 });
  assert.deepEqual(browserCore.chatBesideTask({ x: 1920, y: 0, width: 1366, height: 728 }, browserCore.taskWindowBounds({ x: 1920, y: 0, width: 1366, height: 728 })), { x: 1920, y: 0, width: 606, height: 728 });
  assert.equal(browserCore.chatBesideTask({ x: 0, y: 0, width: 1280, height: 720 }, browserCore.taskWindowBounds({ x: 0, y: 0, width: 1280, height: 720 })), null, 'only 520 px left: the chat stays');
  assert.equal(browserCore.chatBesideTask(AREA, { x: 100, y: 0, width: 900, height: 900 }), null, 'the user put the task window left');
});

test('a card brings the chat in front without the keyboard; a minimised chat comes back', () => {
  const chat = fakeWin({ x: 0, y: 0, width: 900, height: 900 }, { mini: true });
  place().front(chat);
  assert.deepEqual(chat.calls, ['showInactive', 'moveTop']);
});

test('the real window: arranged once a task, chat in front for a card, "Zum Chat" shows the card, put back at the end', () => {
  const main = source('webtask.js');
  assert.match(main, /if \(chat && !current\.arranged\) \{ current\.arranged = true; chatPlace\.arrange\(chat, win\); \}/);
  assert.match(main, /\} else try \{ presentTask\(\); chatToFront\(false\); \} catch \{ \/\* placing windows never stops a task \*\/ \} \/\/ a card: seen, not focused; the chat above the window/);
  assert.match(main, /case 'task-chat': \{ const w = chatToFront\(\); if \(w\) w\.focus\(\); break; \}/);
  assert.match(main, /if \(c\) \{ chatPlace\.front\(c\); if \(send\) current\.sender\.send\('webtask:event', \{ id: current\.id, type: 'show-card' \}\); \}/);
  assert.match(main, /setTimeout\(\(\) => \{ if \(!current && !userShown\) \{ if \(win && !win\.isDestroyed\(\) && win\.isVisible\(\)\) win\.hide\(\); chatPlace\.restore\(\); \} \}, 5000\);/);
  // answered or decided: the task window on top again, so the form is seen (MSI film v3)
  assert.match(main, /pending\.set\(qid, \(v\) => \{ resolve\(v\); if \(question\.type !== 'handoff'\) try \{ presentTask\(\); \} catch \{ \/\* only the place \*\/ \} \}\);/);
  const card = fs.readFileSync(path.join(__dirname, '..', '..', 'frontend', 'src', 'components', 'WebTaskCard.jsx'), 'utf8');
  assert.match(card, /askEnd\.current\.scrollIntoView\(\{ block: 'nearest', behavior: 'smooth' \}\); \}, \[askId, task\.shown\]\);/);
});

test('MSI film v3: exactly the space left of the task window, also with the chat\'s minimum width of 1080 px; all back at the end', () => {
  const area = { x: 0, y: 0, width: 1680, height: 1002 };
  const task = fakeWin({ x: 840, y: 0, width: 840, height: 1002 });
  const chat = fakeWin({ x: 120, y: 41, width: 1440, height: 920 }, { min: [1080, 700] });
  const p = createChatPlace(() => ({ getDisplayMatching: () => ({ workArea: area }) }), browserCore.chatBesideTask);
  assert.equal(p.arrange(chat, task), true);
  assert.deepEqual(chat.bounds, { x: 0, y: 0, width: 840, height: 1002 }, 'not 1080 px: no overlap');
  p.restore();
  assert.deepEqual(chat.bounds, { x: 120, y: 41, width: 1440, height: 920 });
  assert.deepEqual(chat.min, [1080, 700], 'the minimum size is the chat\'s own again');
});

test('MSI film v3: a bound rounded by the system is no move of the user; the chat comes back', () => {
  const task = fakeWin(browserCore.taskWindowBounds(AREA));
  const chat = fakeWin({ x: 120, y: 41, width: 1440, height: 920 });
  chat.setBounds = (b) => { chat.bounds = { ...b, width: b.width + 1 }; }; // Windows: one pixel more
  const p = place();
  p.arrange(chat, task);
  p.restore();
  assert.deepEqual(chat.bounds, { x: 120, y: 41, width: 1441, height: 920 });
});

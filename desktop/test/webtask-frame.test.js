// The frame around the page while the AI works in it, "Your turn", and the shield that keeps the user's clicks and keys
// away from the page: the decisions (webtask-frame.js) and every change of them in webtask.js, with a stand-in for
// Electron. tools/webtask-frame-try.js checks the same in a real window.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { EventEmitter } = require('events');
const Module = require('module');
const frame = require('../webtask-frame');

const task = (more = {}, signal = {}) => ({ id: 't1', tabId: 3, ...more, signal: { paused: false, stopped: false, ...signal } });
const modeOf = (args) => frame.frameOf({ tabId: 3, ...args }).mode;

test('the frame: working, your turn, off', () => {
  assert.deepEqual(frame.frameOf({ task: task(), tabId: 3 }), { space: true, mode: 'working', why: '', shield: true });
  assert.deepEqual(frame.frameOf({ task: task({}, { paused: true }), tabId: 3 }), { space: true, mode: 'user', why: 'paused', shield: false });
  assert.deepEqual(frame.frameOf({ task: task(), tabId: 3, waiting: true }), { space: true, mode: 'user', why: 'question', shield: false });
  // a question comes before "paused": its answer is what the task needs
  assert.equal(frame.frameOf({ task: task({}, { paused: true }), tabId: 3, waiting: true }).why, 'question');
  for (const off of [{ task: null }, { task: task({}, { stopped: true }) }, { task: task({}, { stopped: true, paused: true }), waiting: true },
    { task: task({ scheduled: true }) }, { task: task({ tabId: 4 }) }, { task: task({ tabId: undefined }) }, { task: task(), crashed: true }, { task: task(), tabId: null }]) {
    assert.deepEqual(frame.frameOf({ tabId: 3, ...off }), frame.OFF);
  }
  assert.equal(modeOf({}), 'off');
});

test('the user is never blocked unless the AI works: the shield is on in no other state', () => {
  for (const paused of [false, true]) for (const stopped of [false, true]) for (const waiting of [false, true]) for (const crashed of [false, true]) for (const scheduled of [false, true]) {
    const f = frame.frameOf({ task: task({ scheduled }, { paused, stopped }), tabId: 3, waiting, crashed });
    assert.equal(f.shield, !paused && !stopped && !waiting && !crashed && !scheduled);
    assert.equal(f.shield, f.mode === 'working');
  }
});

test('a question of this task only', () => {
  assert.equal(frame.waitsForUser('t17', ['t17-q1']), true);
  assert.equal(frame.waitsForUser('t17', ['t1-q1', 't170-q1']), false);
  assert.equal(frame.waitsForUser('t17', []), false);
});

test('the page keeps its place for the whole task', () => {
  const size = { width: 1180, height: 940, top: 80 };
  assert.deepEqual(frame.pageBounds({ ...size, space: false }), { x: 0, y: 80, width: 1180, height: 860 });
  assert.deepEqual(frame.pageBounds({ ...size, space: true }), { x: 8, y: 136, width: 1164, height: 796 });
  assert.ok(frame.pageBounds({ width: 10, height: 20, top: 80, space: true }).height === 0);
});

test('keys while the AI works: Esc takes over, Tab reaches the buttons, nothing else reaches the page', () => {
  const key = (k, type = 'keyDown') => frame.keyRule({ key: k, type });
  assert.equal(key('Escape'), 'take-over');
  assert.equal(key('Tab'), 'strip');
  assert.equal(key('F6'), 'strip');
  for (const k of ['a', 'Enter', ' ', 'ArrowDown', 'PageDown', 'Delete']) assert.equal(key(k), 'block');
  assert.equal(key('Escape', 'keyUp'), 'block');
  for (const k of ['Shift', 'Control', 'Alt', 'Meta']) assert.equal(key(k), 'pass');
});

// ── every change in webtask.js ──
const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-frame-'));
const wins = [];
const allViews = [];
let ids = 0;
let found = {}; // what the page measures
let alpha = [0, 0, 0, 0, 0, 0, 0, 0]; // the picture of the shield
function contents() {
  let url = '';
  let destroyed = false;
  const wc = Object.assign(new EventEmitter(), {
    id: ++ids, input: [], sent: [],
    isDestroyed: () => destroyed, close() { destroyed = true; }, getURL: () => url, getTitle: () => 'Page', isLoading: () => false,
    loadURL: async (u) => { url = u; wc.emit('did-navigate', {}, u); }, loadFile: async (f) => { url = f; }, capturePage: async () => { if (!alpha.length) throw new Error('no picture'); return { toBitmap: () => Buffer.from(alpha) }; },
    navigationHistory: { canGoBack: () => false, canGoForward: () => false }, getZoomFactor: () => found.zoom || 1, focus() {}, stopFindInPage() {},
    setWindowOpenHandler() {}, send: (ch, s) => wc.sent.push([ch, s]), sendInputEvent: (e) => wc.input.push(e.type), insertText: (s) => wc.input.push(`text ${s}`),
    setWebRTCIPHandlingPolicy() {}, setBackgroundThrottling() {}, stop() {},
    executeJavaScriptInIsolatedWorld: async (_world, [{ code: js }]) => {
      if (/\.snapshot\(/.test(js)) return { url, title: 'Page', text: `text ${wc.input.length}${found.text || ''}`, elements: [{ i: 1, role: 'link', label: 'Open', nav: true }, { i: 2, role: 'textbox', label: 'Search', search: true }], scroll: 0 };
      if (/\.rect\(/.test(js)) return { x: 5, y: 5, label: 'Open', kind: '', role: 'link', ...found.rect };
      if (/\.hit\(/.test(js)) { const h = { x: 5, y: 5, ok: true, label: 'Open', kind: '', ...found.hit }; return { ...h, now: { i: 1, role: 'link', label: h.label, nav: true } }; }
      if (/\.focusField\(/.test(js)) return { kind: '', role: 'textbox', label: 'Search', search: true, focused: true, ...found.field };
      if (/\.facts\(/.test(js)) return { i: 1, role: 'link', label: 'Open', nav: true };
      if (/\.choose\(/.test(js)) return 'x';
      if (/\.(inField|clickArrived|clickHere)\(/.test(js)) return true;
      return null;
    },
  });
  return wc;
}
class View {
  constructor() { this.webContents = contents(); allViews.push(this); }
  setBounds(b) { this.bounds = b; (this.boundsSeen = this.boundsSeen || []).push(b); }
  getBounds() { return this.bounds || {}; }
  setVisible(v) { this.visible = v; }
  setBackgroundColor(c) { this.color = c; }
}
class Win extends EventEmitter {
  constructor() {
    super();
    this.webContents = contents();
    const children = [];
    this.contentView = { children, addChildView: (v) => { this.contentView.removeChildView(v); children.push(v); }, removeChildView: (v) => { const k = children.indexOf(v); if (k >= 0) children.splice(k, 1); } };
    this.gone = false;
    wins.push(this);
  }
  static fromWebContents() { return null; }
  static getAllWindows() { return wins.filter((w) => !w.gone); }
  getContentSize() { return [1180, 940]; }
  isDestroyed() { return this.gone; }
  isVisible() { return true; }
  isMinimized() { return Boolean(this.mini); }
  show() {}
  showInactive() {}
  moveTop() {}
  focus() {}
  setTitle() {}
  close() { this.gone = true; this.emit('closed'); }
}
const barIpc = Object.assign(new EventEmitter(), { handle() {} });
const electron = {
  app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {}, getLocale: () => 'en' },
  BrowserWindow: Win, nativeTheme: new EventEmitter(), WebContentsView: View, ipcMain: barIpc,
  session: { fromPartition: () => ({ setPermissionRequestHandler() {}, setPermissionCheckHandler() {}, on() {}, webRequest: new Proxy({}, { get: () => () => {} }) }), defaultSession: {} },
  dialog: {}, Notification: class { static isSupported() { return false; } }, shell: {}, Menu: {}, clipboard: {}, net: {}, safeStorage: { isEncryptionAvailable: () => false },
};
const load = Module._load;
Module._load = function (name, ...rest) { return name === 'electron' ? electron : load.call(this, name, ...rest); };
const real = Object.getOwnPropertyDescriptor(process, 'platform');
if (process.platform === 'darwin') Object.defineProperty(process, 'platform', { ...real, value: 'win32' }); // web tasks are off on a Mac
require('../netguard').initShared(userData);
// the model's next step: the one put here; it thinks until there is one
const steps = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
globalThis.fetch = async (url, opts) => {
  if (/\/api\/(show|ps)$/.test(String(url))) return { ok: true, status: 200, headers: { get: () => null }, json: async () => ({}) };
  while (!steps.length) { await sleep(5); if (opts.signal && opts.signal.aborted) throw new Error('aborted'); }
  const call = steps.shift();
  return { ok: true, status: 200, headers: { get: () => null }, json: async () => ({ message: { content: '', tool_calls: [{ function: call }] } }) };
};
const webtask = require('../webtask');
const handlers = {};
webtask.register({ handle: (n, fn) => { handlers[n] = fn; } }, { fromApp: () => true });

const until = async (fn, what) => { for (let k = 0; k < 1200; k++) { if (fn()) return; await sleep(5); } assert.fail(`never: ${what}`); };
const events = [];
const sender = { isDestroyed: () => false, send: (_ch, e) => events.push(e) };
const call = (name, ...args) => handlers[name]({ sender }, ...args);
const win = () => wins.find((w) => !w.gone);
const act = (what, arg = {}) => barIpc.emit('webbar:act', { sender: win().webContents }, what, arg);
const isShield = (v) => v.webContents.getURL().endsWith('webtask-overlay.html');
const shield = () => win().contentView.children.find((v) => isShield(v) && v.bounds.width > frame.EDGE) || null; // over the page
const shown = () => win().contentView.children.find((v) => v.visible && !isShield(v));
const state = () => win().webContents.sent.filter(([ch]) => ch === 'webbar:state').pop()[1];
const is = (mode) => win() && state().frame.mode === mode && Boolean(shield()) === (mode === 'working') && (shown() ? shown().bounds.x === (mode === 'off' ? 0 : 8) : true);
const working = () => until(() => win() && win().webContents.sent.length && is('working'), 'working');
const key = (wc, k, type = 'keyDown') => { const e = { stopped: false, preventDefault() { this.stopped = true; } }; wc.emit('before-input-event', e, { type, key: k }); return e.stopped; };
const did = (action) => events.some((e) => e.type === 'step' && e.action === action);
const has = (type) => events.some((e) => e.type === type);

async function run(fn) {
  events.length = 0;
  steps.length = 0;
  found = {};
  const r = await call('webtask:start', { task: 'look something up', model: 'm', language: 'en' });
  assert.ok(r.ok, JSON.stringify(r));
  steps.push({ name: 'open_url', arguments: { url: 'https://garden.example/' } });
  await until(() => did('open'), 'open');
  await working();
  try { await fn(); } finally {
    if (!has('ended')) { await call('webtask:stop'); steps.push({ name: 'finish', arguments: { answer: 'x' } }); }
    await until(() => has('ended'), 'ended');
    if (win()) win().close();
  }
}

test('from the first page to the end: frame and shield come, the end takes both away at once', () => run(async () => {
  const page = shown();
  const s = shield();
  assert.equal(s.color, '#00000000', 'see-through');
  assert.deepEqual(s.bounds, page.bounds);
  assert.equal(win().contentView.children.at(-1), s, 'on top');
  steps.push({ name: 'finish', arguments: { answer: 'done' } });
  await until(() => has('ended'), 'ended');
  assert.ok(is('off'));
}));

test('a click on the shield makes the strip ask; only the shield itself may say so', () => run(async () => {
  barIpc.emit('weboverlay:input', { sender: shown().webContents });
  assert.equal(state().frame.nudge, false);
  barIpc.emit('weboverlay:input', { sender: shield().webContents });
  assert.equal(state().frame.nudge, true);
}));

test('the user\'s keys do not reach the page, Esc takes over, the task\'s own keys do reach it', () => run(async () => {
  const wc = shown().webContents;
  assert.equal(key(wc, 'a'), true);
  assert.equal(key(wc, 'a', 'keyUp'), true);
  assert.equal(key(wc, 'Shift'), false);
  assert.equal(key(wc, 'Tab'), true);
  assert.deepEqual(win().webContents.sent.filter(([ch]) => ch === 'webbar:focus').pop(), ['webbar:focus', 'strip']);
  let blocked = null;
  wc.sendInputEvent = (e) => { if (e.type === 'keyDown') blocked = key(wc, e.keyCode); };
  steps.push({ name: 'type_text', arguments: { element: 2, text: 'something', press_enter: true } });
  await until(() => did('type'), 'type');
  assert.equal(blocked, false);
  assert.equal(key(wc, 'Escape'), true);
  assert.ok(is('user'));
  assert.equal(state().frame.why, 'paused');
  assert.equal(key(wc, 'a'), false, 'your turn: keys reach the page');
}));

test('take over and hand back with the strip; a step chosen before is not done after it', () => run(async () => {
  const wc = shown().webContents;
  act('task-take-over');
  assert.ok(is('user'));
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => has('paused'), 'paused');
  assert.deepEqual(wc.input, []);
  assert.equal(did('click') || did('problem'), false);
  act('task-hand-back');
  assert.ok(is('working'));
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => did('click'), 'click');
  assert.deepEqual(wc.input, ['mouseMove', 'mouseDown', 'mouseUp']);
}));

test('"Take over" and "Hand back" of the chat change the window at once', () => run(async () => {
  await call('webtask:pause');
  assert.ok(is('user'));
  await call('webtask:resume');
  assert.ok(is('working'));
}));

test('a question, a step for the user and a yes before a risky click: your turn until the answer', () => run(async () => {
  for (const question of ['Which shop?', 'Please sign in.']) {
    events.length = 0;
    steps.push({ name: 'ask_user', arguments: { question } });
    await until(() => has('ask'), 'ask');
    assert.ok(is('user'));
    assert.equal(state().frame.why, 'question');
    await call('webtask:reply', events.find((e) => e.type === 'ask').qid, { ok: true, text: 'yes' });
    assert.ok(is('working'));
  }
}));

test('stop: frame and shield go at once, before the step has ended; nothing more is done on the page', () => run(async () => {
  const wc = shown().webContents;
  act('task-stop');
  assert.ok(is('off'));
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => has('ended'), 'ended');
  assert.deepEqual(wc.input, []);
}));

test('an error ends it', () => run(async () => {
  for (let k = 0; k < 3; k++) steps.push({ name: '', arguments: {} });
  await until(() => has('error') && has('ended'), 'error');
  assert.ok(is('off'));
}));

test('fully offline ends it at once', () => run(async () => {
  webtask.stopForOffline();
  assert.ok(is('off'));
}));

test('the page crashes: no frame and no shield; the next page has them again', () => run(async () => {
  const wc = shown().webContents;
  wc.emit('render-process-gone', {}, { reason: 'crashed' });
  assert.ok(is('off'));
  await wc.loadURL('https://garden.example/again');
  assert.ok(is('working'));
}));

test('the shield crashes: the page is free', () => run(async () => {
  shield().webContents.emit('render-process-gone', {}, { reason: 'crashed' });
  assert.equal(shield(), null);
}));

test('the bar crashes: no shield without its buttons', () => run(async () => {
  win().webContents.emit('render-process-gone', {}, { reason: 'crashed' });
  assert.equal(shield(), null);
}));

test('a panel beside the page keeps the frame ("Your turn"), one that covers the page and another tab have none', () => run(async () => {
  act('panel', { name: 'history' });
  steps.push({ name: 'read_page', arguments: {} });
  await until(() => state().panel === 'history' && is('user'), 'panel');
  assert.equal(shield(), null);
  const w = win();
  w.getContentSize = () => [800, 940];
  w.emit('resize');
  await until(() => state().frame.mode === 'off', 'the panel covers the page');
  assert.equal(shown(), undefined);
  delete w.getContentSize;
  w.emit('resize');
  act('panel', { name: '' });
  await until(() => is('user'), 'your turn after the panel');
  act('new-tab');
  await until(() => state().tabs.length === 2, 'new tab');
  assert.ok(is('off'));
  assert.equal(state().tabs.find((x) => x.id !== state().active).task, 'paused', 'the tab of the task keeps its mark');
}));

test('Lucy\'s line: her steps, and the list above the page without a new size for the page', () => run(async () => {
  const before = shown().bounds;
  assert.match(state().line.steps[0].text, /Opened garden\.example/);
  act('task-steps');
  await until(() => state().frame.steps === frame.STEPS, 'the list');
  assert.deepEqual(shown().bounds, { ...before, y: before.y + frame.STEPS });
  assert.deepEqual(shield().bounds, shown().bounds, 'the shield stays over the page');
  act('task-take-over');
  await until(() => is('user'), 'your turn');
  assert.equal(shown().bounds.height, before.height - frame.STEPS, 'the user sees all of the page');
  act('task-steps');
  await until(() => !state().frame.steps, 'closed');
  assert.deepEqual(shown().bounds, before);
}));

test('a picture of the shield: see-through, not, not known', () => {
  assert.equal(frame.seeThrough(Buffer.from([9, 9, 9, 0, 1, 1, 1, 0])), true);
  assert.equal(frame.seeThrough(Buffer.from([0, 0, 0, 0, 0, 0, 0, 255])), false);
  assert.equal(frame.seeThrough(Buffer.alloc(0)), null);
  assert.equal(frame.seeThrough(null), null);
});

test('until the shield has shown that it is see-through it is never over the page', () => run(async () => {
  const at = shield().boundsSeen;
  assert.equal(at[0].width, frame.EDGE);
  assert.ok(at[0].x + at[0].width <= shown().bounds.x, 'in the space of the frame');
}));

test('the mouse of the user in the page is held back too, the task\'s own is not', () => run(async () => {
  const wc = shown().webContents;
  const mouse = (type) => { const e = { stopped: false, preventDefault() { this.stopped = true; } }; wc.emit('before-mouse-event', e, { type }); return e.stopped; };
  assert.equal(mouse('mouseDown'), true);
  assert.equal(state().frame.nudge, true);
  let own = null;
  wc.sendInputEvent = (e) => { if (e.type === 'mouseDown') own = mouse('mouseDown'); };
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => did('click'), 'click');
  assert.equal(own, false);
  act('task-take-over');
  assert.equal(mouse('mouseDown'), false, 'your turn');
}));

test('closing the window and closing the tab take the shield along', () => run(async () => {
  const s = shield();
  win().close();
  assert.equal(s.webContents.isDestroyed(), true);
  steps.push({ name: 'finish', arguments: { answer: 'x' } });
  await until(() => has('ended'), 'ended');
}));

// ── the AI's pointer ──
test('the glide takes 400 to 800 ms (V3, owner demo film), none with reduced motion; a point outside the page has no pointer', () => {
  const from = { x: 0, y: 0 };
  assert.equal(frame.glideMs(from, { x: 4, y: 0 }), 401);
  assert.equal(frame.glideMs(from, { x: 300, y: 400 }), 567);
  assert.equal(frame.glideMs(from, { x: 3000, y: 0 }), 800);
  assert.equal(frame.glideMs(from, { x: 3000, y: 0 }, true), 0);
  const size = { width: 100, height: 50 };
  for (const p of [null, { x: -1, y: 5 }, { x: 5, y: -1 }, { x: 100, y: 5 }, { x: 5, y: 50 }]) assert.equal(frame.inView(p, size), false);
  assert.equal(frame.inView({ x: 99, y: 49 }, size), true);
});

const told = (s) => s.webContents.sent.filter(([ch]) => ch === 'weboverlay:pointer').map(([, p]) => p);
const clicked = async () => { steps.push({ name: 'click', arguments: { element: 1 } }); await until(() => did('click') || did('problem'), 'click'); };

test('the pointer glides to the place of the click, is there when it happens, with a ripple', () => run(async () => {
  found = { rect: { x: 100, y: 60 }, hit: { x: 104, y: 60 }, zoom: 1.5 }; // the page moved a little during the glide
  const wc = shown().webContents;
  const at = [];
  wc.sendInputEvent = (e) => { at.push([e.x, e.y]); wc.input.push(e.type); };
  await clicked();
  const [glide, exact, ripple] = told(shield());
  assert.deepEqual([glide.type, glide.x, glide.y], ['move', 150, 90]);
  assert.ok(glide.ms >= 400 && glide.ms <= 800);
  assert.deepEqual([exact.x, exact.y, exact.ms], [156, 90, 0]);
  assert.equal(ripple.type, 'click');
  assert.deepEqual(at[0], [156, 90], 'the pointer is where the click is');
}));

test('typing has its mark, choosing a ripple; both go to the field', () => run(async () => {
  steps.push({ name: 'type_text', arguments: { element: 2, text: 'spade' } });
  await until(() => did('type'), 'type');
  assert.deepEqual(told(shield()).map((p) => [p.type, p.on]), [['move', undefined], ['typing', true], ['typing', false]]);
}));

test('no invented place: out of sight, covered, in a hidden window', () => run(async () => {
  // the page shows a banner after the first click: the same click on the very same page would be a repeat that the
  // loop guard does not do again (webtask-small.js)
  found = { rect: { x: 5000, y: 10 }, hit: { x: 5000, y: 10, ok: false }, text: ' and a banner' };
  await clicked();
  assert.deepEqual(told(shield()), []);
  found = { rect: { x: 50, y: 10 }, hit: { x: 50, y: 10, ok: false }, text: ' and a banner' };
  events.length = 0;
  await clicked();
  assert.deepEqual(told(shield()).map((p) => p.type), ['move', 'hide'], 'covered: gone before the click inside the page');
  win().mini = true;
  found = {};
  events.length = 0;
  const n = told(shield()).length;
  steps.push({ name: 'type_text', arguments: { element: 2, text: 'spade' } });
  await until(() => did('type'), 'type');
  assert.equal(told(shield()).slice(n).filter((p) => p.type === 'move').length, 0);
}));

test('take over during the glide: no click, no pointer', () => run(async () => {
  const wc = shown().webContents;
  const s = shield();
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => told(s).some((p) => p.type === 'move'), 'glide');
  act('task-take-over');
  await until(() => has('paused'), 'paused');
  assert.deepEqual(wc.input, []);
  assert.equal(told(s).pop().type, 'hide');
}));

test('stop during the glide: no click, no pointer', () => run(async () => {
  const wc = shown().webContents;
  const s = shield();
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => told(s).some((p) => p.type === 'move'), 'glide');
  act('task-stop');
  await until(() => has('ended'), 'ended');
  assert.deepEqual(wc.input, []);
  assert.equal(told(s).pop().type, 'hide');
}));

test('the button became another, risky one during the glide: not clicked; a field became a password: not typed', () => run(async () => {
  const wc = shown().webContents;
  found = { hit: { label: 'Delete account' } };
  steps.push({ name: 'click', arguments: { element: 1 } });
  // the user is asked about what is there now; nothing is pressed meanwhile
  await until(() => has('ask'), 'ask');
  assert.equal(events.find((e) => e.type === 'ask').text, 'Delete account');
  assert.ok(!did('click'));
  assert.deepEqual(wc.input, []);
}));

test('the button became one that pays during the glide: not asked, not clicked, the task stops at the user\'s step', () => run(async () => {
  const wc = shown().webContents;
  found = { hit: { label: 'Buy now' } };
  steps.push({ name: 'click', arguments: { element: 1 } });
  await until(() => has('answer'), 'answer');
  assert.ok(!has('ask'));
  assert.ok(!has('stopped'));
  assert.deepEqual(events.find((e) => e.type === 'answer').facts, { userStep: { text: 'Buy now' } });
  assert.ok(!did('click'));
  assert.deepEqual(wc.input, []);
}));

test('a field that becomes a password field during the glide is not typed into', () => run(async () => {
  const wc = shown().webContents;
  let asked = 0;
  const js = wc.executeJavaScriptInIsolatedWorld;
  wc.executeJavaScriptInIsolatedWorld = async (world, a) => { const r = await js(world, a); return /\.focusField\(/.test(a[0].code) && asked++ ? { ...r, kind: 'password' } : r; };
  steps.push({ name: 'type_text', arguments: { element: 2, text: 'something' } });
  await until(() => asked >= 2, 'the field is looked at again');
  steps.push({ name: 'finish', arguments: { answer: 'x' } });
  await until(() => has('ended'), 'ended');
  assert.ok(!did('type'));
  assert.deepEqual(wc.input, []);
}));

test('a scroll and a question take the pointer away', () => run(async () => {
  const s = shield();
  await clicked();
  steps.push({ name: 'scroll', arguments: { direction: 'down' } });
  await until(() => did('scroll'), 'scroll');
  assert.equal(told(s).pop().type, 'hide');
  events.length = 0;
  steps.push({ name: 'select_option', arguments: { element: 1, option: 'x' } });
  await until(() => told(s).pop().type === 'click', 'select');
  steps.push({ name: 'ask_user', arguments: { question: 'Which?' } });
  await until(() => has('ask'), 'ask');
  assert.equal(told(s).pop().type, 'hide');
}));

test.after(() => webtask.shutdown()); // the timers of the schedule

// the last one: from here on there is no shield
test('a shield that is not see-through is never over the page: frame, strip and the holding back stay', async () => {
  // no picture twice (a hidden window): tried again; then an opaque one
  const on = (mode) => win() && state().frame.mode === mode;
  alpha = [];
  events.length = 0;
  steps.length = 0;
  await call('webtask:start', { task: 'look something up', model: 'm', language: 'en' });
  steps.push({ name: 'open_url', arguments: { url: 'https://garden.example/' } });
  await until(() => did('open') && on('working'), 'working');
  assert.equal(shield(), null);
  alpha = [0, 0, 0, 255];
  await sleep(2300);
  assert.equal(win().contentView.children.length, 1, 'only the page');
  assert.ok(allViews.filter((v) => isShield(v)).every((v) => v.webContents.isDestroyed()));
  assert.equal(state().frame.mode, 'working');
  assert.equal(key(shown().webContents, 'a'), true);
  // it stays off, also for a see-through one: no flicker between the two
  alpha = [0, 0, 0, 0];
  act('task-take-over');
  act('task-hand-back');
  assert.ok(on('working'));
  assert.equal(win().contentView.children.length, 1);
  steps.push({ name: 'finish', arguments: { answer: 'done' } });
  await until(() => has('ended'), 'ended');
  assert.ok(on('off'));
});

// ── the pages ──
test('frame and strip are in the bar, not in the page; calm for everyone', () => {
  const dir = path.join(__dirname, '..');
  const read = (f) => fs.readFileSync(path.join(dir, f), 'utf8');
  const src = read('webtask.js');
  assert.doesNotMatch(src, /insertCSS/, 'nothing is drawn in the web page');
  const html = read('webtask-bar.html');
  assert.match(html, /@media \(prefers-reduced-motion:reduce\) \{ \.ai-frame::after \{ animation:none/);
  assert.match(html, /@media \(forced-colors:active\)/);
  assert.match(html, /animation:breathe 2\.4s/);
  assert.match(html, /@keyframes breathe \{ 0%, 100% \{ opacity:[\d.]+; \} 50% \{ opacity:1; \} \}/, 'only opacity moves');
  assert.match(html, /id="aiLive" role="status" aria-live="polite"/);
  const overlay = read('webtask-overlay.html');
  assert.match(overlay, /default-src 'none'; script-src 'self';/);
  assert.doesNotMatch(overlay, /https?:\/\//);
  const preload = read('webtask-overlay-preload.js');
  assert.deepEqual([...preload.matchAll(/ipcRenderer\.(?:send|invoke|on)\('([^']+)'/g)].map((m) => m[1]), ['weboverlay:input', 'weboverlay:pointer']);
});

test('the colours of the strip and its buttons have enough contrast (WCAG AA)', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'webtask-bar.html'), 'utf8');
  const sets = [...html.matchAll(/:root \{([^}]*)\}/g)].map((m) => Object.fromEntries([...m[1].matchAll(/--([\w-]+):(#[0-9a-f]{3,6})/g)].map((x) => [x[1], x[2]])));
  const lum = (hex) => {
    const h = hex.length === 4 ? hex.slice(1).split('').map((c) => c + c).join('') : hex.slice(1);
    const [r, g, b] = [0, 2, 4].map((k) => parseInt(h.slice(k, k + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const light = sets[0];
  for (const c of [light, { ...light, ...sets[1] }]) {
    for (const [ink, bg] of [['ai-ink', 'ai-bg'], ['ai-ink', 'ai-hot'], ['turn-ink', 'turn-bg'], ['ai-text', 'ai-bg'], ['turn', 'turn-bg']]) {
      assert.ok(ratio(c[ink], c[bg]) >= 4.5, `${ink} on ${bg}: ${ratio(c[ink], c[bg]).toFixed(2)}`);
    }
    for (const edge of ['ai', 'turn']) assert.ok(ratio(c[edge], c.bg) >= 3, `${edge} on bg`);
  }
  for (const bg of ['#7a10e0', '#6a0dc4', '#0f766e', '#115e59', '#8c14fc']) assert.ok(ratio('#ffffff', bg) >= 4.5, bg);
});

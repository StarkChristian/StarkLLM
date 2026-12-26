// The app lock in the window (hello-lock.js) with stand-ins for Electron: the lock page covers the window while locked, keys
// do not reach the app, only the lock page can unlock, and the settings page cannot change the lock while it is locked.
// The real Windows Hello window is not shown here (lock.verify is a stand-in).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { EventEmitter } = require('events');
const helloLock = require('../hello-lock');

function fakeWindow() {
  const win = Object.assign(new EventEmitter(), {
    children: [], title: '', destroyed: false, focused: true, visible: true, minimized: false,
    isDestroyed() { return this.destroyed; }, isFocused() { return this.focused; }, isVisible() { return this.visible; }, isMinimized() { return this.minimized; },
    getContentBounds: () => ({ x: 5, y: 5, width: 800, height: 600 }), setTitle(x) { this.title = x; },
  });
  win.contentView = { addChildView: (v) => win.children.push(v), removeChildView: (v) => { win.children = win.children.filter((c) => c !== v); } };
  win.webContents = Object.assign(new EventEmitter(), { focus() {} });
  return win;
}

function fakes(t, { settings, verify = async () => 'ok', available = async () => 'available', kind = 'windows' } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hello-lock-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  if (settings) fs.writeFileSync(path.join(dir, 'app-lock.json'), JSON.stringify(settings));
  const handlers = {};
  const ipcMain = { handle: (name, fn) => { handlers[name] = fn; } };
  const app = new EventEmitter();
  app.getPath = () => dir;
  const views = [];
  class WebContentsView {
    constructor() {
      this.webContents = Object.assign(new EventEmitter(), { sent: [], closed: false, focus() {}, isLoading: () => false, setWindowOpenHandler() {},
        send(ch) { this.sent.push(ch); }, loadFile: async () => {}, close() { this.closed = true; } });
      views.push(this);
    }
    setBackgroundColor() {}
    setBounds(b) { this.bounds = b; }
  }
  const powerMonitor = Object.assign(new EventEmitter(), { idle: 0, getSystemIdleTime() { return this.idle; } });
  let win = fakeWindow();
  const calls = { verify: 0 };
  const lock = { kind, available, verify: async () => { calls.verify += 1; return verify(); } };
  const appPage = { sender: win.webContents };
  const others = [];
  const notices = [];
  const BrowserWindow = { getAllWindows: () => [win, ...others] };
  const dialog = { showMessageBox: async (_w, o) => { notices.push(o.message); return { response: 0 }; } };
  const linked = helloLock.register({ ipcMain, app, fromApp: (e) => e === appPage, getWindow: () => win, electron: { WebContentsView, powerMonitor, BrowserWindow, dialog }, lock });
  app.emit('browser-window-created', {}, win);
  const f = { dir, handlers, win, views, powerMonitor, calls, appPage, linked, others, notices, app, lock, ready: () => new Promise((r) => setImmediate(r)) };
  // the window closed to the tray and opened again from it: a new window
  f.reopen = () => { win.destroyed = true; win.emit('closed'); win = fakeWindow(); f.win = win; appPage.sender = win.webContents; app.emit('browser-window-created', {}, win); };
  return f;
}

test('off: no lock page, keys reach the app, phones are not refused', async (t) => {
  const f = fakes(t);
  await f.ready();
  assert.equal(f.win.children.length, 0);
  assert.equal(helloLock.isLocked(), false);
  const e = { prevented: false, preventDefault() { this.prevented = true; } };
  f.win.webContents.emit('before-input-event', e);
  assert.equal(e.prevented, false);
});

test('on: the window is covered from the start, keys and title stay out, and only the lock page unlocks', async (t) => {
  const f = fakes(t, { settings: { enabled: true, minutes: 5 } });
  await f.ready();
  assert.equal(helloLock.isLocked(), true, 'phones are refused');
  assert.equal(f.win.children.length, 1);
  const view = f.win.children[0];
  assert.deepEqual(view.bounds, { x: 0, y: 0, width: 800, height: 600 });
  assert.equal(f.win.title, 'StarkLLM');
  const key = { prevented: false, preventDefault() { this.prevented = true; } };
  f.win.webContents.emit('before-input-event', key);
  assert.equal(key.prevented, true);
  const title = { prevented: false, preventDefault() { this.prevented = true; } };
  f.win.emit('page-title-updated', title);
  assert.equal(title.prevented, true);
  // the start asks once by itself, not at every focus (after "Cancel" the window gets the focus back)
  view.webContents.emit('did-finish-load');
  f.win.emit('focus');
  assert.deepEqual(view.webContents.sent, ['hello-lock:ask']);
  // the app page cannot unlock, and cannot turn the lock off while locked
  assert.deepEqual(await f.handlers['hello-lock:unlock']({ sender: f.win.webContents }), { error: 'not-allowed' });
  assert.deepEqual(await f.handlers['app-lock:set-enabled'](f.appPage, false), { error: 'locked' });
  assert.equal(f.calls.verify, 0);
  assert.equal((await f.handlers['hello-lock:texts']({ sender: view.webContents })).button, 'Unlock with Windows Hello');
  assert.equal(await f.handlers['hello-lock:texts']({ sender: f.win.webContents }), null);
  assert.deepEqual(await f.handlers['hello-lock:unlock']({ sender: view.webContents }), { ok: true });
  assert.equal(f.win.children.length, 0);
  assert.equal(view.webContents.closed, true);
  assert.equal(helloLock.isLocked(), false);
});

test('a "no" of Windows Hello keeps the lock page', async (t) => {
  const f = fakes(t, { settings: { enabled: true, minutes: 5 }, verify: async () => 'canceled' });
  await f.ready();
  const view = f.win.children[0];
  assert.deepEqual(await f.handlers['hello-lock:unlock']({ sender: view.webContents }), { error: 'canceled' });
  assert.equal(f.win.children.length, 1);
  assert.equal(helloLock.isLocked(), true);
});

test('minimised for longer than the minutes: locked when the window comes back, and the question is asked once again', async (t) => {
  const f = fakes(t, { settings: { enabled: true, minutes: 1 } });
  await f.ready();
  await f.handlers['hello-lock:unlock']({ sender: f.win.children[0].webContents });
  const realNow = Date.now;
  t.after(() => { Date.now = realNow; });
  const start = realNow();
  Date.now = () => start;
  f.win.minimized = true;
  f.win.emit('minimize');
  Date.now = () => start + 61 * 1000;
  f.win.minimized = false;
  f.win.emit('restore');
  assert.equal(helloLock.isLocked(), true);
  assert.equal(f.win.children.length, 1);
  f.win.emit('focus');
  assert.deepEqual(f.win.children[0].webContents.sent, ['hello-lock:ask']);
});

test('the settings page: status, and turning it on asks Windows Hello first; not set up keeps it off', async (t) => {
  const f = fakes(t, { available: async () => 'not-set-up' });
  await f.ready();
  assert.deepEqual(await f.handlers['app-lock:status']({ sender: {} }), { error: 'not-allowed' });
  assert.deepEqual(await f.handlers['app-lock:status'](f.appPage), { kind: 'windows', available: 'not-set-up', locked: false, enabled: false, minutes: 5 });
  assert.deepEqual(await f.handlers['app-lock:set-enabled'](f.appPage, true), { error: 'not-set-up' });
  assert.equal(f.calls.verify, 0);
  assert.equal(fs.existsSync(path.join(f.dir, 'app-lock.json')), false);
});

test('turned on after a yes; saved, and not locked at once', async (t) => {
  const f = fakes(t);
  await f.ready();
  const r = await f.handlers['app-lock:set-enabled'](f.appPage, true);
  assert.equal(r.ok, true);
  assert.equal(r.enabled, true);
  assert.equal(f.calls.verify, 1);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(f.dir, 'app-lock.json'), 'utf8')), { enabled: true, minutes: 5 });
  assert.equal(f.win.children.length, 0);
  assert.equal((await f.handlers['app-lock:set-minutes'](f.appPage, 15)).minutes, 15);
  f.linked.lockNow();
  assert.equal(f.win.children.length, 1);
});

test('a window opened again from the tray soon: the time away ends, StarkLLM does not lock later while it is used', async (t) => {
  const f = fakes(t, { settings: { enabled: true, minutes: 1 } });
  await f.ready();
  await f.handlers['hello-lock:unlock']({ sender: f.win.children[0].webContents });
  f.reopen();
  await f.ready();
  assert.equal(f.win.children.length, 0);
  const realNow = Date.now;
  t.after(() => { Date.now = realNow; });
  const start = realNow();
  Date.now = () => start + 5 * 60 * 1000;
  f.win.emit('focus');
  assert.equal(helloLock.isLocked(), false);
  f.reopen();   // and once more, now locked: the new window is covered at once
  f.linked.lockNow();
  assert.equal(f.win.children.length, 1);
});

test('the PC is locked or goes to sleep: StarkLLM locks at once, without waiting for the minutes', async (t) => {
  for (const ev of ['lock-screen', 'suspend']) {
    const f = fakes(t, { settings: { enabled: true, minutes: 60 } });
    await f.ready();
    await f.handlers['hello-lock:unlock']({ sender: f.win.children[0].webContents });
    assert.equal(helloLock.isLocked(), false);
    f.powerMonitor.emit(ev);
    assert.equal(helloLock.isLocked(), true, ev);
    assert.equal(f.win.children.length, 1, ev);
  }
});

test('the built-in browser windows are hidden while locked and come back after; a hidden scheduled task stays hidden', async (t) => {
  const f = fakes(t, { settings: { enabled: true, minutes: 5 } });
  const other = (visible) => Object.assign(new EventEmitter(), { visible, destroyed: false, isDestroyed() { return this.destroyed; }, isVisible() { return this.visible; },
    hide() { this.visible = false; }, showInactive() { this.visible = true; } });
  const browser = other(true);
  const scheduled = other(false);
  f.others.push(browser, scheduled);
  await f.ready();
  assert.equal(browser.visible, false);
  // a window that opens while locked is hidden as well
  const late = other(false);
  f.others.push(late);
  f.app.emit('browser-window-created', {}, late);
  await f.ready();
  late.visible = true;
  late.emit('show');
  assert.equal(late.visible, false);
  await f.handlers['hello-lock:unlock']({ sender: f.win.children[0].webContents });
  assert.equal(browser.visible, true);
  assert.equal(late.visible, true);
  assert.equal(scheduled.visible, false);
});

test('Mac: Touch ID truly absent when unlocking: the lock switches itself off, the app opens and says so; blocked or Cancel keeps it locked', async (t) => {
  let there = 'available';
  const f = fakes(t, { settings: { enabled: true, minutes: 5, touchIdAtEnable: true }, kind: 'mac', verify: async () => 'canceled', available: async () => there });
  f.lock.reach = async () => there;
  await f.ready();
  const page = { sender: f.win.children[0].webContents };
  assert.deepEqual(await f.handlers['hello-lock:unlock'](page), { error: 'canceled' });
  there = 'locked-out';
  assert.deepEqual(await f.handlers['hello-lock:unlock'](page), { error: 'locked-out' });
  assert.equal(helloLock.isLocked(), true);
  assert.match((await f.handlers['hello-lock:texts'](page)).errors['locked-out'], /Ctrl\+Cmd\+Q.*reconnect the keyboard with Touch ID/);
  assert.deepEqual(f.notices, []);
  there = 'absent';
  assert.deepEqual(await f.handlers['hello-lock:unlock'](page), { ok: true, switchedOff: true });
  assert.equal(helloLock.isLocked(), false);
  assert.equal(f.win.children.length, 0);
  assert.deepEqual(f.notices, ['Touch ID is not available, so the lock was switched off. Your Mac account still protects your data.']);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(f.dir, 'app-lock.json'), 'utf8')), { enabled: false, minutes: 5 });
  assert.equal(f.calls.verify, 1, 'Touch ID was asked only while it was there');
});

test('Mac: turning the lock on keeps that Touch ID was there', async (t) => {
  const f = fakes(t, { kind: 'mac' });
  await f.ready();
  assert.equal((await f.handlers['app-lock:set-enabled'](f.appPage, true)).ok, true);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(f.dir, 'app-lock.json'), 'utf8')), { enabled: true, minutes: 5, touchIdAtEnable: true });
});

test('Mac: canPromptTouchID alone never switches the lock off; only no enrolled finger does, or no Touch ID when the lock was turned on', async () => {
  let can = false;
  let prompts = 0;
  let fingers = 2;
  const prefs = { canPromptTouchID: () => can, promptTouchID: async () => { prompts += 1; if (prompts > 1) throw new Error('cancel'); } };
  const mac = helloLock.platformLock('darwin', prefs, async () => fingers);
  assert.equal(mac.kind, 'mac');
  assert.equal(await mac.available(), 'not-set-up');
  // Touch ID was there when the lock was turned on, prompts are refused now: blocked after wrong fingers
  assert.equal(await mac.reach({ touchIdAtEnable: true }), 'locked-out');
  fingers = null;   // bioutil cannot tell (the Touch ID keyboard unplugged, or no answer)
  assert.equal(await mac.reach({ touchIdAtEnable: true }), 'locked-out');
  fingers = 0;      // every finger removed (needs the Mac password)
  assert.equal(await mac.reach({ touchIdAtEnable: true }), 'absent');
  assert.equal(await mac.reach({}), 'absent', 'no Touch ID when the lock was turned on');
  can = true;
  assert.equal(await mac.available(), 'available');
  assert.equal(await mac.reach({ touchIdAtEnable: true }), 'available');
  assert.equal(await mac.verify(), 'ok');
  assert.equal(await mac.verify(), 'canceled');
  assert.equal(helloLock.platformLock('linux').kind, 'none');
  assert.equal(helloLock.platformLock('win32').reach, undefined, 'Windows never switches itself off');
});

test('Mac: the number of enrolled fingers from bioutil -c, only for this user; anything else is not known', () => {
  // real output of an M5 MacBook (macOS 27.2.1, German interface)
  const m5 = fs.readFileSync(path.join(__dirname, 'fixtures', 'bioutil-c-m5.txt'), 'utf8');
  assert.equal(helloLock.fingersFrom(m5, 501), 2);
  assert.equal(helloLock.fingersFrom(m5.replace(/\n/g, '\r\n'), 501), 2);
  assert.equal(helloLock.fingersFrom(m5.replace(/\r?\n/g, '\r\r\n'), 501), 2, 'a checkout with Windows line ends');
  assert.equal(helloLock.fingersFrom(m5, 502), null, 'another user\'s line does not count');
  assert.equal(helloLock.fingersFrom(m5, null), null);
  assert.equal(helloLock.fingersFrom('User 501:  0 biometric template(s)', 501), 0, 'spaces instead of the tab');
  // not seen on a real Mac yet: no Touch ID, an error, other words -> not known, StarkLLM stays locked
  for (const out of ['Biometric hardware not available', 'User 501: 2 biometric templates', 'xUser 501:\t2 biometric template(s)', '', undefined]) {
    assert.equal(helloLock.fingersFrom(out, 501), null, String(out));
  }
});

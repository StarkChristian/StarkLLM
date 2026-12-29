'use strict';

// A pairing request brings the window to the front once; when the focus is refused the taskbar flashes or the Dock
// bounces until the request ends (desktop/pair-attention.js).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { createPairAttention } = require('../pair-attention');

function fakeWindow({ focusable = true } = {}) {
  return {
    log: [], focused: false, destroyed: false,
    isDestroyed() { return this.destroyed; }, isFocused() { return this.focused; },
    flashFrame(on) { this.log.push(on ? 'flash' : 'unflash'); },
    bringUp() { this.log.push('front'); if (focusable) this.focused = true; }
  };
}

const req = (id) => ({ pairRequest: { id, name: 'Phone A', match: '372845', expiresAt: 0 } });

test('the window comes to the front once per request; nothing flashes when it got the focus', () => {
  const win = fakeWindow();
  const notice = createPairAttention({ getWindow: () => win, open: () => win.bringUp(), platform: 'win32' });
  notice({ pairRequest: null });
  assert.deepStrictEqual(win.log, []);
  notice(req('r1'));
  notice(req('r1'));                 // other changes while the same request waits
  assert.deepStrictEqual(win.log, ['front']);
  notice({ pairRequest: null });
  notice(req('r2'));
  assert.deepStrictEqual(win.log, ['front', 'front']);
});

test('Windows refuses the focus: the taskbar button flashes until the request ends', () => {
  const win = fakeWindow({ focusable: false });
  const notice = createPairAttention({ getWindow: () => win, open: () => win.bringUp(), platform: 'win32' });
  notice(req('r1'));
  assert.deepStrictEqual(win.log, ['front', 'flash']);
  notice(req('r1'));
  notice({ pairRequest: null });
  assert.deepStrictEqual(win.log, ['front', 'flash', 'unflash']);
});

test('macOS: the app is activated; if the window still has no focus the Dock bounces until the request ends', () => {
  const win = fakeWindow({ focusable: false });
  const calls = [];
  const app = { focus() { calls.push('focus'); }, dock: { bounce(kind) { calls.push(`bounce ${kind}`); return 7; }, cancelBounce(id) { calls.push(`cancel ${id}`); } } };
  const notice = createPairAttention({ getWindow: () => win, open: () => win.bringUp(), app, platform: 'darwin' });
  notice(req('r1'));
  notice({ pairRequest: null });
  assert.deepStrictEqual(calls, ['focus', 'bounce critical', 'cancel 7']);
  assert.ok(!win.log.includes('flash'));
});

test('a closed window is opened again; a window gone in between is left alone', () => {
  let win = null;
  const notice = createPairAttention({ getWindow: () => win, open: () => { win = fakeWindow(); win.bringUp(); }, platform: 'win32' });
  notice(req('r1'));
  assert.ok(win && win.focused);
  const gone = createPairAttention({ getWindow: () => null, open: () => {}, platform: 'win32' });
  assert.doesNotThrow(() => gone(req('r1')));
});

test('main.js hands the phone link\'s status to it on every change', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /require\('\.\/pair-attention'\)/);
  assert.match(main, /onChange: \(\) => \{[^\n]*pairAttention\(phoneLink\.status\(\)\)/);
});

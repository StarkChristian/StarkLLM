// Developer tools stay closed in the installed app (devtools-lock.js): keys, menu, and every window and view.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { EventEmitter } = require('events');
const { devToolsAllowed, isDevToolsKey, lockDevTools } = require('../devtools-lock');

const DESKTOP = path.join(__dirname, '..');
const key = (code, mods = {}, key2) => ({ type: 'keyDown', code, key: key2 || (code.startsWith('Key') ? code.slice(3).toLowerCase() : code), ...mods });

test('the keys that open developer tools are known on Windows, Linux and macOS', () => {
  for (const platform of ['win32', 'linux']) {
    for (const c of ['KeyI', 'KeyJ', 'KeyC']) assert.equal(isDevToolsKey(key(c, { control: true, shift: true }), platform), true, c);
    assert.equal(isDevToolsKey(key('F12'), platform), true);
    assert.equal(isDevToolsKey(key('KeyC', { control: true }), platform), false); // copy
    assert.equal(isDevToolsKey(key('KeyI', { control: true }), platform), false);
    assert.equal(isDevToolsKey(key('KeyV', { control: true, shift: true }), platform), false);
    assert.equal(isDevToolsKey({ ...key('KeyI', { control: true, shift: true }), type: 'keyUp' }, platform), false);
  }
  // Option changes the character, not the key
  assert.equal(isDevToolsKey(key('KeyI', { meta: true, alt: true }, '\u02c6'), 'darwin'), true);
  assert.equal(isDevToolsKey(key('KeyJ', { meta: true, alt: true }, '\u2206'), 'darwin'), true);
  assert.equal(isDevToolsKey(key('KeyC', { meta: true, shift: true }), 'darwin'), true);
  assert.equal(isDevToolsKey(key('KeyC', { meta: true }), 'darwin'), false); // copy
  assert.equal(isDevToolsKey(key('KeyI', { meta: true }), 'darwin'), false);
  assert.equal(isDevToolsKey(key('F12'), 'darwin'), true);
});

function fakeApp(isPackaged) {
  const app = new EventEmitter();
  app.isPackaged = isPackaged;
  return app;
}

for (const platform of ['win32', 'darwin']) {
  test(`installed app on ${platform}: no default menu, keys ignored, opened tools closed again`, () => {
    const app = fakeApp(true);
    const menus = [];
    assert.equal(lockDevTools({ app, Menu: { setApplicationMenu: (m) => menus.push(m) }, platform }), true);
    assert.deepEqual(menus, platform === 'darwin' ? [] : [null]); // macOS: mac-menu.js replaces the default menu
    const contents = new EventEmitter();
    let closed = 0;
    contents.closeDevTools = () => { closed += 1; };
    app.emit('web-contents-created', {}, contents);
    let stopped = 0;
    const open = platform === 'darwin' ? key('KeyI', { meta: true, alt: true }) : key('KeyI', { control: true, shift: true });
    contents.emit('before-input-event', { preventDefault: () => { stopped += 1; } }, open);
    contents.emit('before-input-event', { preventDefault: () => { stopped += 1; } }, key('KeyA'));
    assert.equal(stopped, 1);
    contents.emit('devtools-opened');
    assert.equal(closed, 1);
    assert.equal(devToolsAllowed(app), false);
  });
}

test('a run from source keeps developer tools', () => {
  const app = fakeApp(false);
  let menu = 0;
  assert.equal(lockDevTools({ app, Menu: { setApplicationMenu: () => { menu += 1; } }, platform: 'win32' }), false);
  assert.equal(menu, 0);
  assert.equal(app.listenerCount('web-contents-created'), 0);
  assert.equal(devToolsAllowed(app), true);
});

test('every window and view of the app is created with devTools from devToolsAllowed', () => {
  const files = fs.readdirSync(DESKTOP).filter((f) => f.endsWith('.js'));
  let found = 0;
  for (const f of files) {
    const src = fs.readFileSync(path.join(DESKTOP, f), 'utf8');
    for (const m of src.matchAll(/new (BrowserWindow|WebContentsView)\(\{/g)) {
      found += 1;
      const prefs = src.slice(m.index).match(/webPreferences:\s*\{[^}]*\}/);
      assert.ok(prefs && /devTools: (?:require\('\.\/devtools-lock'\)\.)?devToolsAllowed\(app\)/.test(prefs[0]), `${f}: ${m[1]} at ${src.slice(0, m.index).split('\n').length}`);
    }
  }
  assert.ok(found >= 7, `windows and views found: ${found}`);
  const main = fs.readFileSync(path.join(DESKTOP, 'main.js'), 'utf8');
  assert.match(main, /lockDevTools\(\{ app, Menu \}\);[^\n]*\n\s*refreshMacMenu\(\);\s*createMainWindow\(\);/);
});

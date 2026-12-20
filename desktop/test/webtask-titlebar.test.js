// The tabs of the browser window sit in its title bar on Windows (webtask-titlebar.js, webtask-bar.html).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { electron } = require('../testdata/fake-browser');
const titleBar = require('../webtask-titlebar');

const html = fs.readFileSync(path.join(__dirname, '..', 'webtask-bar.html'), 'utf8');
const { nativeTheme, BrowserWindow } = electron;

test.after(() => { nativeTheme.shouldUseDarkColors = false; require('../webtask').shutdown(); });

test('only Windows gets the row as a title bar; its own buttons stay', () => {
  assert.deepEqual(titleBar.options(42, 'win32'), { titleBarStyle: 'hidden', titleBarOverlay: { ...titleBar.COLOURS.light, height: 42 } });
  assert.deepEqual(titleBar.options(42, 'linux'), {});
  assert.deepEqual(titleBar.options(42, 'darwin'), {});
});

test('the buttons follow light and dark while the window is open, and nothing is left when it closes', () => {
  const w = new BrowserWindow({});
  titleBar.follow(w, 42, 'win32');
  nativeTheme.shouldUseDarkColors = true;
  nativeTheme.emit('updated');
  assert.deepEqual(w.overlay, { ...titleBar.COLOURS.dark, height: 42 });
  w.close();
  assert.equal(nativeTheme.listenerCount('updated'), 0);
});

test('the colours are those of the tab row, the place of the buttons is free, tabs can be clicked', () => {
  const sets = [...html.matchAll(/:root \{([^}]+)\}/g)].map((m) => m[1]);
  for (const [k, c] of [titleBar.COLOURS.light, titleBar.COLOURS.dark].entries()) {
    assert.ok(sets[k].includes(`--strip:${c.color};`) && sets[k].includes(`--ink:${c.symbolColor};`), `set ${k}`);
  }
  assert.match(html, /\n {2}\.tabs \{[^}]*env\(titlebar-area-width, 100vw\)[^}]*-webkit-app-region:drag/);
  assert.match(html, /\n {2}#tabList \{[^}]*overflow:hidden/, 'many tabs never reach the buttons of the window');
  assert.match(html, /#tabList, #newTab \{ -webkit-app-region:no-drag; \}/);
});

test('the window has the colours of the default themes of the app: Paper and Doodle Night', () => {
  const read = (p) => require('fs').readFileSync(require('path').join(__dirname, '..', p), 'utf8');
  const [light, dark] = [...read('webtask-bar.html').matchAll(/:root \{ ([^}]*--bg:[^}]*)\}/g)].map((m) => m[1]);
  const theme = (file, id) => read(file).split(`[data-theme="${id}"] {`)[1].split('\n}')[0];
  const of = (css, name) => css.match(new RegExp(`--${name}:\\s*(#[0-9a-f]+)`, 'i'))[1].toLowerCase();
  const paper = theme('../frontend/src/themes-extra.css', 'paper'); const night = theme('../frontend/src/index.css', 'doodle-night');
  assert.equal(of(light, 'bg'), of(paper, 'bg-card')); assert.equal(of(light, 'accent'), of(paper, 'accent'));
  assert.equal(of(dark, 'bg'), of(night, 'bg-card')); assert.equal(of(dark, 'strip'), of(night, 'bg-primary')); assert.equal(of(dark, 'accent'), of(night, 'accent-bright'));
});

const MINT = { scheme: 'dark', strip: '#001100', bg: '#002200', tile: '#003300', field: '#001100', ink: '#ffffff', muted: '#cccccc', line: '#446644', accent: '#00ff99' };

test('the window wears the theme chosen in the app, also when it changes while the window is open', () => {
  const w = new BrowserWindow({});
  const sent = [];
  w.webContents.send = (name, value) => sent.push([name, value]);
  titleBar.follow(w, 42, 'win32');
  assert.equal(titleBar.setTheme(MINT), true);
  assert.equal(nativeTheme.themeSource, 'dark', 'websites hear light or dark');
  assert.deepEqual(w.overlay, { color: '#001100', symbolColor: '#ffffff', height: 42 });
  assert.deepEqual(sent, [['webbar:theme', MINT]]);
  w.webContents.emit('did-finish-load');
  assert.equal(sent.length, 2, 'a page that loads later gets it too');
  assert.equal(titleBar.options(42, 'win32').titleBarOverlay.color, '#001100', 'the next window starts with it');
  w.close();
  titleBar.setTheme({ ...MINT, scheme: 'light' });
  assert.equal(sent.length, 2, 'a closed window hears nothing');
});

test('only plain colours reach the window; anything else keeps what is there', () => {
  for (const bad of [null, 'dark', {}, { ...MINT, scheme: 'blue' }, { ...MINT, bg: 'url(https://x.example)' }, { ...MINT, ink: undefined }, { ...MINT, line: 'red; --x:1' }]) assert.equal(titleBar.setTheme(bad), false);
  assert.deepEqual(Object.keys(titleBar.checked({ ...MINT, extra: '#ffffff' })).sort(), ['scheme', ...titleBar.NAMES].sort());
  assert.match(html, /\.near \.tab\.on \{[^}]*var\(--accent\)/, 'the open tab can be seen where its colour is nearly that of the row');
  for (const n of [...titleBar.NAMES, 'card', 'hover']) assert.ok(html.includes(`--${n}:`), n);
});

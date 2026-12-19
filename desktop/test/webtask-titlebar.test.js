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

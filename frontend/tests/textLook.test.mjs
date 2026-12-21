// Settings > Look: text size 85 to 200 percent and a choice of fonts (utils/textLook.js). The old sizes small, medium
// and large keep their look, Ctrl/Cmd + Plus, Minus and 0 go through the saved setting, and the fonts come with the app.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  SIZES, DEFAULT_SIZE, FONTS, SIZE_KEY, FONT_KEY, sizeOf, savedTextLook, stepSize, applyTextLook, setTextLook, sizeKey,
  installTextSizeKeys,
} from '../src/utils/textLook.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8').replace(/\r\n/g, '\n');

function memory(init = {}) {
  const data = { ...init };
  return { data, getItem: (k) => (k in data ? data[k] : null), setItem: (k, v) => { data[k] = String(v); } };
}
function fakeRoot() {
  const props = {};
  const attrs = {};
  return {
    props, attrs,
    style: { fontSize: '', setProperty: (k, v) => { props[k] = v; }, removeProperty: (k) => { delete props[k]; } },
    setAttribute: (k, v) => { attrs[k] = v; },
  };
}

test('the sizes go from 85 to 200 percent, 100 is normal', () => {
  assert.equal(SIZES[0], 85);
  assert.equal(SIZES[SIZES.length - 1], 200);
  assert.equal(DEFAULT_SIZE, 100);
  assert.deepEqual([...SIZES].sort((a, b) => a - b), SIZES);
});

test('the three old sizes keep about their pixels', () => {
  assert.equal(sizeOf('small'), 90);
  assert.equal(sizeOf('medium'), 100);
  assert.equal(sizeOf('large'), 110);
  assert.deepEqual(savedTextLook(memory({ [SIZE_KEY]: 'large' })), { size: 110, font: 'standard' });
});

test('anything unknown is the normal size and the standard font', () => {
  for (const v of [null, '', 'huge', 'NaN', '{}']) assert.equal(sizeOf(v), 100, String(v));
  assert.equal(sizeOf('500'), 200);
  assert.equal(sizeOf('10'), 85);
  assert.equal(sizeOf('124'), 125);
  assert.deepEqual(savedTextLook(memory({ [FONT_KEY]: 'comic' })), { size: 100, font: 'standard' });
  assert.deepEqual(savedTextLook(null), { size: 100, font: 'standard' });
  assert.deepEqual(savedTextLook({ getItem: () => { throw new Error('blocked'); } }), { size: 100, font: 'standard' });
});

test('one step up, one down, and back to normal; the ends hold', () => {
  assert.equal(stepSize(100, 1), 110);
  assert.equal(stepSize(100, -1), 90);
  assert.equal(stepSize(175, 0), 100);
  assert.equal(stepSize(200, 1), 200);
  assert.equal(stepSize(85, -1), 85);
});

test('the size goes on <html> in pixels, the font as --font-main', () => {
  const root = fakeRoot();
  applyTextLook(root, { size: 150, font: 'readable' });
  assert.equal(root.style.fontSize, '24px');
  assert.equal(root.attrs['data-text-size'], '150');
  assert.match(root.props['--font-main'], /Atkinson Hyperlegible Next/);
  applyTextLook(root, { size: 85, font: 'standard' });
  assert.equal(root.style.fontSize, '13.6px');
  assert.equal(root.props['--font-main'], undefined, 'standard leaves the font to the theme');
});

test('every chosen font keeps the script font of Persian, Arabic, Chinese and Japanese', () => {
  for (const [id, stack] of Object.entries(FONTS)) {
    if (stack) assert.match(stack, /var\(--font-script\)/, id);
  }
});

test('setTextLook saves both choices and tells the settings page', () => {
  const storage = memory();
  const root = fakeRoot();
  const look = setTextLook(storage, root, { size: 175 });
  assert.deepEqual(look, { size: 175, font: 'standard' });
  assert.equal(storage.data[SIZE_KEY], '175');
  setTextLook(storage, root, { font: 'book' });
  assert.deepEqual(savedTextLook(storage), { size: 175, font: 'book' });
});

test('Ctrl/Cmd + Plus, Minus and 0, also on the number pad; other keys are left alone', () => {
  assert.equal(sizeKey({ ctrlKey: true, key: '+' }), 1);
  assert.equal(sizeKey({ ctrlKey: true, key: '=' }), 1);
  assert.equal(sizeKey({ metaKey: true, key: '-' }), -1);
  assert.equal(sizeKey({ ctrlKey: true, key: '', code: 'NumpadSubtract' }), -1);
  assert.equal(sizeKey({ ctrlKey: true, key: '0' }), 0);
  assert.equal(sizeKey({ ctrlKey: true, key: 'k' }), null);
  assert.equal(sizeKey({ key: '+' }), null, 'without Ctrl it is typing');
  assert.equal(sizeKey({ ctrlKey: true, altKey: true, key: '0' }), null, 'AltGr combinations type characters');
});

test('the keys change the saved size and stop the zoom of the window', () => {
  const handlers = {};
  const win = { addEventListener: (n, fn) => { handlers[n] = fn; }, removeEventListener: (n) => { delete handlers[n]; } };
  const storage = memory({ [SIZE_KEY]: '100' });
  const root = fakeRoot();
  const stop = installTextSizeKeys(win, storage, root);
  let prevented = 0;
  const press = (e) => handlers.keydown({ preventDefault: () => { prevented += 1; }, ...e });
  press({ ctrlKey: true, key: '+' });
  press({ ctrlKey: true, key: '+' });
  assert.equal(storage.data[SIZE_KEY], '125');
  assert.equal(root.style.fontSize, '20px');
  press({ ctrlKey: true, key: '0' });
  assert.equal(storage.data[SIZE_KEY], '100');
  press({ ctrlKey: true, key: 'k' });
  assert.equal(prevented, 3);
  stop();
  assert.equal(handlers.keydown, undefined);
});

test('the bundled fonts are files of the app, never loaded from the internet', () => {
  const css = read('fonts.css');
  const urls = [...css.matchAll(/url\('([^']+)'\)/g)].map((m) => m[1]);
  assert.ok(urls.length >= 7);
  for (const u of urls) {
    assert.match(u, /^\.\/assets\/fonts\/[\w-]+\.woff2$/, u);
    assert.ok(fs.existsSync(path.join(src, u)), u);
  }
  assert.doesNotMatch(css, /https?:/);
  for (const name of ['Inter', 'Atkinson Hyperlegible Next', 'Literata', 'OpenDyslexic']) assert.match(css, new RegExp(`font-family: '${name}'`));
  assert.match(read('main.jsx'), /import '\.\/fonts\.css'/);
  assert.match(read('main.jsx'), /applyTextLook\(document\.documentElement, savedTextLook\(localStorage\)\)/);
});

test('in the desktop app the step comes from the main process, which keeps Electron from zooming too', () => {
  let send = null;
  let stopped = false;
  const win = {
    addEventListener() {}, removeEventListener() {},
    starkllmDesktop: { textSize: { onStep: (cb) => { send = cb; return () => { stopped = true; }; } } },
  };
  const storage = memory({ [SIZE_KEY]: '150' });
  const root = fakeRoot();
  const stop = installTextSizeKeys(win, storage, root);
  send(1);
  assert.equal(storage.data[SIZE_KEY], '175');
  send('evil');
  assert.equal(storage.data[SIZE_KEY], '175');
  send(0);
  assert.equal(storage.data[SIZE_KEY], '100');
  stop();
  assert.ok(stopped);
});

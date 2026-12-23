// The browser window wears the chosen theme (utils/browserTheme.js -> desktop/webtask-titlebar.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { WINDOW_COLOURS, followTheme } from '../src/utils/browserTheme.js';

const read = (p) => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test('every colour the window wants is sent, from colours every theme has', () => {
  const names = read('../desktop/webtask-titlebar.js').match(/const NAMES = \[([^\]]+)\]/)[1].match(/\w+/g);
  assert.deepEqual([...Object.keys(WINDOW_COLOURS), 'strip'].sort(), names.sort());
  const css = read('src/index.css') + read('src/themes-extra.css');
  for (const name of new Set(Object.values(WINDOW_COLOURS).flat())) assert.ok(css.includes(`${name}:`), name);
});

test('it starts with the app and does nothing in an ordinary browser or on a Mac', () => {
  assert.match(read('src/main.jsx'), /setAttribute\('data-scheme'[\s\S]*followTheme\(\);/);
  followTheme(null);
  followTheme({ available: false, theme() { throw new Error('not here'); } });
});

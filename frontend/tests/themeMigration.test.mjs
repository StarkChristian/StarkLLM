// Removed themes move on (2.8: Liquid Glass to Midnight, the theme nearest in look); the defaults (dark: Doodle Night, light: Paper);
// data-scheme for every theme.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { migrateTheme, savedTheme, schemeOf, THEME_IDS, THEME_MIGRATIONS, DEFAULT_DARK, DEFAULT_LIGHT } from '../src/utils/themeIds.js';

const store = (v) => { const m = new Map(v === undefined ? [] : [['ui_theme', v]]); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, x) => m.set(k, x), m }; };

test('Liquid Glass users move to Midnight, a dark theme, and the move is saved', () => {
  assert.equal(migrateTheme('glass'), 'midnight');
  assert.equal(schemeOf('midnight'), 'dark');
  const s = store('glass');
  assert.equal(savedTheme(s), 'midnight');
  assert.equal(s.m.get('ui_theme'), 'midnight');
  for (const to of Object.values(THEME_MIGRATIONS)) assert.ok(THEME_IDS.includes(to));
});

test('every theme of the list stays as it is; nothing saved or an unknown id gives the default dark theme, Doodle Night', () => {
  for (const id of THEME_IDS) {
    const s = store(id);
    assert.equal(savedTheme(s), id);
    assert.equal(s.m.get('ui_theme'), id);
  }
  assert.equal(DEFAULT_DARK, 'doodle-night');
  assert.equal(schemeOf(DEFAULT_DARK), 'dark');
  assert.equal(DEFAULT_LIGHT, 'paper');
  assert.equal(schemeOf(DEFAULT_LIGHT), 'light');
  const empty = store();
  assert.equal(savedTheme(empty), 'doodle-night');
  assert.equal(empty.m.has('ui_theme'), false, 'nothing is written when nothing was chosen');
  assert.equal(migrateTheme('daylight'), 'doodle-night', 'Daylight never shipped');
  assert.equal(savedTheme({ getItem: () => { throw new Error('blocked'); }, setItem: () => {} }), 'doodle-night');
});

test('every place that sets data-theme also sets data-scheme, and reads the saved theme through savedTheme()', () => {
  const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
  for (const f of ['../src/main.jsx', '../src/utils/themes.js', '../src/components/Settings.jsx']) {
    const src = read(f);
    const themes = (src.match(/setAttribute\('data-theme'/g) || []).length;
    assert.ok(themes > 0, f);
    assert.equal((src.match(/setAttribute\('data-scheme'/g) || []).length, themes, f);
    assert.doesNotMatch(src, /getItem\('ui_theme'\)/, `${f}: read the theme with savedTheme()`);
  }
});

// Removed themes move on (2.8: Liquid Glass to Midnight, the theme nearest in look); the defaults (dark: Doodle Night, light: Paper);
// data-scheme for every theme.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { migrateTheme, savedTheme, schemeOf, THEME_IDS, THEME_MIGRATIONS, DEFAULT_DARK, DEFAULT_LIGHT, OLD_DEFAULT, USED_MARKER } from '../src/utils/themeIds.js';

const store = (v, more = {}) => { const m = new Map([...(v === undefined ? [] : [['ui_theme', v]]), ...Object.entries(more)]); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, x) => m.set(k, x), m }; };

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

test('a new installation gets Doodle Night, saved once, and keeps it after the first-start wizard', () => {
  const s = store();
  assert.equal(savedTheme(s), 'doodle-night');
  assert.equal(s.m.get('ui_theme'), 'doodle-night');
  s.setItem(USED_MARKER, 'true');   // the wizard is finished
  assert.equal(savedTheme(s), 'doodle-night');
});

test('an installation used before 2.8 without a chosen theme keeps Midnight Indigo, saved once', () => {
  assert.equal(OLD_DEFAULT, 'dark');
  assert.equal(USED_MARKER, 'starkllm_onboarding_done');
  // App.jsx writes the marker when the wizard is finished, and reads it the same way
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /localStorage\.setItem\('starkllm_onboarding_done', 'true'\)/);
  const s = store(undefined, { [USED_MARKER]: 'true' });
  assert.equal(savedTheme(s), 'dark');
  assert.equal(s.m.get('ui_theme'), 'dark');
  assert.equal(savedTheme(s), 'dark');
  // a theme chosen before is never touched by the marker
  assert.equal(savedTheme(store('stars', { [USED_MARKER]: 'true' })), 'stars');
});

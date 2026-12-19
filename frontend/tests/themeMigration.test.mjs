// Removed themes move on (2.8: Liquid Glass to Midnight, the theme nearest in look); the defaults (dark: Doodle Night, light: Paper);
// data-scheme for every theme; 2.8.1: Doodle Night for everyone who never chose a theme.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { migrateTheme, savedTheme, schemeOf, THEME_IDS, THEME_MIGRATIONS, DEFAULT_DARK, DEFAULT_LIGHT, OLD_DEFAULT, CHOSEN_MARKER, MOVE_MARKER } from '../src/utils/themeIds.js';

const store = (v, more = {}) => { const m = new Map([...(v === undefined ? [] : [['ui_theme', v]]), ...Object.entries(more)]); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, x) => m.set(k, x), m }; };

test('Liquid Glass users move to Midnight, a dark theme, and the move is saved', () => {
  assert.equal(migrateTheme('glass'), 'midnight');
  assert.equal(schemeOf('midnight'), 'dark');
  const s = store('glass');
  assert.equal(savedTheme(s), 'midnight');
  assert.equal(s.m.get('ui_theme'), 'midnight');
  for (const to of Object.values(THEME_MIGRATIONS)) assert.ok(THEME_IDS.includes(to));
});

test('every chosen theme stays as it is; nothing saved or an unknown id gives the default dark theme, Doodle Night', () => {
  for (const id of THEME_IDS) {
    for (const s of [store(id, { [CHOSEN_MARKER]: 'true' }), store(id, { [MOVE_MARKER]: 'true' })]) {
      assert.equal(savedTheme(s), id);
      assert.equal(s.m.get('ui_theme'), id);
    }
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
  for (const f of ['../src/main.jsx', '../src/utils/themes.js']) {
    const src = read(f);
    const themes = (src.match(/setAttribute\('data-theme'/g) || []).length;
    assert.ok(themes > 0, f);
    assert.equal((src.match(/setAttribute\('data-scheme'/g) || []).length, themes, f);
    assert.doesNotMatch(src, /getItem\('ui_theme'\)/, `${f}: read the theme with savedTheme()`);
  }
  // Settings itself sets neither: it uses applyTheme of themes.js
  assert.doesNotMatch(read('../src/components/SettingsLook.jsx'), /data-scheme|ui_theme|setAttribute/);
});

test('a new installation and a used one without a saved theme get Doodle Night, which is not written', () => {
  for (const s of [store(), store(undefined, { starkllm_onboarding_done: 'true' })]) {
    assert.equal(savedTheme(s), 'doodle-night');
    assert.equal(s.m.has('ui_theme'), false, 'the default is not saved, so it stays the default');
    assert.equal(s.m.get(MOVE_MARKER), 'true');
    assert.equal(savedTheme(s), 'doodle-night');
  }
});

test('2.8.1: the Midnight Indigo 2.8.0 saved by itself moves to Doodle Night once; a later pick of it stays', () => {
  assert.equal(OLD_DEFAULT, 'dark');
  assert.equal(MOVE_MARKER, 'ui_theme_default_v281');
  const s = store('dark', { starkllm_onboarding_done: 'true' });
  assert.equal(savedTheme(s), 'doodle-night');
  assert.equal(s.m.get('ui_theme'), 'doodle-night');
  assert.equal(s.m.get(MOVE_MARKER), 'true');
  // the user picks Midnight Indigo again (applyTheme writes the theme and CHOSEN_MARKER): it stays
  s.setItem('ui_theme', 'dark'); s.setItem(CHOSEN_MARKER, 'true');
  assert.equal(savedTheme(s), 'dark');
  // after the one-time move even a 'dark' without the marker stays (the move runs only once)
  assert.equal(savedTheme(store('dark', { [MOVE_MARKER]: 'true' })), 'dark');
  // a Midnight Indigo picked in 2.8.1 before the move ran (marker set) is not moved
  assert.equal(savedTheme(store('dark', { [CHOSEN_MARKER]: 'true' })), 'dark');
  // other saved themes are never moved
  const o = store('stars', { starkllm_onboarding_done: 'true' });
  assert.equal(savedTheme(o), 'stars');
  assert.equal(o.m.get('ui_theme'), 'stars');
});

test('picking a theme in Settings or the sidebar marks it as chosen (applyTheme)', () => {
  const src = readFileSync(new URL('../src/utils/themes.js', import.meta.url), 'utf8');
  assert.match(src, /export function applyTheme[\s\S]*?localStorage\.setItem\(CHOSEN_MARKER, 'true'\)[\s\S]*?\n}/);
  for (const f of ['../src/components/SettingsLook.jsx', '../src/components/Sidebar.jsx']) {
    assert.match(readFileSync(new URL(f, import.meta.url), 'utf8'), /applyTheme\((newTheme|themeId)\)/, f);
  }
  assert.equal(CHOSEN_MARKER, 'ui_theme_chosen');
});

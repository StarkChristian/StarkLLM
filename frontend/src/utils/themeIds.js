/**
 * The theme ids, the defaults and the move from removed themes (no interface texts here, so tests can import it).
 * An id is saved in the settings (localStorage ui_theme) and never changes its meaning.
 */
import { EXTRA_THEMES } from './themesExtra.js';

/** the themes of index.css (2.7 and older), in the order of the list */
export const CURRENT_IDS = ['dark', 'pink', 'black', 'emerald', 'amber', 'nord', 'light', 'doodle', 'doodle-night', 'flowers', 'matrix', 'stars'];
export const THEME_IDS = [...CURRENT_IDS, ...EXTRA_THEMES.map((th) => th.id)];
export const LIGHT_IDS = ['light', 'doodle', 'flowers', ...EXTRA_THEMES.filter((th) => th.scheme === 'light').map((th) => th.id)];

/** default dark theme and default light theme (owner's choice: Doodle Night and Paper; Midnight Indigo was the default
 * up to 2.7) */
export const DEFAULT_DARK = 'doodle-night';
export const DEFAULT_LIGHT = 'paper';

/** removed themes and where their users go: Liquid Glass (removed in 2.8) to the nearest dark theme in look (Midnight:
 * dark slate with a violet accent), not to the default */
export const THEME_MIGRATIONS = { glass: 'midnight' };

/** the theme to show for a saved id: removed ones move on, unknown or empty ones get the default dark theme */
export function migrateTheme(id) {
  const next = THEME_MIGRATIONS[id] || id;
  return THEME_IDS.includes(next) ? next : DEFAULT_DARK;
}

/** 'light' or 'dark': <html data-scheme> (styles that apply to every light theme use [data-scheme="light"]) */
export const schemeOf = (id) => (LIGHT_IDS.includes(id) ? 'light' : 'dark');

/** Midnight Indigo: the default up to 2.7; 2.8.0 saved it by itself for installations used before that never chose */
export const OLD_DEFAULT = 'dark';
/** set when someone picks a theme (applyTheme in themes.js: Settings and the sidebar menu), since 2.8.1 */
export const CHOSEN_MARKER = 'ui_theme_chosen';
/** set once by savedTheme() since 2.8.1: the one-time move of the Midnight Indigo 2.8.0 saved by itself is done */
export const MOVE_MARKER = 'ui_theme_default_v281';

/**
 * The saved theme, moved on and written back when it was removed. Nothing saved gives DEFAULT_DARK, Doodle Night (not
 * written, so a later default reaches everyone who never chose). 2.8.0 saved Midnight Indigo by itself for
 * installations used before, and that cannot be told apart from a deliberate choice: once (MOVE_MARKER), a saved
 * Midnight Indigo without CHOSEN_MARKER moves to Doodle Night. Every other saved theme stays.
 */
export function savedTheme(storage) {
  let raw = null;
  let moveDone = true;
  let chosen = false;
  try {
    raw = storage.getItem('ui_theme');
    moveDone = storage.getItem(MOVE_MARKER) === 'true';
    chosen = storage.getItem(CHOSEN_MARKER) === 'true';
  } catch (_) { /* no storage */ }
  let id = raw ? migrateTheme(raw) : DEFAULT_DARK;
  if (!moveDone) {
    if (raw === OLD_DEFAULT && !chosen) id = DEFAULT_DARK;
    try { storage.setItem(MOVE_MARKER, 'true'); } catch (_) { /* no storage */ }
  }
  if (raw && raw !== id) {
    try { storage.setItem('ui_theme', id); } catch (_) { /* no storage */ }
  }
  return id;
}

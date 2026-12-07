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

/** the theme someone who never chose one saw up to 2.7 (Midnight Indigo) */
export const OLD_DEFAULT = 'dark';
/** set when the first-start wizard is finished (App.jsx, since the first version): this installation was used before */
export const USED_MARKER = 'starkllm_onboarding_done';

/**
 * The saved theme, moved on and written back when it was removed. With nothing saved, the default is chosen once and
 * saved: a new installation gets DEFAULT_DARK; an installation that was used before (the wizard was finished) keeps
 * what it showed up to 2.7, Midnight Indigo, so the update does not change the look nobody chose.
 */
export function savedTheme(storage) {
  let raw = null;
  let used = false;
  try { raw = storage.getItem('ui_theme'); used = storage.getItem(USED_MARKER) === 'true'; } catch (_) { /* no storage */ }
  const id = raw ? migrateTheme(raw) : used ? OLD_DEFAULT : DEFAULT_DARK;
  if (raw !== id) {
    try { storage.setItem('ui_theme', id); } catch (_) { /* no storage */ }
  }
  return id;
}

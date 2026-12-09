/**
 * StarkLLM Theme Definitions
 * Curated palette presets for high-aesthetic personalization.
 * The ids never change (they are saved in the settings); the names and descriptions come from themeText() in the
 * interface language.
 */
import { t } from '../i18n';
import { EXTRA_THEMES } from './themesExtra';
import { CHOSEN_MARKER, savedTheme, schemeOf } from './themeIds';

const CURRENT_THEMES = [
  {
    id: 'dark',
    bg: '#05070a',
    card: '#121622',
    accent: '#8c14fc',
    bright: '#b78cff',
    gradient: 'linear-gradient(135deg, #8c14fc, #6a0dc4)'
  },
  {
    id: 'pink',
    bg: '#0a040b',
    card: '#220f28',
    accent: '#f43f5e',
    bright: '#fb7185',
    gradient: 'linear-gradient(135deg, #ec4899, #f43f5e)'
  },
  {
    id: 'black',
    bg: '#000000',
    card: '#101010',
    accent: '#0284c7',
    bright: '#38bdf8',
    gradient: 'linear-gradient(135deg, #0284c7, #38bdf8)'
  },
  {
    id: 'emerald',
    bg: '#030c08',
    card: '#0d281e',
    accent: '#10b981',
    bright: '#34d399',
    gradient: 'linear-gradient(135deg, #10b981, #06b6d4)'
  },
  {
    id: 'amber',
    bg: '#0b0602',
    card: '#26190b',
    accent: '#f59e0b',
    bright: '#fbbf24',
    gradient: 'linear-gradient(135deg, #f59e0b, #ea580c)'
  },
  {
    id: 'nord',
    bg: '#060f18',
    card: '#152c43',
    accent: '#0891b2',
    bright: '#22d3ee',
    gradient: 'linear-gradient(135deg, #06b6d4, #3b82f6)'
  },
  {
    id: 'light',
    bg: '#f0f2f8',
    card: '#ffffff',
    accent: '#8c14fc',
    bright: '#7a10e0',
    gradient: 'linear-gradient(135deg, #ffffff, #f0e8ff)'
  },
  {
    id: 'doodle',
    bg: '#efe6dc',
    card: '#fffdf9',
    accent: '#0f766e',
    bright: '#0d9488',
    gradient: 'linear-gradient(135deg, #0d9488, #14b8a6)',
    pattern: true
  },
  {
    id: 'doodle-night',
    bg: '#0b141a',
    card: '#1f2c33',
    accent: '#14b8a6',
    bright: '#2dd4bf',
    gradient: 'linear-gradient(135deg, #14b8a6, #06b6d4)',
    pattern: true
  },
  {
    id: 'flowers',
    bg: '#fdf2f6',
    card: '#ffffff',
    accent: '#db2777',
    bright: '#ec4899',
    gradient: 'linear-gradient(135deg, #ec4899, #f59e0b)',
    pattern: true
  },
  {
    id: 'matrix',
    bg: '#000a03',
    card: '#02140a',
    accent: '#16a34a',
    bright: '#22c55e',
    gradient: 'linear-gradient(135deg, #16a34a, #4ade80)',
    pattern: true
  },
  {
    id: 'stars',
    bg: '#0a0f24',
    card: '#161e44',
    accent: '#f59e0b',
    bright: '#fbbf24',
    gradient: 'linear-gradient(135deg, #6366f1, #f59e0b)',
    pattern: true
  }
];

/** the list in Settings: the older themes, then the ones added in 2.8 (Liquid Glass was removed in 2.8) */
export const AVAILABLE_THEMES = [
  ...CURRENT_THEMES,
  ...EXTRA_THEMES.map((th) => ({ id: th.id, ...th.picker, bright: th.vars['accent-bright'], ...(th.pattern ? { pattern: true } : {}) })),
];

const THEME_TEXTS = () => ({
  dark: { name: t('Midnight Indigo'), badge: t('Classic'), desc: t('Classic deep slate with rich indigo and violet radiance.') },
  pink: { name: t('Cyberpunk Rose'), badge: t('Cyber Rose'), desc: t('Vibrant neon pink & rose with warm ambient cyber glow.') },
  black: { name: t('OLED Pitch Black'), badge: t('OLED Black'), desc: t('Pure #000000 true black for maximum contrast and battery life.') },
  emerald: { name: t('Matrix Emerald'), badge: t('Matrix Emerald'), desc: t('Obsidian matrix with electric cyber emerald green accents.') },
  amber: { name: t('Sunset Volcano'), badge: t('Sunset Amber'), desc: t('Volcanic slate infused with warm glowing amber & flame accents.') },
  nord: { name: t('Arctic Frost'), badge: t('Arctic Frost'), desc: t('Sub-zero arctic navy with crystalline cyan & blue frost.') },
  light: { name: t('Daylight Minimal'), badge: t('Light theme'), desc: t('Clean daylight aesthetic with soft shadows and crisp contrast.') },
  doodle: { name: t('Doodle Chat'), badge: t('Pattern'), desc: t('Warm paper with little dolls, hearts, letters and stars drawn in the background.') },
  'doodle-night': { name: t('Doodle Night'), badge: t('Default'), desc: t('The doodles on a calm dark chat background.') },
  flowers: { name: t('Flower Meadow'), badge: t('Pattern'), desc: t('Small pink, lilac and peach flowers on soft blush.') },
  matrix: { name: t('Matrix Code'), badge: t('Pattern'), desc: t('Green code rain on black, in a monospace font.') },
  stars: { name: t('Starry Night'), badge: t('Pattern'), desc: t('A quiet night sky full of small stars, with warm gold accents.') },
  midnight: { name: t('Midnight'), badge: t('Dark theme'), desc: t('Calm dark slate with a violet accent and a soft blue glow behind the gold logo.') },
  oled: { name: t('True Black'), badge: t('Dark theme'), desc: t('Pure black with a sky-blue accent and a silver logo, for OLED screens.') },
  ember: { name: t('Ember'), badge: t('Dark theme'), desc: t('Warm charcoal with an orange accent and a violet logo.') },
  fjord: { name: t('Fjord'), badge: t('Dark theme'), desc: t('Deep blue-grey with a cyan accent and a gold logo.') },
  forest: { name: t('Forest'), badge: t('Dark theme'), desc: t('Dark green-grey with a mint accent and a gold logo.') },
  paper: { name: t('Paper'), badge: t('Default light'), desc: t('Warm paper with a blue accent and an ink logo, easy on the eyes.') },
  'contrast-dark': { name: t('High Contrast Dark'), badge: t('High contrast'), desc: t('Black and white with a yellow accent and thick focus rings.') },
  'contrast-light': { name: t('High Contrast Light'), badge: t('High contrast'), desc: t('White and black with a deep blue accent and thick focus rings.') },
  rose: { name: t('Rose Dusk'), badge: t('Dark theme'), desc: t('Dark plum with a pink accent and a silver logo.') },
  mist: { name: t('Mist'), badge: t('Light theme'), desc: t('Cool light grey with a teal accent and a bronze logo.') },
  'doodle-plus': { name: t('Doodle'), badge: t('Pattern'), desc: t('The doodles on warm paper, with calmer colours and a violet logo.') },
});

/** Name, badge and description of a theme in the interface language (read while rendering). */
export function themeText(themeId) {
  return THEME_TEXTS()[themeId] || { name: themeId, badge: '', desc: '' };
}

/** Show a theme the user picked (Settings, sidebar menu): <html data-theme> and data-scheme (light or dark), save it and
 * mark it as chosen, so a later change of the default never touches it. */
export function applyTheme(themeId) {
  document.documentElement.setAttribute('data-theme', themeId);
  document.documentElement.setAttribute('data-scheme', schemeOf(themeId));
  localStorage.setItem('ui_theme', themeId);
  localStorage.setItem(CHOSEN_MARKER, 'true');
}

/** The saved theme; a removed theme moves to its replacement (Liquid Glass to Midnight), nothing saved gives Doodle Night. */
export function getCurrentTheme() {
  return savedTheme(localStorage);
}

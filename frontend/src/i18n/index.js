// UI languages: English (the source) and one file per other language, src/i18n/<code>.json (German today).
// The English text is the key: t('Knowledge Base') gives the translation when the UI language has one, else the
// English text. So a missing translation shows English, never a key or an empty label.
// {name} placeholders: t('Updated: {time}', { time }).
// The language is the user's choice in Settings, else the language of the system when there is a file for it, else
// English. Changing it reloads the page, so every component simply calls t() while rendering.
// Adding a language: add the file, nothing else (docs/adding-a-language.md). A new feature's texts go into
// src/i18n/parts/<feature>/<code>.json (parts.js).
import { SOURCE_LANGUAGE, CALENDARS, languageList, pickLanguage, localeFor, applyLanguage, formatValues, noticeLanguage } from './locales.js';
import { macWords } from './thisComputer.js';
import MAC_TEXTS from './mac/texts.json';
import { withParts } from './parts.js';

const FILES = import.meta.glob('./*.json', { eager: true, import: 'default' });
const PARTS = import.meta.glob('./parts/*/*.json', { eager: true, import: 'default' });
const SHARED = {};
for (const [path, dictionary] of Object.entries(FILES)) {
  const code = path.match(/\.\/([\w-]+)\.json$/)?.[1];
  if (code && code !== SOURCE_LANGUAGE) SHARED[code] = dictionary;
}
const DICTIONARIES = withParts(SHARED, PARTS);

export const LANGUAGES = languageList(Object.keys(DICTIONARIES));
const CODES = LANGUAGES.map((l) => l.code);
const STORAGE_KEY = 'starkllm_language';
const CALENDAR_KEY = 'starkllm_calendar';

function systemLanguages() {
  if (typeof navigator === 'undefined') return [];
  return navigator.languages?.length ? [...navigator.languages] : [navigator.language].filter(Boolean);
}

function savedLanguage() {
  try { return localStorage.getItem(STORAGE_KEY); } catch { return null; /* private mode */ }
}

// the user's choice always wins; the system's language only while there is none (the desktop app puts a choice it
// kept back into the storage before the page starts: desktop/preload.js)
let current = pickLanguage(savedLanguage(), systemLanguages(), CODES);
// the desktop app says that it runs on a Mac; everywhere else the texts stay as they are
export const ON_MAC = Boolean(typeof window !== 'undefined' && window.starkllmDesktop?.onMac);
// a text about Windows itself (its key store, BitLocker) has a text of its own for the Mac, in mac/texts.json
const textIn = (lang, text) => {
  const own = ON_MAC && Object.hasOwn(MAC_TEXTS, text) && MAC_TEXTS[text];
  if (own) return own[lang] || own.en;
  const out = DICTIONARIES[lang]?.[text] || text;
  return ON_MAC ? macWords(out) : out;
};

export function language() {
  return current;
}

/** The locale for dates, times and numbers in the current UI language ("en-GB", "en-US", "de-AT", "fr", ...). */
export function locale() {
  return localeFor(current, systemLanguages(), calendar());
}

/** The calendar the user chose for dates: 'auto' (the one of the language), 'gregory', 'persian' or 'islamic-umalqura'. */
export function calendar() {
  let saved = null;
  try { saved = localStorage.getItem(CALENDAR_KEY); } catch { /* private mode */ }
  return CALENDARS.includes(saved) ? saved : 'auto';
}

/** Today in a calendar, in the current language: the example on the choices of Settings. */
export function calendarExample(choice, now = new Date()) {
  return now.toLocaleDateString(localeFor(current, systemLanguages(), choice), { day: 'numeric', month: 'long', year: 'numeric' });
}

export function setCalendar(choice) {
  if (!CALENDARS.includes(choice) || choice === calendar()) return;
  try { localStorage.setItem(CALENDAR_KEY, choice); } catch { return; /* private mode: it could not be kept */ }
  window.location.reload();
}

export function setLanguage(code) {
  if (!CODES.includes(code) || code === current) return;
  try { localStorage.setItem(STORAGE_KEY, code); } catch { /* private mode */ }
  current = code;
  applyLanguage(document, code);
  window.location.reload();
}

// numbers in {placeholders} are written in the locale's digits (locales.js, formatCount: the digit rule of §53)
let valueLocale = null;
export function t(text, values) {
  let out = textIn(current, text);
  if (values) {
    const shown = formatValues(values, valueLocale || (valueLocale = locale()));
    out = out.replace(/\{(\w+)\}/g, (m, k) => (k in shown ? String(shown[k]) : m));
  }
  return out;
}

/** The language of an answer's notices, warnings and tips (locales.js, noticeLanguage): the one the engine kept with the
 * answer when the app has it, else the interface language. */
export function answerLanguage(msg) {
  return noticeLanguage(msg && msg.answerLanguage, CODES, current);
}

/** The locale of a language for dates, numbers and lists: the interface's own for the interface language. */
export function localeIn(lang) {
  return !lang || lang === current ? locale() : localeFor(lang, systemLanguages(), calendar());
}

/** t() in another of the app's languages: the notices inside an answer follow the language of the answer, not of the
 * interface (2.8: a Persian question in the Arabic interface had Arabic boxes around its Persian answer). */
export function tIn(lang, text, values) {
  if (!lang || lang === current) return t(text, values);
  let out = textIn(lang, text);
  if (values) {
    const shown = formatValues(values, localeIn(lang));
    out = out.replace(/\{(\w+)\}/g, (m, k) => (k in shown ? String(shown[k]) : m));
  }
  return out;
}

/** The text in the source language and in every UI language: to know a line the app wrote, whichever language the
 * interface had then ("Result of the tool {tool}:", utils/toolResult.js). */
export function translationsOf(text) {
  return [text, ...Object.values(DICTIONARIES).map((d) => d[text]).filter(Boolean)];
}

if (typeof document !== 'undefined') {
  // the desktop app (dialogs, tray menu) follows the interface language; the browser has no such bridge
  try {
    window.starkllmDesktop?.setCalendar?.(calendar());
    window.starkllmDesktop?.setLanguage?.(current, CODES.includes(savedLanguage())); // only a choice is kept there
  } catch { /* not in the desktop app */ }
  applyLanguage(document, current); // lang and dir="rtl" for Arabic and Persian
}

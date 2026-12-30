// The texts of the desktop app (dialogs, tray menu, start screen, start-up problems) in the interface languages.
// Same idea as the web UI (frontend/src/i18n): the English text is the key, and a missing translation shows English.
//   t('StarkLLM {version} is available.', { version })
// The language is the one the user chose in Settings (the page tells the desktop app through the preload bridge) or,
// before that, the language of Windows when there is a file for it. A new feature's texts: locales/parts/<feature>/<code>.json
// (readDictionary). Adding a language: add locales/<code>.json and
// the code to LANGUAGES (docs/adding-a-language.md). Texts that are drafted by an AI need a native speaker's review.
const fs = require('fs');
const path = require('path');
const { macWords } = require('./this-computer');
const MAC_TEXTS = require('./locales-mac.json'); // texts that differ on a Mac by more than the word "PC"

// by total number of speakers, largest first: the order and its source are in frontend/src/i18n/locales.js
const LANGUAGES = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'pt', 'ru', 'id', 'de', 'ja', 'tr', 'fa', 'it'];
// languages written from right to left: their pages (start screen, unlock page, problems page, browser bar) get dir="rtl"
const RIGHT_TO_LEFT = new Set(['ar', 'fa', 'he', 'ur']);
let current = 'en';
let onMac = false;
const cache = {};

const readJson = (file) => {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    return {};
  }
};

/**
 * The texts of one language: dir/<code>.json plus the texts of each feature, dir/parts/<feature>/<code>.json (a new
 * feature's texts go there instead of the end of the shared file, docs/adding-a-language.md). A missing or broken file
 * gives no texts, so the text shows in English.
 */
function readDictionary(dir, code) {
  const out = readJson(path.join(dir, `${code}.json`));
  let features = [];
  try {
    features = fs.readdirSync(path.join(dir, 'parts'), { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name).sort();
  } catch {
    /* no parts yet */
  }
  for (const feature of features) Object.assign(out, readJson(path.join(dir, 'parts', feature, `${code}.json`)));
  return out;
}

function dictionary(code) {
  if (code === 'en') return null;
  if (!cache[code]) cache[code] = readDictionary(path.join(__dirname, 'locales'), code);
  return cache[code];
}

/** "de-AT" / "fr_FR" / "tr" -> "de" / "fr" / "tr" when there is a file for it, else null. */
function supported(tag) {
  const code = String(tag || '').toLowerCase().split(/[-_]/)[0];
  return LANGUAGES.includes(code) ? code : null;
}

function language() {
  return current;
}

/** 'rtl' for Arabic and Persian, else 'ltr': the dir of the desktop app's own pages. */
function direction(code = current) {
  return RIGHT_TO_LEFT.has(code) ? 'rtl' : 'ltr';
}

// The calendar of dates (frontend/src/i18n/locales.js has the same rule): the user's choice, else the language's own
const CALENDARS = ['auto', 'gregory', 'persian', 'islamic-umalqura'];
let calendar = 'auto';

/** true when the choice is a known one and changed something. */
function setCalendar(choice) {
  if (!CALENDARS.includes(choice) || choice === calendar) return false;
  calendar = choice;
  return true;
}

/** The locale for dates: "fa-u-ca-persian", "fa-u-ca-gregory", "de". */
function dateLocale() {
  const own = { fa: 'persian', ar: 'gregory' }[current];
  const use = calendar === 'auto' ? own : calendar;
  return use ? `${current}-u-ca-${use}` : current;
}

function setLanguage(code) {
  const ok = supported(code);
  if (ok) current = ok;
  return current;
}

/**
 * Picks the language at start: the saved choice (userData/language.json), else the system's, else English.
 * dir: the user-data folder; systemLocale: app.getLocale().
 */
function init(dir, systemLocale) {
  return setLanguage(savedChoice(dir) || supported(systemLocale) || 'en');
}

/** The language saved in userData/language.json, or null. The page (frontend/src/i18n) keeps the user's choice in its
 * local storage; when that storage is empty (a new page origin, cleared site data) the preload puts this one back, so
 * a choice once made is never replaced by the language of Windows. */
function savedChoice(dir) {
  try {
    return supported(JSON.parse(fs.readFileSync(path.join(dir, 'language.json'), 'utf8')).language);
  } catch { return null; /* not chosen yet */ }
}

/** Remembers the user's choice, so the desktop app starts in it before the page is loaded. */
function save(dir, code) {
  const ok = supported(code);
  if (!ok) return false;
  try {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'language.json'), JSON.stringify({ language: ok }));
  } catch { return false; }
  return true;
}

/** On a Mac the texts say "Mac" where they say "PC" (this-computer.js): main.js says it once, at the start. */
function setPlatform(platform) {
  onMac = platform === 'darwin';
}

function textIn(code, text) {
  const own = onMac && Object.hasOwn(MAC_TEXTS, text) && MAC_TEXTS[text];
  if (own) return own[code] || own.en;
  const dict = dictionary(code);
  const out = (dict && dict[text]) || text;
  return onMac ? macWords(out) : out;
}

/** The English text with its values filled in: for the log, which stays English whatever the user's language. */
function format(text, values) {
  return values ? text.replace(/\{(\w+)\}/g, (m, k) => (k in values ? String(values[k]) : m)) : text;
}

function t(text, values) {
  return format(textIn(current, text), values);
}

/** The text in a language other than the interface's: a web task writes its fixed texts in the task's language. */
function tIn(code, text, values) {
  return format(textIn(supported(code) || 'en', text), values);
}

module.exports = { t, tIn, format, readDictionary, init, save, savedChoice, language, direction, setLanguage, supported, LANGUAGES, setCalendar, dateLocale, setPlatform };

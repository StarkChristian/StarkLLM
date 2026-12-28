// Pure helpers of the UI languages (no build tool needed, so node can test them): which languages exist, which one
// to use, how a language is written, and which locale formats its dates and numbers.
// Adding a language is adding one file: src/i18n/<code>.json (docs/adding-a-language.md). Names come from the browser
// (Intl.DisplayNames), so the file holds nothing but translations.

export const SOURCE_LANGUAGE = 'en'; // the English text is the key of every translation; also the fallback
const RIGHT_TO_LEFT = new Set(['ar', 'fa', 'he', 'ur', 'ps', 'sd', 'yi']);

const base = (tag) => String(tag || '').toLowerCase().split(/[-_]/)[0];

// an interface text written in one variant of its language is named with it: "português (Brasil)", not "português"
const VARIANTS = { pt: 'pt-BR' };

function displayName(code, inLanguage) {
  try {
    return new Intl.DisplayNames([inLanguage], { type: 'language' }).of(VARIANTS[code] || code) || code;
  } catch {
    return code;
  }
}

/** The name of a language written in another language: languageName('fr', 'de') is "Französisch". */
export function languageName(code, inLanguage) {
  return displayName(code, inLanguage);
}

/** 'rtl' for languages written from right to left (Arabic, Persian, ...), else 'ltr'. */
export function directionOf(code) {
  return RIGHT_TO_LEFT.has(base(code)) ? 'rtl' : 'ltr';
}

/** The language of the notices, warnings and tips inside an answer: the language the engine kept with the answer
 * (the question's, api/chat.py notice_language) when the app has it, else the interface language. Interface chrome
 * (buttons, menus, the message box) always keeps the interface language. */
export function noticeLanguage(answerLang, codes, uiLang) {
  const code = base(answerLang);
  return code && (codes || []).includes(code) ? code : uiLang;
}

/** Sets the language and the direction of the page (<html lang="fa" dir="rtl">); the whole layout follows dir. */
export function applyLanguage(doc, code) {
  if (!doc?.documentElement) return;
  doc.documentElement.lang = code;
  doc.documentElement.dir = directionOf(code);
}

// The order of every list a user picks a language from (owner's decision of 2 Dec 2026): by the total number of
// speakers, first and second language together, largest first. Millions of speakers from Ethnologue 2026, "What are the
// top 200 most spoken languages?" (ethnologue.com/insights/ethnologue200), as tabled in Wikipedia, "List of languages by
// total number of speakers" (read 2 Dec 2026). Chinese is Mandarin Chinese, German is Standard German, Persian is
// Iranian Persian. Arabic is Modern Standard Arabic, the Arabic the interface is written in: that list has no entry
// for the macrolanguage and counts each spoken variety on its own (Egyptian Arabic: 118).
// The same order by hand: desktop/i18n.js, mobile/android/.../res/xml/locales_config.xml, website src/i18n/ui.ts.
export const TOTAL_SPEAKERS_MILLIONS = { en: 1493, zh: 1183, hi: 609, es: 561, ar: 335, fr: 334, pt: 269, ru: 253, id: 252, de: 133, ja: 126, tr: 94, fa: 82, it: 66 };

/** [{ code, name (English), nativeName, dir }]: by total speakers, largest first; a language without a figure after them, by English name. */
export function languageList(codes) {
  const all = [...new Set([SOURCE_LANGUAGE, ...codes])].map((code) => ({
    code,
    name: displayName(code, 'en'),
    nativeName: displayName(code, code),
    dir: directionOf(code),
  }));
  const speakers = (l) => TOTAL_SPEAKERS_MILLIONS[base(l.code)] || 0;
  return all.sort((a, b) => speakers(b) - speakers(a) || a.name.localeCompare(b.name, 'en'));
}

/** The language to show: the user's saved choice, else the first language of the system we have a file for, else English. */
export function pickLanguage(saved, systemLanguages, codes) {
  if (saved && codes.includes(saved)) return saved;
  for (const tag of systemLanguages || []) {
    const code = base(tag);
    if (codes.includes(code)) return code;
  }
  return SOURCE_LANGUAGE;
}

/**
 * The locale that formats dates, times and numbers. A system locale of the same language wins (an American on an
 * English UI sees 12/15/2026, a Briton 15/12/2026, an Austrian on a German UI "15.12.2026" with Austrian numbers);
 * else the language itself, English as en-GB (day before month, 24-hour clock) because it is the least surprising.
 */
export function localeFor(code, systemLanguages, calendar) {
  const same = (systemLanguages || []).find((tag) => base(tag) === code && /[-_]/.test(tag));
  const tag = same ? same.replace('_', '-') : code === SOURCE_LANGUAGE ? 'en-GB' : code;
  return CALENDARS.includes(calendar) && calendar !== 'auto' ? calendarLocale(tag, calendar) : withCalendar(tag);
}

// The calendar of the dates the UI writes. Persian: the Solar Hijri calendar ("\u06f8 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5"; the owner's decision of
// 29 Nov 2026), so deadlines, the inbox, chat timestamps, the dashboard and the tax preview read as a Persian reader
// expects; a deadline taken from a letter also shows the letter's Gregorian date (gregorianDay). Arabic: Gregorian, as
// letters and bills in Arab countries are (ar-SA would default to the Islamic calendar). A calendar the system locale
// names ("ar-SA-u-ca-islamic") is kept. Chromium's ICU (Electron) has the Persian calendar; Node has it too, so the
// tests run the same code.
// The user can choose the calendar (Settings > Language & Locale; owner's wish of 30 Nov 2026: a Persian reader in Europe
// lives with Gregorian dates). 'auto' is the calendar of the language, as described above. The digits and the language
// stay as they are.
export const CALENDARS = ['auto', 'gregory', 'persian', 'islamic-umalqura'];
const CALENDAR = { fa: 'persian', ar: 'gregory' };
function withCalendar(tag) {
  const calendar = CALENDAR[base(tag)];
  if (!calendar || /-u-(.+-)?ca-/.test(tag)) return tag;
  return tag.includes('-u-') ? `${tag}-ca-${calendar}` : `${tag}-u-ca-${calendar}`;
}

/** The same locale with the Gregorian calendar: 'fa-u-ca-persian' -> 'fa-u-ca-gregory', 'fa-IR' -> 'fa-IR-u-ca-gregory'. */
export function gregorianLocale(locale) {
  return calendarLocale(locale, 'gregory');
}

/** The same locale with another calendar ("islamic-umalqura" is one calendar name of two parts). */
export function calendarLocale(locale, calendar) {
  const tag = String(locale || '');
  if (/-u-(.+-)?ca-[a-z0-9]+/i.test(tag)) return tag.replace(/(-u-(?:.+-)?ca-)[a-z0-9]{3,8}(?:-[a-z0-9]{3,8})*/i, `$1${calendar}`);
  return tag.includes('-u-') ? `${tag}-ca-${calendar}` : `${tag}-u-ca-${calendar}`;
}

/** true when the locale writes its dates in another calendar than the Gregorian one (Persian: Solar Hijri). */
export function ownCalendar(locale) {
  try {
    return new Intl.DateTimeFormat(locale).resolvedOptions().calendar !== 'gregory';
  } catch {
    return false;
  }
}

/**
 * The Gregorian date of a deadline taken from a letter, for a UI whose calendar is another one: the Persian UI shows
 * "\u06f2\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5" and next to it (or in its tooltip) "\u06f1\u06f4 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6", the date the letter itself writes, so it can be
 * found on the page and checked. '' when the UI calendar is Gregorian (every other language, Arabic included).
 * The digits are the locale's, as every number the app writes (the digit rule of #213, formatCount).
 */
export function gregorianDay(iso, locale, options = { day: 'numeric', month: 'long', year: 'numeric' }) {
  return iso && ownCalendar(locale) ? formatDay(iso, gregorianLocale(locale), options) : '';
}

/**
 * The digit rule (§53): every number the app itself writes (counts, pages, days, years, sizes, speeds, and every
 * number passed to t()) is formatted in the locale, so a Persian UI shows Persian digits everywhere ("\u06F5 \u0631\u0648\u0632 \u062F\u06CC\u06AF\u0631",
 * "\u0635\u0641\u062D\u0647\u0654 \u06F1", "\u06F2\u06F0\u06F2\u06F7") instead of a mix of Persian dates and Latin counts. Arabic keeps what its locale gives (Latin
 * digits for "ar", as the dates since #196). Text taken from a document or typed by someone stays as it is written:
 * file names, IDs, reference numbers, code, and amounts quoted word for word from a letter (an amount the app lists
 * gets only the separators of the locale, its digits stay Latin: formatLetterAmount).
 * Product names and versions are names, not numbers the app counts, and stay as written in every language (§54):
 * "Zotero 7", "Qwen 3", "Local REST API (5.6 or newer)", "Apache License 2.0", "IPv6", "14B"; so do technical
 * identifiers (port 993, 0.0.0.0, #000000). Sizes, percentages, ranges and speeds are the app's own numbers: in
 * code they go through formatCount/formatSize (utils/locale.js: count, size, bytes), in a translation they are written
 * in that language's digits ("\u06F4\u06F0\u06F0 MB" in fa.json).
 * Groups only from five digits on, so a year stays "2027" (not "2.027") and 12345 becomes "12.345".
 */
export function formatCount(value, locale, { grouping = true } = {}) {
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value ?? '');
  try {
    return new Intl.NumberFormat(locale, { maximumFractionDigits: 2, useGrouping: grouping ? 'min2' : false }).format(n);
  } catch {
    return String(value);
  }
}

/** The placeholder values of t(): numbers in the locale (formatCount), everything else as it is. */
export function formatValues(values, locale) {
  if (!values) return values;
  const out = {};
  for (const [k, v] of Object.entries(values)) out[k] = typeof v === 'number' ? formatCount(v, locale) : v;
  return out;
}

/** A number as money in a currency, in the locale ("$1,234.56", "1.234,56 $", "1 234,56 €"). */
export function formatMoney(value, currency, locale, decimals = 2) {
  try {
    return new Intl.NumberFormat(locale, { style: 'currency', currency, minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(value);
  } catch {
    return `${Number(value).toFixed(decimals)} ${currency}`;
  }
}

// Currencies with three decimals: "12.500 KWD" is twelve and a half (backend locale_rules.THREE_DECIMALS)
const THREE_DECIMALS = new Set(['KWD', 'BHD', 'OMR', 'JOD', 'TND', 'LYD']);
const GAPS = /[\s\u00A0\u202F'\u2019]/g;
const DASH_CENTS = /[.,][-\u2013\u2014]+$/;
const PLAIN = /^\d+(?:\.\d+)?$/;

function threeDecimals(written) {
  let s = written.trim().replace(DASH_CENTS, '').replace(GAPS, '');
  const seps = s.replace(/[^.,]/g, '');
  if (new Set(seps).size === 2) {
    const decimal = seps[seps.length - 1];
    s = s.split(decimal === '.' ? ',' : '.').join('').replace(decimal, '.');
  } else if (seps.length > 1) {
    s = s.replace(/[.,]/g, '');
  } else if (seps) {
    const [whole, part] = s.split(/[.,]/);
    if (part.length === 3 && seps === ',' && whole.length <= 3 && /[1-9]/.test(whole)) return null;
    s = `${whole}.${part}`;
  }
  return PLAIN.test(s) ? Number(s) : null;
}

/** The value of an amount as a letter writes it ("1.234,56", "1,234.56", "1 234,56", "1'234.50", "412,-") with the
 *  backend's own rule (dates_service.parse_number), so the app shows the value the backend counts with; null: unreadable. */
export function letterAmountValue(written, code) {
  if (THREE_DECIMALS.has(code)) return threeDecimals(written);
  let s = String(written ?? '').trim().replace(DASH_CENTS, ',00').replace(GAPS, '');
  if (s.includes(',') && s.includes('.')) {
    const decimal = s.lastIndexOf(',') > s.lastIndexOf('.') ? ',' : '.';
    s = s.split(decimal === '.' ? ',' : '.').join('').replace(decimal, '.');
  } else if (s.includes(',') || s.includes('.')) {
    const parts = s.split(s.includes(',') ? ',' : '.');
    // 1.234 / 1,234,567: thousands; 12,5 / 84,90: decimals
    s = parts.length > 2 || (parts[parts.length - 1].length === 3 && !['0', '00'].includes(parts[0])) ? parts.join('') : parts.join('.');
  }
  return PLAIN.test(s) ? Number(s) : null;
}

/**
 * An amount the backend read from a letter ("1,800 CNY" from a Chinese letter, "4.200 TRY" from a Turkish one) in the
 * locale: "1.800 CNY" and "4.200 TRY" in German, "1,800 CNY" and "4,200 TRY" in English (23 Dec: one list mixed both
 * ways). Grouping and decimal sign of the locale, Latin digits in every language (text from a letter, the digit rule
 * above), cents only when the letter writes them, the currency code kept after a no-break space. Text that is not "number CODE", or a number that cannot be read,
 * is shown as written. The sentence the amount stands in is still quoted word for word.
 */
export function formatLetterAmount(text, locale) {
  const raw = String(text ?? '').trim();
  const m = raw.match(/^([0-9][0-9.,\s\u00A0\u202F'\u2019]*?(?:[.,][-\u2013\u2014]+)?)[\s\u00A0\u202F]+([A-Z]{3})$/);
  if (!m) return raw;
  const [, number, code] = m;
  const value = letterAmountValue(number, code);
  if (value == null) return raw;
  const three = THREE_DECIMALS.has(code);
  const digits = !Number.isInteger(value) ? (three ? 3 : 2) : (!three && /[.,]\d{2}$/.test(number) ? 2 : 0);
  try {
    // only the language counts, as on Android and iOS, never the region of the system: German in Switzerland or the USA
    // is still "1.800" (a "1,800" reads as 1.8 in German)
    const lang = new Intl.Locale(locale);
    return `${new Intl.NumberFormat(lang.script ? `${lang.language}-${lang.script}` : lang.language, { numberingSystem: 'latn', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value)}\u00A0${code}`;
  } catch {
    return raw;
  }
}

/** An ISO date (2026-12-15) in the locale; the calendar day does not move with the time zone. */
export function formatDay(iso, locale, options) {
  if (!iso) return '';
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number);
  if (!y || !m || !d) return '';
  return new Date(Date.UTC(y, m - 1, d, 12)).toLocaleDateString(locale, { timeZone: 'UTC', ...options });
}

/** A size the app writes itself, with its unit, in the locale's digits (§54: "358 MB" stayed Latin in the Persian UI):
 *  formatSize(358, 'MB', 'fa') -> "\u06f3\u06f5\u06f8 MB". decimals: at most so many; fixed: always so many ("5.0 MB").
 *  The unit stays as written (MB, GB), as in the translations. */
export function formatSize(value, unit, locale, { decimals = 0, fixed = false } = {}) {
  const n = Number(value);
  if (!Number.isFinite(n)) return `${value ?? ''} ${unit}`.trim();
  let number;
  try {
    number = new Intl.NumberFormat(locale, {
      maximumFractionDigits: decimals,
      minimumFractionDigits: fixed ? decimals : 0,
      useGrouping: 'min2',
    }).format(n);
  } catch {
    number = fixed ? n.toFixed(decimals) : String(Number(n.toFixed(decimals)));
  }
  // Arabic and Persian: number and unit are one left-to-right island (LEFT-TO-RIGHT ISOLATE ... POP DIRECTIONAL
  // ISOLATE), so "8 GB" is not drawn as "GB 8" in a right-to-left sentence (2.8, website review)
  return RTL_SIZE.has(base(locale)) ? `\u2066${number} ${unit}\u2069` : `${number} ${unit}`;
}
const RTL_SIZE = new Set(['ar', 'fa']);

/** A size the engine sends as text ("9.3 GB" in the model list) in the locale: "9,3 GB" in Portuguese or German,
 *  "\u06f9\u066b\u06f3 GB" in Persian. As many decimals as the text has; a text that is not a plain size stays as it is. */
export function sizeLabel(text, locale) {
  const m = String(text ?? '').trim().match(/^(\d+)(?:[.,](\d+))?\s*(B|KB|MB|GB|TB)$/i);
  if (!m) return String(text ?? '');
  const decimals = m[2] ? m[2].length : 0;
  return formatSize(Number(`${m[1]}.${m[2] || 0}`), m[3].toUpperCase(), locale, { decimals, fixed: true });
}

/** Bytes in binary steps (B, KB, MB, GB, TB), one decimal at most: "1.5 MB", "\u06f1\u066b\u06f5 MB" in Persian. */
export function formatBytes(bytes, locale, { fixed = false } = {}) {
  const b = Number(bytes) || 0;
  if (b <= 0) return formatSize(0, 'B', locale);
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.min(units.length - 1, Math.floor(Math.log(b) / Math.log(1024)));
  if (i === 0) return formatSize(b, 'B', locale);
  return formatSize(b / 1024 ** i, units[i], locale, { decimals: i === 1 ? 0 : 1, fixed: fixed && i > 1 });
}

/**
 * The separator of a list the app joins itself ("payment through a link, a threat of arrest"). Arabic and Persian
 * write the Arabic comma (U+060C), Chinese and Japanese the ideographic comma (U+3001), the others ", " (§54: the
 * Arabic scam warning showed Latin commas). Intl.ListFormat is not used: it adds "and" (or "\u0648" without a space in
 * Arabic) and right-to-left marks, while these lists are plain enumerations inside a sentence.
 */
export function listSeparator(locale) {
  const code = base(locale || '');
  if (code === 'ar' || code === 'fa') return '\u060c ';
  if (code === 'zh' || code === 'ja') return '\u3001';
  return ', ';
}

/** joinList(['a', 'b'], 'fa') -> "a\u060c b"; empty parts are left out. */
export function joinList(items, locale) {
  return (items || []).filter((x) => x !== null && x !== undefined && String(x) !== '').join(listSeparator(locale));
}

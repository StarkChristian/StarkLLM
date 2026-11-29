// Pure helpers of the UI languages (no build tool needed, so node can test them): which languages exist, which one
// to use, how a language is written, and which locale formats its dates and numbers.
// Adding a language is adding one file: src/i18n/<code>.json (docs/adding-a-language.md). Names come from the browser
// (Intl.DisplayNames), so the file holds nothing but translations.

export const SOURCE_LANGUAGE = 'en'; // the English text is the key of every translation; also the fallback
const RIGHT_TO_LEFT = new Set(['ar', 'fa', 'he', 'ur', 'ps', 'sd', 'yi']);

const base = (tag) => String(tag || '').toLowerCase().split(/[-_]/)[0];

function displayName(code, inLanguage) {
  try {
    return new Intl.DisplayNames([inLanguage], { type: 'language' }).of(code) || code;
  } catch (_) {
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

/** Sets the language and the direction of the page (<html lang="fa" dir="rtl">); the whole layout follows dir. */
export function applyLanguage(doc, code) {
  if (!doc?.documentElement) return;
  doc.documentElement.lang = code;
  doc.documentElement.dir = directionOf(code);
}

/** [{ code, name (English), nativeName, dir }]: English first, then by English name. */
export function languageList(codes) {
  const all = [...new Set([SOURCE_LANGUAGE, ...codes])].map((code) => ({
    code,
    name: displayName(code, 'en'),
    nativeName: displayName(code, code),
    dir: directionOf(code),
  }));
  return [all[0], ...all.slice(1).sort((a, b) => a.name.localeCompare(b.name, 'en'))];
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
export function localeFor(code, systemLanguages) {
  const same = (systemLanguages || []).find((tag) => base(tag) === code && /[-_]/.test(tag));
  const tag = same ? same.replace('_', '-') : code === SOURCE_LANGUAGE ? 'en-GB' : code;
  return gregorian(tag);
}

// Persian (Solar Hijri) and Saudi Arabic (Islamic) locales have their own calendar by default. Letters, deadlines and
// the dates in answers are Gregorian, so the calendar stays Gregorian; digits, month names and order follow the locale
// (Persian digits and month names for fa).
const OWN_CALENDAR = new Set(['fa', 'ar']);
function gregorian(tag) {
  if (!OWN_CALENDAR.has(base(tag)) || /-u-(.+-)?ca-/.test(tag)) return tag;
  return tag.includes('-u-') ? `${tag}-ca-gregory` : `${tag}-u-ca-gregory`;
}

/**
 * The digit rule (§53): every number the app itself writes (counts, pages, days, years, sizes, speeds, and every
 * number passed to t()) is formatted in the locale, so a Persian UI shows Persian digits everywhere ("\u06F5 \u0631\u0648\u0632 \u062F\u06CC\u06AF\u0631",
 * "\u0635\u0641\u062D\u0647\u0654 \u06F1", "\u06F2\u06F0\u06F2\u06F7") instead of a mix of Persian dates and Latin counts. Arabic keeps what its locale gives (Latin
 * digits for "ar", as the dates since #196). Text taken from a document or typed by someone stays as it is written:
 * file names, IDs, reference numbers, code, and amounts quoted word for word from a letter.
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
  } catch (_) {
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
  } catch (_) {
    return `${Number(value).toFixed(decimals)} ${currency}`;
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
  } catch (_) {
    number = fixed ? n.toFixed(decimals) : String(Number(n.toFixed(decimals)));
  }
  return `${number} ${unit}`;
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

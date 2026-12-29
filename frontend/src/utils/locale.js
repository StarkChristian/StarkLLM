// One locale for every date, time and number in the UI, so they match the UI language instead of mixing with the
// system language (seen on a German Windows: "Montag, 9. November 2026" and "$74.114" in the English UI).
// The locale comes from the UI language and the system's region (i18n/locales.js): English is en-GB unless the system
// says en-US, en-AU, ...; German is de-DE unless the system says de-AT or de-CH.
import { locale } from '../i18n';
import { formatDay, formatMoney, formatCount, formatSize, formatBytes, sizeLabel, joinList, gregorianDay, formatLetterAmount } from '../i18n/locales.js';

export const UI_LOCALE = locale();

// A count, a page or a speed the app shows by itself, in the locale's digits ("\u06F1\u06F6" in Persian; the digit rule in
// i18n/locales.js). Numbers inside t('... {count} ...') are formatted by t() already.
export function count(value) {
  return formatCount(value, UI_LOCALE);
}

// A size with its unit, in the locale's digits: size(358, 'MB'); bytes(1536) -> "1.5 KB" (binary steps)
export function size(value, unit, options) {
  return formatSize(value, unit, UI_LOCALE, options);
}

export function bytes(value, options) {
  return formatBytes(value, UI_LOCALE, options);
}

// A size the engine sends as text ("9.3 GB" in the model list): "9,3 GB" in Portuguese, German, French ...
export function sizeOf(text) {
  return sizeLabel(text, UI_LOCALE);
}

// A list the app joins itself, with the locale's comma ("a\u060C b" in Arabic and Persian, "a\u3001b" in Chinese)
export function list(items) {
  return joinList(items, UI_LOCALE);
}

// A year: never grouped ("2027", "\u06F2\u06F0\u06F2\u06F7")
export function year(value) {
  return formatCount(value, UI_LOCALE, { grouping: false });
}

// A sum in a currency: "$74,291.00" in English, "74.291,00 $" in German
export function money(value, currency = 'USD', decimals = 2) {
  return formatMoney(value, currency, UI_LOCALE, decimals);
}

// An amount the backend read from a letter ("1,800 CNY") in the UI locale: "1.800 CNY" in German (formatLetterAmount)
export function letterAmount(text) {
  return formatLetterAmount(text, UI_LOCALE);
}

// US dollar amounts (market prices)
export function formatUsd(value, decimals = 2) {
  return money(value, 'USD', decimals);
}

// An ISO day from the backend (2026-12-15) in the UI locale (Persian: in the Solar Hijri calendar, "\u06f2\u06f4 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5")
export function day(iso, options) {
  return formatDay(iso, UI_LOCALE, options);
}

// The Gregorian date a letter writes, next to a deadline shown in the UI's own calendar (Persian); '' in a Gregorian UI
export function gregorian(iso, options) {
  return gregorianDay(iso, UI_LOCALE, options);
}

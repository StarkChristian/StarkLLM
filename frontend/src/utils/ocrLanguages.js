// The reading languages of Settings › Reading photos and scans in the UI language (§53: the list was English in every
// UI language). The engine names its Tesseract codes in English; the browser knows every language's name in every
// language (Intl.DisplayNames), so only the code has to be mapped. Pure: node tests it (tests/ocrLanguages.test.mjs).

// Tesseract code -> language tag
export const TESSERACT_LANGUAGES = {
  eng: 'en', deu: 'de', fra: 'fr', spa: 'es', ita: 'it', tur: 'tr', por: 'pt', nld: 'nl', pol: 'pl', rus: 'ru',
  ukr: 'uk', ces: 'cs', slk: 'sk', hun: 'hu', ron: 'ro', bul: 'bg', ell: 'el', swe: 'sv', dan: 'da', nor: 'no',
  fin: 'fi', hrv: 'hr', srp: 'sr', slv: 'sl', cat: 'ca', lit: 'lt', lav: 'lv', est: 'et', sqi: 'sq', ara: 'ar',
  fas: 'fa', heb: 'he', hin: 'hi', ben: 'bn', urd: 'ur', ind: 'id', msa: 'ms', vie: 'vi', tha: 'th', jpn: 'ja',
  kor: 'ko', chi_sim: 'zh-Hans', chi_tra: 'zh-Hant',
};

/** The reading languages with one more; null when there is no room for it (the engine reads up to max at once). */
export function languagesWith(wanted, code, max) {
  const now = wanted || [];
  if (now.includes(code)) return now;
  return now.length < (max || 4) ? [...now, code] : null;
}

/** Why a click on this page did not work, as a word the page has a text for: 'admin' (another account than the
 * administrator), 'offline', 'no_ocr', 'not_installed', 'download', 'unreachable' (no answer at all) or 'other'. */
export function ocrFailure(status, detail, install) {
  if (!status) return 'unreachable';
  if (status === 403) return 'admin';
  if (status === 409 && install) return /^fully offline/i.test(String(detail || '')) ? 'offline' : 'no_ocr';
  if (status === 409) return 'not_installed';
  if (status === 502 && install) return 'download';
  return 'other';
}

/** What the engine says about a failure, for a download without its own sentence around it. */
export function ocrFailureDetail(detail) {
  if (Array.isArray(detail)) return detail.map((d) => d?.msg).filter(Boolean).join(' '); // a refused request body
  if (typeof detail !== 'string') return '';
  const m = detail.match(/could not be downloaded \((.*)\)\. Check/s);
  return (m ? m[1] : detail).trim();
}

/** The name of a Tesseract language in the UI locale: ocrLanguageName('nld', 'fa') is "\u0647\u0644\u0646\u062F\u06CC"; else the engine's name. */
export function ocrLanguageName(code, locale, fallback = code) {
  const tag = TESSERACT_LANGUAGES[code];
  if (!tag) return fallback;
  try {
    const name = new Intl.DisplayNames([locale], { type: 'language' }).of(tag);
    return name && name !== tag ? name : fallback;
  } catch (_) {
    return fallback;
  }
}

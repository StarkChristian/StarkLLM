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

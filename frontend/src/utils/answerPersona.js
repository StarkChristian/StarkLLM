// Settings > Answers > About you and how to answer: the answer language, "call me" and the two free texts
// (engine: backend/app/services/answer_persona.py). Pure functions; the texts come in as t, so tests need no build.

export const TEXT_LIMIT = 1500;     // each free text; the engine refuses more
export const CALL_ME_LIMIT = 60;
// the ten languages of the app, by number of speakers (as the other language pickers)
export const ANSWER_LANGUAGES = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'pt', 'ru', 'id', 'de', 'ja', 'tr', 'fa', 'it'];

/** The name of a language in the language of the app ("fa" in German: "Persisch"). */
export function languageNameIn(code, uiLanguage) {
  try {
    const name = new Intl.DisplayNames([uiLanguage || 'en'], { type: 'language' }).of(code);
    if (name && name !== code) return name;
  } catch { /* unknown code */ }
  return String(code || '').toUpperCase();
}

/** What the row on the Answers page says: "Answers in Persian · calls you Hossein Agha", "Filled in" or "Empty". */
export function personaSummary(me, t, uiLanguage) {
  if (!me) return '';
  const parts = [];
  if (ANSWER_LANGUAGES.includes(me.answer_language)) parts.push(t('Answers in {language}', { language: languageNameIn(me.answer_language, uiLanguage) }));
  if (me.call_me) parts.push(t('Calls you {name}', { name: me.call_me }));
  if (parts.length) return parts.join(' · ');
  return me.profile_context || me.custom_instructions ? t('Filled in') : t('Empty');
}

/** "120 of 1500 characters" under a text box (t writes the numbers in the digits of the language). */
export function counterText(text, max, t) {
  return t('{count} of {max} characters', { count: String(text || '').length, max });
}

// ---- the card under the answer: "Keep this for all chats?"

/** The question of the card for one offer of the engine ({ kind, value }). */
export function offerText(offer, t, uiLanguage) {
  if (offer.kind === 'answer_language') return t('Always answer you in {language}?', { language: languageNameIn(offer.value, uiLanguage) });
  return t('Always call you “{name}”?', { name: offer.value });
}

/** What "Yes" saves: only this one value (the engine keeps the others). */
export function offerBody(offer) {
  return offer.kind === 'answer_language' ? { answer_language: offer.value } : { call_me: offer.value };
}

// a card the user answered does not come back for the same message (in this window)
const ANSWERED = 'starkllm_rule_offers_answered';
export function offerAnswered(message, store) {
  try { return JSON.parse(store.getItem(ANSWERED) || '[]').includes(String(message || '').trim()); } catch { return false; }
}
export function rememberOfferAnswered(message, store) {
  try {
    const list = JSON.parse(store.getItem(ANSWERED) || '[]').filter((m) => m !== String(message || '').trim());
    store.setItem(ANSWERED, JSON.stringify([...list, String(message || '').trim()].slice(-20)));
  } catch { /* storage full or off: the card may come back */ }
}

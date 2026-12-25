// My words (engine: services/glossary.py): the user's own translations of words. Pure helpers for the page in
// Settings and for the card under an answer; the texts come through t, so a test can check them without a build.

export const GLOSSARY_FORMAT = 'starkllm-glossary';
export const GLOSSARY_MAX_CHARS = 80;

/** The pairs of a file the user loads: an exported file ({ pairs: [...] }) or a plain list. null: nothing usable. */
export function pairsFromFile(text) {
  let data;
  try { data = JSON.parse(String(text || '')); } catch { return null; }
  const list = Array.isArray(data) ? data : (data && Array.isArray(data.pairs) ? data.pairs : null);
  if (!list) return null;
  const pairs = list
    .filter((p) => p && typeof p.source === 'string' && typeof p.target === 'string')
    .map((p) => ({ source: p.source, target: p.target }));
  return pairs.length ? pairs : null;
}

/** The pairs whose word or translation contains the search text, in any case. */
export function filterPairs(pairs, query) {
  const q = String(query || '').trim().toLocaleLowerCase();
  if (!q) return pairs;
  return pairs.filter((p) => `${p.source}\n${p.target}`.toLocaleLowerCase().includes(q));
}

/** Why the engine did not save a pair ({ detail: { code } }), in plain words. */
export function rejectionText(code, t) {
  switch (code) {
    case 'empty': return t('Please fill in the word and your translation.');
    case 'too_long': return t('Too long: at most {max} characters.', { max: GLOSSARY_MAX_CHARS });
    case 'same': return t('The word and your translation are the same.');
    case 'addresses_ai': return t('This text speaks to an AI, so it is not saved.');
    case 'full': return t('Your list is full. Please delete some words first.');
    default: return t('This could not be saved. Please try again.');
  }
}

/** The question of the card for one pair the engine found in the message ({ source, target, known }). */
export function offerQuestion(offer, t) {
  const asked = t('Always translate “{source}” as “{target}”?', { source: offer.source, target: offer.target });
  return offer.known ? `${asked} ${t('Until now: “{known}”.', { known: offer.known })}` : asked;
}

/** "Loaded: 3 new, 1 changed, 0 skipped." */
export function importText(counts, t) {
  return t('Loaded: {added} new, {updated} changed, {skipped} skipped.', {
    added: counts.added || 0, updated: counts.updated || 0, skipped: counts.skipped || 0,
  });
}

// a card the user answered does not come back for the same message (in this window)
const ANSWERED = 'starkllm_glossary_offers_answered';
export function glossaryOfferAnswered(message, store) {
  try { return JSON.parse(store.getItem(ANSWERED) || '[]').includes(String(message || '').trim()); } catch { return false; }
}
export function rememberGlossaryOffer(message, store) {
  try {
    const list = JSON.parse(store.getItem(ANSWERED) || '[]').filter((m) => m !== String(message || '').trim());
    store.setItem(ANSWERED, JSON.stringify([...list, String(message || '').trim()].slice(-20)));
  } catch { /* storage full or off: the card may come back */ }
}

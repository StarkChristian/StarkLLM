// What to bring to an appointment (engine: services/what_to_bring.py). The engine gives what the letter itself asks
// for, word for word, and ids of general hints; here are the texts of the hints and the ticks the user set, which stay
// in this window's storage (per letter, nothing is sent).

/** The text of a general hint ("id", "letter"); null for an id this version does not know. */
export function generalHint(id, t) {
  if (id === 'id') return t('An ID card or passport');
  if (id === 'letter') return t('This letter');
  return null;
}

/** The rows of the checklist: [{ key, text, fromLetter, item }], the letter's first, then the general hints. */
export function bringRows(bring, t) {
  if (!bring) return [];
  const letter = (bring.from_letter || []).map((item, i) => ({ key: `l${i}:${item.text}`, text: item.text, fromLetter: true, item }));
  const general = (bring.general || []).map((id) => ({ key: `g:${id}`, text: generalHint(id, t), fromLetter: false }))
    .filter((row) => row.text);
  return [...letter, ...general];
}

const PREFIX = 'starkllm_bring_';
export function loadTicks(letterKey, store) {
  try { return new Set(JSON.parse(store.getItem(PREFIX + letterKey) || '[]')); } catch { return new Set(); }
}
export function saveTicks(letterKey, ticks, store) {
  try { store.setItem(PREFIX + letterKey, JSON.stringify([...ticks])); } catch { /* storage full or off: the ticks last until the page closes */ }
}

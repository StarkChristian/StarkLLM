// Which model suits the user's language (the engine's grades: good, usable, poor, unknown; core/model_languages.json).
// Pure parts, node tests them (tests/modelLanguage.test.mjs). Only "poor" hides or warns; "unknown" never does.

/** The list of the Model Hub in two parts: what is offered, and what is poor in the user's language (shown on request).
 *  An installed model, the recommended one, search models and models without a grade are always offered. */
export function splitByLanguage(models) {
  const hidden = (m) => m.language_grade === 'poor' && !m.is_installed && !m.recommended;
  return { offered: models.filter((m) => !hidden(m)), poor: models.filter(hidden) };
}

/** The language of the chat: of the newest answer (the engine names it), else the language of the app. */
export function chatLanguage(messages, appLanguage) {
  for (let i = (messages || []).length - 1; i >= 0; i--) {
    if (messages[i]?.answerLanguage) return messages[i].answerLanguage;
  }
  return appLanguage;
}

const KEY = 'starkllm_language_hints';

function shown(storage) {
  try {
    const list = JSON.parse(storage.getItem(KEY));
    return Array.isArray(list) ? list : [];
  } catch (_) {
    return [];
  }
}

/** true the first time a model and a language are asked about, never again: the hint is shown once. */
export function firstHint(storage, model, language) {
  const entry = `${language}|${model}`;
  const list = shown(storage);
  if (list.includes(entry)) return false;
  try { storage.setItem(KEY, JSON.stringify([...list, entry].slice(-100))); } catch (_) { /* private mode */ }
  return true;
}

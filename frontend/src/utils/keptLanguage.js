// The interface language the user chose is kept twice: by the page (local storage, i18n/index.js) and by the engine
// (backend/app/core/ui_language.py). The storage of the page belongs to one address; when the address of the app
// changes (another port) it is empty and the page would show the language of the system. Then the engine's copy is put
// back. The page's own choice always wins: the engine only learns it.

export const LANGUAGE_KEY = 'starkllm_language'; // the key of i18n/index.js
const URL = '/api/v1/system/ui-language';

/** What to do: { restore: code } (the page lost the choice), { keep: code } (the engine does not have it yet), or null. */
export function languageStep(pageSaved, engineSaved, codes) {
  const page = codes.includes(pageSaved) ? pageSaved : null;
  const engine = codes.includes(engineSaved) ? engineSaved : null;
  if (page) return page === engine ? null : { keep: page };
  return engine ? { restore: engine } : null;
}

/**
 * Once after sign-in. Returns 'restored' (and reloads when the page shows another language), 'kept' or null.
 * Nothing here may stop the page: every failure means "leave it as it is".
 */
export async function syncKeptLanguage(token, { codes, current, storage = globalThis.localStorage, fetch = globalThis.fetch, reload = () => globalThis.location.reload() }) {
  if (!token) return null;
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
  try {
    const res = await fetch(URL, { headers });
    if (!res.ok) return null;
    const step = languageStep(storage.getItem(LANGUAGE_KEY), (await res.json())?.language, codes);
    if (step?.restore) {
      storage.setItem(LANGUAGE_KEY, step.restore);
      if (step.restore !== current) reload();
      return 'restored';
    }
    if (step?.keep) {
      await fetch(URL, { method: 'PUT', headers, body: JSON.stringify({ language: step.keep }) });
      return 'kept';
    }
  } catch { /* no engine, private mode: the page keeps the language it has */ }
  return null;
}

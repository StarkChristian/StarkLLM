// The engine reads photos of letters in the language of the app too, until the user chooses the reading languages
// (Settings, "Reading photos and scans"; backend ocr_languages.follow_app). It cannot know that language by itself: it
// is told once, and again when the language changes. Accounts other than the administrator's get a 403, which is kept
// like any answer: the reading languages belong to the whole installation.
const KEY = 'starkllm_reading_told';

export async function tellReadingLanguage(token, language, { storage = globalThis.localStorage, ask = globalThis.fetch } = {}) {
  if (!token || !language) return false;
  try {
    if (storage.getItem(KEY) === language) return false;
    const res = await ask('/api/v1/ocr/app-language', {
      method: 'PUT',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ language }),
    });
    if (!res.ok && res.status !== 403) return false; // an older engine, or a fault: again at the next start
    storage.setItem(KEY, language);
    return res.ok;
  } catch (_) {
    return false; // no engine or no storage: again at the next start
  }
}

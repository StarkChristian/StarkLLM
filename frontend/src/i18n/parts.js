// Texts of one feature: src/i18n/parts/<feature>/<code>.json, next to the shared files src/i18n/<code>.json. A new
// feature puts its texts there instead of at the end of the shared files, so two pull requests that add texts for
// different features do not touch the same lines (docs/adding-a-language.md). The English text is the key, as in the
// shared files; scripts/check-locale-keys.py checks that every part has every language and no key twice.

const PART = /\/parts\/([\w-]+)\/([\w-]+)\.json$/;

/**
 * The dictionaries with the texts of every part added: { de: {...}, fa: {...} }. base: { code: texts }; parts: the
 * the part files as import.meta.glob gives them: { './parts/<feature>/<code>.json': texts }.
 * A part's language that has no shared file is left out, so a part alone does not add a language.
 */
export function withParts(base, parts) {
  const out = {};
  for (const [code, texts] of Object.entries(base)) out[code] = { ...texts };
  for (const path of Object.keys(parts).sort()) {
    const code = path.match(PART)?.[2];
    if (code && out[code]) Object.assign(out[code], parts[path]);
  }
  return out;
}

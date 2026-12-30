// Reads a folder of translations as the app sees it: <folder>/<code>.json plus the feature parts
// <folder>/parts/<feature>/<code>.json (src/i18n/parts.js). Used by check-i18n.mjs, for the web UI (src/i18n) and the
// desktop app (desktop/locales), so a text kept in a part counts as translated.
import fs from 'node:fs';
import path from 'node:path';
import { withParts } from '../src/i18n/parts.js';

const LANGUAGE_FILE = /^[a-z]{2,3}(-[A-Za-z]+)?\.json$/;
const readJson = (file) => JSON.parse(fs.readFileSync(file, 'utf8'));

/** [[code, texts]] for each language file of the folder (not en.json), sorted by code, with its parts added. */
export function readDictionaries(folder) {
  if (!fs.existsSync(folder)) return [];
  const base = {};
  for (const f of fs.readdirSync(folder).filter((n) => LANGUAGE_FILE.test(n) && n !== 'en.json').sort()) {
    base[f.replace('.json', '')] = readJson(path.join(folder, f));
  }
  const parts = {};
  const partsDir = path.join(folder, 'parts');
  if (fs.existsSync(partsDir)) {
    for (const feature of fs.readdirSync(partsDir, { withFileTypes: true }).filter((e) => e.isDirectory())) {
      for (const f of fs.readdirSync(path.join(partsDir, feature.name)).filter((n) => LANGUAGE_FILE.test(n))) {
        parts[`./parts/${feature.name}/${f}`] = readJson(path.join(partsDir, feature.name, f));
      }
    }
  }
  return Object.entries(withParts(base, parts));
}

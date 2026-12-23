// Checks every UI translation (src/i18n/<code>.json, German today): every text passed to t() in a translated file has
// a translation, the file has no entries that are not used any more, and placeholders match. A new language is checked
// as soon as its file exists. Run with: npm run i18n:check
// A file counts as translated once it imports t from the i18n module.
// Also (§53, scripts/i18n-gaps.mjs): English written into a component without t(), a key of the network layers without
// a name on the privacy page, and a connection of the catalog without a text in one of the UI languages.
// Also: an English sentence the engine raises without a code (UserError), and a code the page has no sentence for.
// Also (scripts/i18n-address.mjs): a text of the web or desktop app that addresses the user in another form than the rest.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { hardCodedEnglish, featureKeys, unnamedFeatures, unlocalizedCatalog, plainEngineErrors, engineErrorCodes, knownEngineCodes } from './i18n-gaps.mjs';
import { wrongAddress } from './i18n-address.mjs';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const dictionaries = fs.readdirSync(path.join(SRC, 'i18n')).filter((f) => /^[a-z]{2,3}(-[A-Za-z]+)?\.json$/.test(f) && f !== 'en.json')
  .map((f) => [f.replace('.json', ''), JSON.parse(fs.readFileSync(path.join(SRC, 'i18n', f), 'utf8'))]);

const files = [];
const walk = (d) => {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const full = path.join(d, e.name);
    if (e.isDirectory()) walk(full);
    else if (/\.(jsx?|mjs)$/.test(e.name)) files.push(full);
  }
};
walk(SRC);

// t('...'), and t() in the language of an answer: tIn(lang, '...') and tr('...') (i18n/index.js; ChatArea.jsx,
// DocumentWarnings.jsx)
const pattern = /\b(?:t\(|tr\(|tIn\(\s*[\w.]+\s*,)\s*(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")/g;
const used = new Map();
for (const f of files) {
  const src = fs.readFileSync(f, 'utf8');
  // a helper without the import gets the translator handed over: export function shownChatTitle(title, t)
  if (!/import \{[^}]*\b(?:t|tIn)\b[^}]*\} from '[./]+i18n'/.test(src) && !/^export (?:async )?function \w+\([^)]*\bt\b[,)]/m.test(src)) continue;
  for (const m of src.matchAll(pattern)) {
    const key = (m[1] ?? m[2]).replace(/\\'/g, "'").replace(/\\"/g, '"');
    if (!used.has(key)) used.set(key, path.relative(SRC, f));
  }
}

// A callback parameter named t hides the translator: t('...') inside it calls the loop item and crashes the page
// ("t is not a function"; found in the toasts, the template list and the theme list).
const shadowed = [];
for (const f of files) {
  const src = fs.readFileSync(f, 'utf8');
  if (!/import \{[^}]*\bt\b[^}]*\} from '[./]+i18n'/.test(src)) continue;
  src.split('\n').forEach((line, i) => {
    if (/(^|[(,]\s*)t\s*=>|\(\s*t\s*(,|\)\s*=>)|\bfunction\s*\(\s*t\b/.test(line)) shadowed.push(`${path.relative(SRC, f)}:${i + 1}`);
  });
}
for (const s of shadowed) console.log(`the name t is the translator, rename this parameter: ${s}`);

// English without t() in a translated component
const hardCoded = [];
for (const f of files) {
  if (!f.endsWith('.jsx')) continue;
  const src = fs.readFileSync(f, 'utf8');
  if (!/import \{[^}]*\bt\b[^}]*\} from '[./]+i18n'/.test(src)) continue;
  for (const h of hardCodedEnglish(src)) hardCoded.push(`${path.relative(SRC, f)}:${h.line}: ${h.text}`);
}
for (const h of hardCoded) console.log(`English without t(): ${h}`);

// the other parts of the app the UI shows texts of (skipped where only the frontend is checked out, e.g. Docker)
const ROOT = path.join(SRC, '..', '..');
const read = (rel) => { try { return fs.readFileSync(path.join(ROOT, rel), 'utf8'); } catch (_) { return null; } };
const panel = fs.readFileSync(path.join(SRC, 'components', 'PrivacyPanel.jsx'), 'utf8');
const keys = ['desktop/netguard.js', 'backend/app/core/netguard.py'].flatMap((rel) => { const s = read(rel); return s ? featureKeys(s) : []; });
const unnamed = unnamedFeatures(panel, keys);
for (const k of unnamed) console.log(`network feature without a name on the privacy page (shown as the raw key): ${k}`);
const catalogText = read('desktop/connections/catalog.json');
const catalogGaps = catalogText ? unlocalizedCatalog(JSON.parse(catalogText), ['en', ...dictionaries.map(([code]) => code)]) : [];
for (const g of catalogGaps) console.log(`connections catalog without this language: ${g}`);
console.log(`${hardCoded.length} English texts without t(), ${keys.length ? unnamed.length : 'not checked:'} unnamed network features, ${catalogText ? catalogGaps.length : 'not checked:'} catalog texts without a language`);

// errors of the engine: a sentence the user can see has a code, and every code has its sentence on the page
const engineDir = path.join(ROOT, 'backend', 'app');
const engineProblems = [];
if (fs.existsSync(engineDir)) {
  const allowed = new Set(JSON.parse(fs.readFileSync(path.join(SRC, '..', 'scripts', 'engine-errors-without-code.json'), 'utf8')).sentences);
  const known = new Set(knownEngineCodes(fs.readFileSync(path.join(SRC, 'utils', 'engineTexts.js'), 'utf8')));
  const walkPy = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const full = path.join(d, e.name);
      if (e.isDirectory()) walkPy(full);
      else if (e.name.endsWith('.py')) {
        const py = fs.readFileSync(full, 'utf8'), rel = path.relative(ROOT, full);
        for (const e2 of plainEngineErrors(py)) if (!allowed.has(e2.text)) engineProblems.push(`error of the engine without a code (raise UserError("code", ...) and add the code to src/utils/engineTexts.js; only when the user cannot see it: scripts/engine-errors-without-code.json): ${rel}:${e2.line}: ${e2.text}`);
        for (const c of engineErrorCodes(py)) if (!known.has(c)) engineProblems.push(`code of the engine without a sentence in src/utils/engineTexts.js: ${rel}: ${c}`);
      }
    }
  };
  walkPy(engineDir);
}
for (const e of engineProblems) console.log(e);
console.log(`${fs.existsSync(engineDir) ? engineProblems.length : 'not checked:'} errors of the engine without a code or a sentence`);

const placeholders = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
let failed = shadowed.length > 0 || hardCoded.length > 0 || unnamed.length > 0 || catalogGaps.length > 0 || engineProblems.length > 0;
for (const [code, dict] of dictionaries) {
  const missing = [...used].filter(([k]) => !(k in dict));
  const unused = Object.keys(dict).filter((k) => !used.has(k));
  const badPlaceholders = [...used.keys()].filter((k) => k in dict && placeholders(k) !== placeholders(dict[k]));
  for (const [k, f] of missing) console.log(`[${code}] missing translation (${f}): ${k}`);
  for (const k of unused) console.log(`[${code}] not used any more: ${k}`);
  for (const k of badPlaceholders) console.log(`[${code}] placeholders differ: ${k}`);
  console.log(`[${code}] ${used.size} texts, ${missing.length} without translation, ${unused.length} unused, ${badPlaceholders.length} with other placeholders`);
  if (missing.length || badPlaceholders.length) failed = true;
}
for (const [code, dict] of dictionaries) {
  const desktop = JSON.parse(read(`desktop/locales/${code}.json`) || '{}');
  // the help articles, line by line
  const help = path.join(SRC, '..', 'help', code);
  const lines = !fs.existsSync(help) ? [] : fs.readdirSync(help).flatMap((f) => fs.readFileSync(path.join(help, f), 'utf8').split(/\r?\n/));
  const wrong = [dict, desktop, Object.fromEntries(lines.map((l) => [l, l]))].flatMap((texts) => wrongAddress(code, texts));
  for (const w of wrong) console.log(`[${code}] another form of address (${w.word}): ${w.key}`);
  if (wrong.length) failed = true;
}
if (!dictionaries.length) console.log('no translation files found');
process.exit(failed ? 1 : 0);

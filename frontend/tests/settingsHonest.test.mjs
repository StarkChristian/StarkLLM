// Settings: no switch without an effect, no hint to a page that does not exist, and "Clear" really clears.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { SETTINGS_PAGES } from '../src/utils/settingsPages.js';

const SRC = new URL('../src/', import.meta.url);
const files = readdirSync(SRC, { recursive: true }).map((f) => String(f).replaceAll('\\', '/')).filter((f) => /\.jsx?$/.test(f));
const code = Object.fromEntries(files.map((f) => [f, readFileSync(new URL(f, SRC), 'utf8')]));
// Settings and its pages
const OWN = files.filter((f) => /^components\/Settings\w*\.jsx$/.test(f) || f === 'hooks/useGeneration.js');
const settings = OWN.map((f) => code[f]).join('\n');

test('every choice Settings keeps in the window is read somewhere else', () => {
  const kept = new Set([...settings.matchAll(/localStorage\.setItem\('([\w-]+)'/g)].map((m) => m[1]));
  for (const key of kept) {
    const readers = files.filter((f) => !OWN.includes(f) && code[f].includes(key));
    assert.ok(readers.length > 0, `${key} is saved in Settings and read by no other part of the app`);
  }
  // the documents are always read when they are added, and always split by meaning: no switch says otherwise
  for (const gone of ['rag_semantic_chunking', 'kb_auto_index']) assert.equal(settings.includes(gone), false, gone);
});

test('"Clear" of the workspace instructions saves the empty text, not the one before', () => {
  assert.match(settings, /const saveWsSystemPrompt = \(text\) => put\(/);
  assert.match(settings, /\{ system_prompt: text \}/);
  assert.match(settings, /setWsSystemPrompt\(''\); saveWsSystemPrompt\(''\);/);
});

test('a text that names a settings page names one that exists', () => {
  // the pages, and the panels one step below them; a page with one panel has only the name of the page
  const label = Object.fromEntries([...(settings + code['components/SettingsNav.jsx']).matchAll(/id: '([\w-]+)', label: t\('([^']+)'\)/g)].map((m) => [m[1], m[2]]));
  const pageName = Object.fromEntries([...code['components/Settings.jsx'].slice(0, code['components/Settings.jsx'].indexOf('const SECTIONS')).matchAll(/id: '([\w-]+)', label: t\('([^']+)'\)/g)].map((m) => [m[1], m[2]]));
  const names = [...Object.values(pageName), ...SETTINGS_PAGES.filter((p) => p.here || p.panels.length > 1).flatMap((p) => p.panels.map((id) => label[id]))];
  assert.ok(names.every(Boolean), String(names));
  const real = (rest) => names.some((n) => rest.toLowerCase().startsWith(n.toLowerCase()));
  // the texts shown ('...', "..." or `...`) of the app, its desktop part and its engine, not the comments
  const ROOT = new URL('../../', import.meta.url);
  const sources = { ...code };
  for (const f of readdirSync(new URL('desktop/', ROOT)).filter((x) => x.endsWith('.js'))) sources[`desktop/${f}`] = readFileSync(new URL(`desktop/${f}`, ROOT), 'utf8');
  for (const f of readdirSync(new URL('backend/app/', ROOT), { recursive: true }).map((x) => String(x).replaceAll('\\', '/')).filter((x) => x.endsWith('.py'))) sources[`backend/${f}`] = readFileSync(new URL(`backend/app/${f}`, ROOT), 'utf8').replace(/"""[\s\S]*?"""/g, '');
  const wrong = [];
  for (const [f, source] of Object.entries(sources)) {
    for (const line of source.split(/\r?\n/)) {
      if (/^\s*(\/\/|#|\*|\{?\/\*)/.test(line)) continue;
      const text = line.replace(/\s(\/\/|#)\s.*$/, '');
      for (const m of text.matchAll(/Settings [\u203a>] ([^"'`]+)/g)) {
        // n8n, Windows and macOS have settings of their own; {page} and {section} are names of pages
        if (/^(AI [\u203a>] (Instance level )?MCP|MCP access|Privacy & security|Accessibility|Time & language|\{page\})/.test(m[1]) || real(m[1])) continue;
        wrong.push(`${f}: Settings > ${m[1].slice(0, 80)}`);
      }
    }
  }
  assert.deepEqual(wrong, []);
});

test('the help leads to pages of Settings that exist, in every language', () => {
  const page = code['components/Settings.jsx'];
  const read = (part) => Object.fromEntries([...part.matchAll(/id: '([\w-]+)', label: t\('([^']+)'\)/g)].map((m) => [m[1], m[2]]));
  const at = page.indexOf('const SECTIONS');
  const pageNames = read(page.slice(0, at));
  const panelNames = read(page.slice(at));
  const HELP = new URL('../help/', import.meta.url);
  const wrong = [];
  for (const lang of readdirSync(HELP).filter((x) => /^[a-z]{2}$/.test(x))) {
    const texts = lang === 'en' ? {} : JSON.parse(readFileSync(new URL(`i18n/${lang}.json`, SRC), 'utf8'));
    const tr = (x) => texts[x] || x;
    for (const f of readdirSync(new URL(`${lang}/`, HELP))) {
      const article = readFileSync(new URL(`${lang}/${f}`, HELP), 'utf8');
      for (const [path] of article.matchAll(/\*\*[^*\n]+\*\*(?: ?[>\u203a] ?\*\*[^*\n]+\*\*)+|\*\*[^*\n]+ \u203a [^*\n]+\*\*/g)) {
        const [first, name, panel] = path.replaceAll('**', '').split(/ ?[>\u203a] ?/);
        if (first !== tr('Settings') || name === 'AI') continue;   // "Settings > AI" is a page of n8n
        const p = SETTINGS_PAGES.find((x) => tr(pageNames[x.id]) === name);
        const direct = p && !p.here && p.panels.length < 2;
        if (!p || (panel && (direct || !p.panels.some((id) => tr(panelNames[id]) === panel)))) wrong.push(`${lang}/${f}: ${path}`);
      }
    }
  }
  assert.deepEqual(wrong, []);
});

// Settings: no switch without an effect, no hint to a page that does not exist, and "Clear" really clears.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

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
  const names = new Set([...(settings + code['components/SettingsNav.jsx']).matchAll(/label: t\('([^']+)'\)/g)].map((m) => m[1]));
  const wrong = [];
  for (const f of files) {
    // the texts shown ('...' or "..."), not the comments; "In n8n, open Settings" is about n8n's own settings
    for (const [, text] of code[f].matchAll(/\b(?:t|tr)\((?:'|")((?:[^'"\\]|\\.)*Settings \u203a (?:[^'"\\]|\\.)*)/g)) {
      if (text.includes('In n8n, open Settings') || text.includes('Settings \u203a {page}')) continue;
      const rest = text.split('Settings \u203a ')[1].toLowerCase();
      if (![...names].some((n) => rest.startsWith(n.toLowerCase()))) wrong.push(`${f}: ${text}`);
    }
  }
  assert.deepEqual(wrong, []);
});

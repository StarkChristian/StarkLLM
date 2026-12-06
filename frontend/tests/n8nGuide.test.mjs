// Settings > n8n guide (components/N8nGuide.jsx): a help page only, in every UI language, with links to n8n's own docs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const page = readFileSync(new URL('../src/components/N8nGuide.jsx', import.meta.url), 'utf8');
const keys = [...page.matchAll(/\bt\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1].replace(/\\'/g, "'"));
const LANGS = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];

test('every text of the guide is translated into every language, with the same placeholders', () => {
  assert.ok(keys.length > 40);
  for (const lang of LANGS) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const key of keys) {
      assert.ok(dict[key], `${lang}: ${key}`);
      assert.deepEqual(dict[key].match(/\{\w+\}/g) || [], key.match(/\{\w+\}/g) || [], `${lang}: ${key}`);
    }
  }
});

test('Persian says «\u0631\u0627\u06cc\u0627\u0646\u0647» for PC, never with a joining mark', () => {
  const fa = JSON.parse(readFileSync(new URL('../src/i18n/fa.json', import.meta.url), 'utf8'));
  const texts = keys.map((k) => fa[k]);
  assert.ok(texts.some((x) => x.includes('\u0631\u0627\u06cc\u0627\u0646\u0647')));
  for (const x of texts) assert.ok(!x.includes('\u0631\u0627\u06cc\u0627\u0646\u0647\u0654') && !x.includes('\u0631\u0627\u06cc\u0627\u0646\u0647\u200c\u06cc'), x);
});

test('the guide links only to the official n8n documentation and the address of n8n on this PC', () => {
  const urls = [...page.matchAll(/'(https?:\/\/[^']+)'/g)].map((m) => m[1]);
  assert.ok(urls.length >= 8);
  for (const u of urls) assert.ok(u.startsWith('https://docs.n8n.io/') || u === 'http://localhost:5678', u);
  // the Docker command keeps n8n on this PC
  assert.match(page, /-p 127\.0\.0\.1:5678:5678/);
});

test('the guide shows steps and builds nothing: no workflow is created or sent from this page', () => {
  assert.doesNotMatch(page, /fetch\(|paste_workflow|ipcRenderer|starkllmDesktop/);
});

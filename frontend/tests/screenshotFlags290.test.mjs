import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// Flags from the 11-language screenshots of 2.9.0: the name of the Model Hub translated, placeholders that fit their
// field, the address and model names left to right in Persian and Arabic, the speed chip in a font with Arabic letters.
const src = new URL('../src/', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, src), 'utf8');
const locale = (c) => JSON.parse(read(`i18n/${c}.json`));
const CODES = ['zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it', 'pt'];

test('no translation leaves "Model Hub" in English', () => {
  for (const c of CODES) {
    const english = Object.entries(locale(c)).filter(([key, value]) => key.includes('Model Hub') && value.includes('Model Hub'));
    assert.deepEqual(english.map(([key]) => key), [], c);
  }
});

test('the Italian nav button and the Embedding chip are translated', () => {
  assert.notEqual(locale('it').Dashboard, 'Dashboard');
  // "Embedding" is the model kind, not "indexing in progress"
  for (const c of CODES) assert.notEqual(locale(c).Embedding, locale(c).Indexing, c);
});

test('the side search fields have short placeholders and end in an ellipsis', () => {
  for (const c of ['es', 'fr', 'pt', 'de', 'tr', 'it']) {  // the languages flagged; other scripts are narrower
    for (const key of ['Search settings', 'Search chats & messages…', 'Search documents by name...']) {
      assert.ok([...locale(c)[key]].length <= Math.max(22, [...key].length), `${c}: ${locale(c)[key]}`);
    }
  }
  assert.match(read('components/SettingsNav.module.css'), /\.searchInput \{ text-overflow: ellipsis; \}/);
  assert.match(read('components/Sidebar.module.css'), /\.searchInput \{[^}]*text-overflow: ellipsis;/);
  assert.match(read('components/ModelHubModal.module.css'), /\.customInput \{[^}]*text-overflow: ellipsis;/);
});

test('left to right where it must be: the address, model names, the speed chip', () => {
  assert.match(read('components/Settings.jsx'), /className=\{styles\.aboutValue\} dir="ltr">\{t\('Maxstr\. 14'\)\}/);
  assert.match(read('components/ModelLanguageHint.jsx'), /<bdi key=\{i\} className=\{styles\.name\}>/);
  assert.match(read('components/WebTaskBanner.module.css'), /\.name \{ white-space: nowrap; \}/);
  assert.match(read('components/ChatArea.module.css'), /:global\(\[dir="rtl"\]\) \.speedBadge \{ font-family: inherit; \}/);
});

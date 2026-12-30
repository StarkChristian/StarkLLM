// The texts of a feature part (src/i18n/parts/<feature>/<code>.json) reach the app and check-i18n like the shared files.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { withParts } from '../src/i18n/parts.js';
import { readDictionaries } from '../scripts/i18n-files.mjs';

test('a part adds its texts to the language of its file name, and only to a language with a shared file', () => {
  const base = { de: { Save: 'Speichern' }, ru: { Save: 'Сохранить' } };
  const parts = {
    './parts/translate/de.json': { Translate: 'Übersetzen' },
    './parts/translate/ru.json': { Translate: 'Перевести' },
    './parts/translate/xx.json': { Translate: '?' },
  };
  const out = withParts(base, parts);
  assert.deepEqual(out, { de: { Save: 'Speichern', Translate: 'Übersetzen' }, ru: { Save: 'Сохранить', Translate: 'Перевести' } });
  assert.deepEqual(base.de, { Save: 'Speichern' }, 'the shared dictionary is not changed');
});

test('readDictionaries reads the shared files and every part, as the app does', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'i18n-parts-'));
  try {
    const write = (rel, data) => {
      fs.mkdirSync(path.dirname(path.join(dir, rel)), { recursive: true });
      fs.writeFileSync(path.join(dir, rel), JSON.stringify(data));
    };
    write('de.json', { Save: 'Speichern' });
    write('id.json', { Save: 'Simpan' });
    write('parts/voice/de.json', { Talk: 'Sprechen' });
    write('parts/voice/id.json', { Talk: 'Bicara' });
    write('mac/texts.json', { Tray: { en: 'Menu bar' } });
    assert.deepEqual(readDictionaries(dir), [
      ['de', { Save: 'Speichern', Talk: 'Sprechen' }],
      ['id', { Save: 'Simpan', Talk: 'Bicara' }],
    ]);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('the app loads the parts folder next to the shared files', () => {
  const src = fs.readFileSync(new URL('../src/i18n/index.js', import.meta.url), 'utf8');
  assert.match(src, /import\.meta\.glob\('\.\/parts\/\*\/\*\.json'/);
  assert.match(src, /withParts\(/);
});

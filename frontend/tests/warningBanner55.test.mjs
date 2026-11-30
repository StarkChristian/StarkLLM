// Release test \u00a755, second round (2.7.0 rc8, Arabic and Persian UI): the red warning box showed the file name
// "07-\u2026.pdf" as "\u2026.pdf-07". The names in the boxes of DocumentWarnings.jsx (file, sender, IBAN, the files of an
// account) were not isolated, so their neutral ends joined the right-to-left sentence around them.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { isolate, FSI, PDI } from '../src/utils/bidi.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (p) => fs.readFileSync(path.join(SRC, p), 'utf8');

test('every name in the warning boxes is isolated', () => {
  const src = read('components/DocumentWarnings.jsx');
  assert.match(src, /import \{ isolate \} from '\.\.\/utils\/bidi'/);
  // no file or sender goes into a sentence as it is
  assert.doesNotMatch(src, /file: w\.file\b/);
  assert.doesNotMatch(src, /sender: w\.sender\b/);
  const files = src.match(/file: isolate\(w\.file\)/g) || [];
  assert.ok(files.length >= 5, `isolated file names: ${files.length}`);
  assert.equal((src.match(/sender: isolate\(w\.sender\)/g) || []).length, 2);
  assert.match(src, /isolate\(a\.iban\)/);
  assert.match(src, /\(a\.files \|\| \[\]\)\.map\(isolate\)/);
});

test('the upload error toasts isolate the file name', () => {
  for (const file of ['App.jsx', 'components/InputBar.jsx']) {
    const src = read(file);
    assert.match(src, /Failed to upload \{file\}: \{error\}', \{ file: isolate\(/, file);
  }
});

test('an isolated file name keeps its digits in front in the Arabic warning', () => {
  const name = '07-al-hayaa-al-wataniya-tahsil-indhar.pdf';
  const box = '{file} \u064a\u062d\u062a\u0648\u064a \u0639\u0644\u0649 \u0639\u0644\u0627\u0645\u0627\u062a \u0627\u062d\u062a\u064a\u0627\u0644.'.replace('{file}', isolate(name));
  assert.equal(box[0], FSI);
  assert.equal(box.slice(1, 1 + name.length), name);
  assert.equal(box[1 + name.length], PDI);
});

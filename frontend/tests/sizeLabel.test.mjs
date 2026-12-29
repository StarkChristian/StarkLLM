// Sizes the engine sends as text ("9.3 GB" in the model list) are shown with the decimal comma of the UI language
// (Portuguese UI smoke test, 21 Dec 2026: "9.3 GB" in the Portuguese Model Hub), in every language, not only pt.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { sizeLabel } from '../src/i18n/locales.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');

test('a size text in the locale of the UI', () => {
  assert.equal(sizeLabel('9.3 GB', 'pt-BR'), '9,3 GB');
  assert.equal(sizeLabel('9.3 GB', 'de-DE'), '9,3 GB');
  assert.equal(sizeLabel('9.3 GB', 'ru'), '9,3 GB');
  assert.equal(sizeLabel('9.3 GB', 'en-GB'), '9.3 GB');
  assert.equal(sizeLabel('2.0 GB', 'fr'), '2,0 GB');
  assert.equal(sizeLabel('600 MB', 'pt-BR'), '600 MB');
  assert.equal(sizeLabel('12000 MB', 'de-DE'), '12.000 MB');
  assert.equal(sizeLabel('9.3 GB', 'fa'), '\u2066\u06f9\u066b\u06f3 GB\u2069');
});

test('a text that is not a plain size stays as it is', () => {
  assert.equal(sizeLabel('about 9 GB', 'pt-BR'), 'about 9 GB');
  assert.equal(sizeLabel('', 'pt-BR'), '');
  assert.equal(sizeLabel(undefined, 'pt-BR'), '');
});

test('the Model Hub and the uncensored page show model sizes through sizeOf', () => {
  for (const file of ['components/ModelHubModal.jsx', 'components/UncensoredPage.jsx']) {
    const src = fs.readFileSync(path.join(SRC, file), 'utf8');
    assert.doesNotMatch(src, /(?<!sizeOf\()\bmodel\.size\b(?!_)/, file);
    assert.match(src, /sizeOf\(model\.size\)/, file);
  }
});

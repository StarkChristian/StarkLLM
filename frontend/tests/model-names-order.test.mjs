// The sentences about models in the Persian and Arabic interface: two Latin names with only a sign between them run as one
// left-to-right piece, and a reader gets them in the wrong order. Every name is isolated, and words stand between.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const texts = ['modelLanguageText.js', 'modelFitText.js'].map((f) => read(`../src/utils/${f}`)).join('\n');
const KEYS = [...texts.matchAll(/t\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1].replace(/\\'/g, "'")).filter((k) => /\{(model|other|suggestion)\}/.test(k));
const NAME = String.raw`(?:\{(?:model|other|suggestion)\}|(?<![\w{])[A-Za-z][\w.+:-]*)`;
const NEIGHBOURS = new RegExp(String.raw`${NAME}[\s\p{P}]*\s[\s\p{P}]*${NAME}`, 'u');

for (const lang of ['fa', 'ar']) {
  test(`${lang}: no two names next to each other in a sentence about a model`, () => {
    const words = JSON.parse(read(`../src/i18n/${lang}.json`));
    assert.ok(KEYS.length > 8);
    for (const key of KEYS) {
      assert.ok(words[key], key);
      assert.doesNotMatch(words[key], NEIGHBOURS, key);
    }
  });

  test(`${lang}: nor in the window of the first start`, () => {
    const words = JSON.parse(read(`../../desktop/locales/${lang}.json`));
    const chosen = Object.entries(words).filter(([key]) => /^StarkLLM chose \{model\}/.test(key));
    assert.ok(chosen.length >= 4);
    for (const [key, text] of chosen) assert.doesNotMatch(text, NEIGHBOURS, key);
  });

  test(`${lang}: the page of the models has its own name in every sentence`, () => {
    const words = JSON.parse(read(`../src/i18n/${lang}.json`));
    assert.deepEqual(Object.values(words).filter((text) => /Model Hub/.test(text)), []);
  });
}

test('every model name in these sentences is isolated', () => {
  const language = read('../src/utils/modelLanguageText.js') + read('../src/components/ModelLanguageHint.jsx');
  for (const [, value] of language.matchAll(/\b(?:model|other): ([^,}]+)/g)) {
    if (/^(text|better|hint|chooseModel)?$/.test(value.trim())) continue;
    assert.match(value, /^isolate\(/, value);
  }
});

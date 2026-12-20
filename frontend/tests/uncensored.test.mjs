// Uncensored models in the Model Hub: kept out of the normal list, shown in a section of their own with the one for this
// PC first, never "recommended"; the section, the question before installing, the mark and the texts exist in all ten languages.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isUncensoredName, uncensoredList, withoutUncensored, neededOllama } from '../src/utils/uncensored.js';

const LIST = JSON.parse(fs.readFileSync(new URL('../../backend/app/core/model_list.json', import.meta.url), 'utf8')).models;
const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const LANGS = ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa'];

test('every uncensored name of the engine\u2019s list is caught by the pattern, a normal one is not', () => {
  for (const m of LIST) assert.equal(isUncensoredName(m.name), m.uncensored, m.name);
  assert.equal(isUncensoredName('dolphin3:8b'), false);
  assert.equal(isUncensoredName('someone/qwen3-abliterated:8b'), true);
});

test('the normal list has none of them, the section has all of them, the one for this PC first', () => {
  assert.equal(withoutUncensored(LIST).some((m) => m.uncensored), false);
  const shown = uncensoredList(LIST, '12');
  assert.equal(shown.length, 4);
  assert.equal(shown[0].gpu_class, '12');
  assert.equal(shown[0].fits_this_pc, true);
  assert.deepEqual(shown.slice(1).map((m) => m.gpu_class), ['none', '8', '24']);
  assert.equal(shown.slice(1).some((m) => m.fits_this_pc), false);
  assert.equal(shown.some((m) => m.recommended), false);
});

test('an Ollama that is too old: the model says which one it needs', () => {
  assert.equal(neededOllama({ needs_ollama: '0.32.12' }), '0.32.12');
  assert.equal(neededOllama({ needs_ollama: null }), '');
});

test('the texts of the section, of the question and of the mark exist in all languages', () => {
  const src = ['UncensoredSection.jsx', 'UncensoredMark.jsx', 'ModelHubModal.jsx'].map((f) => read(`../src/components/${f}`)).join('\n');
  const keys = [...src.matchAll(/\bt\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1].replace(/\\u2019/g, '\u2019'));
  const wanted = keys.filter((k) => /ncensored|refusals|private persons|responsibility|children|switched on|health, medicine|Fits this PC|Needs Ollama|Licence:|Made by|I have read|newer Ollama|Install \{model\}|answers almost everything/.test(k));
  assert.ok(wanted.length >= 14, `found ${wanted.length}`);
  for (const code of LANGS) {
    const dict = JSON.parse(read(`../src/i18n/${code}.json`));
    for (const k of wanted) assert.ok(dict[k] && dict[k] !== k, `${code}: ${k.slice(0, 50)}`);
    // placeholders are kept
    for (const k of wanted) assert.deepEqual((dict[k].match(/\{\w+\}/g) || []).sort(), (k.match(/\{\w+\}/g) || []).sort(), `${code}: ${k.slice(0, 40)}`);
  }
});

test('the health warning is a line of its own in the section and in the question', () => {
  const section = read('../src/components/UncensoredSection.jsx');
  const hub = read('../src/components/ModelHubModal.jsx');
  assert.match(section, /Not for questions about health, medicine or driving/);
  assert.match(section, /<HealthLine \/>/);
  assert.match(hub, /<HealthLine onLight \/>/);
  // the question needs the check box before it installs, and the section is closed by default
  assert.match(hub, /confirmDisabled=\{!readIt\}/);
  assert.match(section, /defaultOpen = false/);
});

test('a model that was just installed is not selected by itself when it is an uncensored one', () => {
  assert.match(read('../src/components/ModelHubModal.jsx'), /!isUncensoredName\(target\) && \(openRef\.current \|\| !currentModel\)/);
});

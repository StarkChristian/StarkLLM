// The models of the first start and the user's language: the same cases as the engine (backend/tests/test_model_languages.py).
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { grade, tools, best, loadLanguages, languagesFile } = require('../model-languages');
const { loadTiers, tiersFile, forLanguage } = require('../model-tiers');
const { chooseModels } = require('../models');

const repo = path.join(__dirname, '..', '..');
const cases = require('../../backend/tests/model_language_cases.json');
const GB = 1024 ** 3;

for (const [name, language, expected] of cases.grades) {
  test(`grade of "${name}" in "${language}"`, () => assert.equal(grade(name, language, cases.table), expected));
}
for (const [name, language, expected] of cases.pictures) {
  test(`pictures: grade of "${name}" in "${language}"`, () => assert.equal(grade(name, language, cases.table, 'pictures'), expected));
}
test('the image model is chosen by its grade for pictures', () => {
  const tier = { id: 'x', kind: 'gpu', text: 'alpha:14b', vision: 'beta:4b', vision_also: ['alpha:8b'] };
  assert.equal(forLanguage(tier, 'fa', cases.table).vision, 'alpha:8b');
  assert.equal(forLanguage(tier, 'ar', cases.table).vision, 'beta:4b');
});
for (const c of cases.best) {
  test(`which model, as in the engine: ${c.case}`, () => assert.equal(best(c.names, c.language, cases.table), c.best));
}

test('the table of the engine is found and read; a missing one judges nothing', () => {
  assert.ok(loadLanguages(languagesFile(repo)).models.length);
  assert.equal(loadLanguages(path.join(repo, 'missing.json')), null);
  assert.equal(grade('alpha:8b', 'fa', null), 'unknown');
});

test('the tier takes another model only where its own is poor, and says which one it replaces', () => {
  const tier = { id: 'x', kind: 'gpu', text: 'alpha:8b', text_also: ['beta:4b'], vision: 'beta:4b' };
  assert.deepEqual(forLanguage(tier, 'de', cases.table), tier);
  assert.deepEqual(forLanguage(tier, 'fa', cases.table), { ...tier, text: 'beta:4b', instead_of: 'alpha:8b' });
  assert.equal(forLanguage(null, 'fa', cases.table), null);
});

const installed = [
  { name: 'alpha:8b', size: 5 * GB, parameterSize: '8B', capabilities: ['completion'] },
  { name: 'beta:4b', size: 3 * GB, parameterSize: '4B', capabilities: ['completion'] },
];
const pc = { ramBytes: 32 * GB, vramBytes: 0 };

test('among installed models the poor one comes last; a saved choice is never taken away', () => {
  const choose = (more) => chooseModels({ installed, hw: pc, languages: cases.table, ...more }).text;
  assert.equal(choose({ language: 'de' }), 'alpha:8b');
  assert.equal(choose({ language: 'fa' }), 'beta:4b');
  assert.equal(choose({ language: 'fa', saved: { text: 'alpha:8b' } }), 'alpha:8b');
});

test('when only a poor model is installed it is used, and nothing is downloaded instead', () => {
  const c = chooseModels({ installed: [installed[0]], hw: pc, language: 'fa', languages: cases.table, recommended: { text: 'beta:4b', vision: 'beta:4b' }, existingIndex: true });
  assert.equal(c.text, 'alpha:8b');
  assert.ok(!c.pull.includes('beta:4b'));
});

test('every other model of a tier is named in the table', () => {
  const data = loadLanguages(languagesFile(repo));
  for (const tier of loadTiers(tiersFile(repo))) {
    for (const name of [tier.text, tier.vision, ...(tier.text_also || []), ...(tier.vision_also || [])]) {
      assert.notEqual(tools(name, data), undefined, `${tier.id}: ${name}`);
    }
  }
});

test('a small PC downloads the model with tools, and where that one is poor the usable one without tools', () => {
  const data = loadLanguages(languagesFile(repo));
  const cpu = loadTiers(tiersFile(repo)).find((x) => x.id === 'cpu');
  assert.ok(cpu.text_also.includes('gemma3:4b'));
  for (const code of ['en', 'de', 'es', 'fr', 'it', 'zh', 'ja', '']) assert.equal(forLanguage(cpu, code, data).text, cpu.text);
  for (const code of ['tr', 'ar']) assert.equal(forLanguage(cpu, code, data).text, 'gemma3:4b');
  const fa = forLanguage(cpu, 'fa', data);
  assert.deepEqual([fa.text, fa.instead_of], ['gemma3:4b', cpu.text]);
  const first = chooseModels({ installed: [], hw: pc, language: 'fa', languages: data, recommended: fa });
  assert.ok(first.pull.includes('gemma3:4b') && !first.pull.includes(cpu.text));
  // an update: whoever has a model keeps it, and no other one is downloaded
  const mine = { name: cpu.text, size: 2.5e9, parameterSize: '4.0B' };
  const saved = { text: cpu.text, embedding: 'nomic-embed-text', vision: 'gemma3:4b' };
  for (const s of [saved, null]) {
    const c = chooseModels({ installed: [mine, { name: 'nomic-embed-text', size: 3e8 }], hw: pc, language: 'fa', languages: data, recommended: fa, saved: s });
    assert.deepEqual([c.text, c.pull], [cpu.text, []]);
  }
});

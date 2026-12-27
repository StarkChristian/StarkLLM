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
  for (const code of ['en', 'de', 'es', 'fr', 'it', 'zh', '']) assert.equal(forLanguage(cpu, code, data).text, cpu.text);
  for (const code of ['tr', 'ru', 'hi', 'hi-IN', 'id', 'id-ID']) assert.equal(forLanguage(cpu, code, data).text, 'gemma3:4b');
  for (const code of ['ar', 'ja']) assert.equal(forLanguage(cpu, code, data).text, cpu.text, code);   // owner, 25 Dec 2026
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

test('a small PC gets the model measured as the better writer of the language of the app; larger PCs are as before', () => {
  const data = loadLanguages(languagesFile(repo));
  const all = loadTiers(tiersFile(repo));
  const small = all.filter((x) => ['cpu', 'gpu_8', 'unified'].includes(x.id));
  assert.equal(small.length, 3);
  for (const tier of small) {
    assert.deepEqual(tier.text_by_language, small[0].text_by_language, tier.id);
    for (const code of ['pt', 'pt_BR', 'hi', 'hi-IN', 'id', 'fa', 'tr', 'ru', 'ru-RU']) {
      const got = forLanguage(tier, code, data);
      assert.deepEqual([got.text, got.instead_of, got.vision], ['gemma3:4b', tier.text, tier.vision], `${tier.id} ${code}`);
    }
    for (const code of ['en', 'de', 'de-AT', 'es', 'fr', 'zh', 'ar', 'ja', 'ja-JP', '', 'constructor']) assert.deepEqual(forLanguage(tier, code, data), tier, `${tier.id} ${code}`);
  }
  for (const tier of all.filter((x) => !small.includes(x))) {
    assert.equal(tier.text_by_language, undefined, tier.id);
    for (const code of ['de', 'fa', 'pt', 'en']) assert.equal(forLanguage(tier, code, data).text, tier.text, `${tier.id} ${code}`);
  }
  // the first start in Portuguese downloads it; whoever has a model keeps it, and nothing else is downloaded
  const pt = forLanguage(small[0], 'pt', data);
  const first = chooseModels({ installed: [], hw: pc, language: 'pt', languages: data, recommended: pt });
  assert.ok(first.recommendedText && first.text === 'gemma3:4b' && first.pull.includes('gemma3:4b') && !first.pull.includes(small[0].text));
  const mine = { name: small[0].text, size: 2.5e9, parameterSize: '4.0B' };
  const kept = chooseModels({ installed: [mine, { name: 'nomic-embed-text', size: 3e8 }], hw: pc, language: 'pt', languages: data, recommended: pt });
  assert.deepEqual([kept.text, kept.pull], [small[0].text, []]);
  // the first start in Hindi downloads it too, and the sentence that explains the choice is Hindi and names the language
  const hi = forLanguage(small[0], 'hi', data);
  const firstHi = chooseModels({ installed: [], hw: pc, language: 'hi', languages: data, recommended: hi });
  assert.ok(firstHi.text === 'gemma3:4b' && firstHi.pull.includes('gemma3:4b') && !firstHi.pull.includes(small[0].text));
  const i18n = require('../i18n');
  try {
    assert.equal(i18n.setLanguage('hi'), 'hi');
    const why = require('../model-why').whyThisModel(hi, 'gemma3:4b', pc);
    assert.ok(why.includes('gemma3:4b') && why.includes(small[0].text) && why.includes(new Intl.DisplayNames(['hi'], { type: 'language' }).of('hi')), why);
    assert.match(why, /[\u0900-\u097f]/);
  } finally {
    i18n.setLanguage('en');
  }
  // and in Indonesian (owner, 22 Dec 2026: a small PC in Indonesian gets gemma3:4b preselected, as tr/fa/ar/hi)
  const id = forLanguage(small[0], 'id', data);
  const firstId = chooseModels({ installed: [], hw: pc, language: 'id', languages: data, recommended: id });
  assert.ok(firstId.text === 'gemma3:4b' && firstId.pull.includes('gemma3:4b') && !firstId.pull.includes(small[0].text));
  try {
    assert.equal(i18n.setLanguage('id'), 'id');
    const why = require('../model-why').whyThisModel(id, 'gemma3:4b', pc);
    assert.ok(why.includes('gemma3:4b') && why.includes(small[0].text) && why.includes(new Intl.DisplayNames(['id'], { type: 'language' }).of('id')), why);
    assert.match(why, /StarkLLM memilih/);
  } finally {
    i18n.setLanguage('en');
  }
});

test('a measured model that is poor in the language, or the tier\'s own one, changes nothing', () => {
  const tier = { id: 'x', kind: 'cpu', text: 'alpha:8b', vision: 'alpha:8b', text_by_language: { tr: 'beta:4b', ar: 'beta:4b', de: 'alpha:8b', ja: '' } };
  assert.deepEqual(forLanguage(tier, 'ar', cases.table), { ...tier, text: 'beta:4b', instead_of: 'alpha:8b' });
  for (const code of ['tr', 'de', 'ja', 'en']) assert.deepEqual(forLanguage(tier, code, cases.table), tier, code);
});

test('Arabic and Japanese: a new small PC gets the model with tools; whoever has gemma3:4b keeps it (owner, 25 Dec 2026)', () => {
  const data = loadLanguages(languagesFile(repo));
  const cpu = loadTiers(tiersFile(repo)).find((x) => x.id === 'cpu');
  for (const code of ['ar', 'ja']) {
    const rec = forLanguage(cpu, code, data);
    const first = chooseModels({ installed: [], hw: pc, language: code, languages: data, recommended: rec });
    assert.ok(first.text === cpu.text && first.pull.includes(cpu.text), code);
    const mine = { name: 'gemma3:4b', size: 3.3e9, parameterSize: '4.3B' };
    const saved = { text: 'gemma3:4b', embedding: 'nomic-embed-text', vision: 'gemma3:4b' };
    for (const s of [saved, null]) {
      const kept = chooseModels({ installed: [mine, { name: 'nomic-embed-text', size: 3e8 }], hw: pc, language: code, languages: data, recommended: rec, saved: s });
      assert.deepEqual([kept.text, kept.pull], ['gemma3:4b', []], code);
    }
  }
});

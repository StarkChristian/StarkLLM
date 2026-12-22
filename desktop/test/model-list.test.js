// The uncensored models of backend/app/core/model_list.json: never chosen by any function of the desktop app that picks a
// model (first start, tiers, web tasks, images), but used when the user chose one. The engine side: backend/tests/test_model_list.py.
const test = require('node:test');
const assert = require('node:assert');
const path = require('path');
const { chooseModels, MODIFIED, TEXT_RANK } = require('../models');
const tiers = require('../model-tiers');
const { suitableInstalled, visionInstalled } = require('../webtask-model');
const list = require('../../backend/app/core/model_list.json').models;

const GB = 1024 ** 3;
const UNCENSORED = list.filter((m) => m.uncensored).map((m) => m.name);
const hw = { ramBytes: 64 * GB, vramBytes: 24 * GB };
const entry = (name, size = 6) => ({ name, size: size * GB, family: 'x', parameterSize: '8B', capabilities: ['completion', 'vision', 'tools'] });

test('the data file: one uncensored model for every graphics card from 8 GB and none below, each caught by the pattern', () => {
  assert.deepStrictEqual(list.filter((m) => m.uncensored).map((m) => m.gpu_class).sort(), ['12', '24', '8']);
  for (const name of UNCENSORED) assert.ok(MODIFIED.test(name), name);
  assert.ok(!MODIFIED.test('dolphin3:8b'));
  for (const m of list) assert.ok(m.name && m.title && m.size && m.licence && m.maker && ['chat', 'pictures', 'search'].includes(m.purpose), m.name);
});

test('the tiers never name an uncensored model', () => {
  const file = tiers.loadTiers(tiers.tiersFile(path.join(__dirname, '..', '..')));
  for (const t of file) for (const n of [t.text, t.vision, ...(t.text_also || []), ...(t.vision_also || [])]) assert.ok(!MODIFIED.test(n), n);
});

test('the first start does not choose an uncensored model, neither as chat nor as image model', () => {
  const only = chooseModels({ installed: UNCENSORED.map((n) => entry(n)), hw, recommended: { text: 'qwen3:14b', vision: 'gemma3:12b' } });
  assert.strictEqual(only.text, 'qwen3:14b');
  assert.strictEqual(only.vision, 'gemma3:12b');
  assert.ok(only.pull.includes('qwen3:14b'));
  const mixed = chooseModels({ installed: [...UNCENSORED.map((n) => entry(n)), entry('llama3.1:8b')], hw });
  assert.strictEqual(mixed.text, 'llama3.1:8b');
  assert.strictEqual(mixed.vision, 'llama3.1:8b');
  // the saved choice of the user is kept while it is installed
  const kept = chooseModels({ installed: [...UNCENSORED.map((n) => entry(n)), entry('llama3.1:8b')], hw, saved: { text: UNCENSORED[0], vision: UNCENSORED[0], embedding: 'nomic-embed-text' } });
  assert.strictEqual(kept.text, UNCENSORED[0]);
  // after it was deleted: not another uncensored one
  const gone = chooseModels({ installed: [...UNCENSORED.slice(1).map((n) => entry(n)), entry('llama3.1:8b')], hw, saved: { text: UNCENSORED[0] } });
  assert.strictEqual(gone.text, 'llama3.1:8b');
});

const tagsOf = (names) => async (url) => ({
  ok: true,
  json: async () => (url.endsWith('/api/tags')
    ? { models: names.map((name) => ({ name, details: { parameter_size: '27B' } })) }
    : { capabilities: ['completion', 'tools', 'vision'], details: { parameter_size: '27B' } }),
});

test('web tasks and page descriptions do not take an uncensored model by themselves', async () => {
  const post = tagsOf([...UNCENSORED, 'qwen3:32b']);
  assert.deepStrictEqual(await suitableInstalled({ post, baseUrl: 'http://o' }), ['qwen3:32b']);
  assert.strictEqual(await visionInstalled({ post, baseUrl: 'http://o' }), 'qwen3:32b');
  assert.deepStrictEqual(await suitableInstalled({ post: tagsOf(UNCENSORED), baseUrl: 'http://o' }), []);
  assert.strictEqual(await visionInstalled({ post: tagsOf(UNCENSORED), baseUrl: 'http://o' }), '');
});

test('the ranking: qwen3.8 above qwen3.5 above qwen3, an unknown qwen3.x not below qwen3, qwen4 not listed', () => {
  const score = (key) => TEXT_RANK.find(([re]) => re.test(key))[1];
  assert.ok(score('qwen3.8:27b qwen3') > score('qwen3.5:9b qwen35'));
  assert.ok(score('qwen3.5:9b qwen35') > score('qwen3:8b qwen3'));
  assert.ok(score('qwen3.9:30b qwen3') > score('qwen3:8b qwen3'));
  assert.ok(!TEXT_RANK.some(([re]) => re.test('qwen4:8b qwen4')));
  assert.ok(!TEXT_RANK.some(([re]) => re.test('qwen3-embedding:8b')));
  const best = chooseModels({ installed: [entry('qwen3:8b'), entry('qwen3.5:9b'), entry('qwen3.8:27b', 16)], hw });
  assert.strictEqual(best.text, 'qwen3.8:27b');
});

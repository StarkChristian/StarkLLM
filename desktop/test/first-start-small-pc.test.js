// The first start on a small PC, from the recommendation to a model that answers at once, with the state of Ollama's
// library as scripts/check-model-names.py recorded it (scripts/model-names.json). Until 2.8.3 such a PC got "qwen3:4b",
// which thinks for minutes before every answer. The request to that model and its answer: backend/tests/test_always_thinks.py.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const hardware = require('../hardware');
const tiers = require('../model-tiers');
const { chooseModels } = require('../models');

const GIB = 1024 ** 3;
const LIBRARY = require('../../scripts/model-names.json');
const TIERS = tiers.loadTiers(tiers.tiersFile(path.join(__dirname, '..', '..')));
const card = { name: 'NVIDIA card', vendor: 'NVIDIA', kind: 'discrete', vram_total: 8 * GIB, vram_free: null };
const pc = (ram, gpus = []) => ({ ram_total: ram * GIB, ram_free: ram * GIB / 2, cpu: { name: 'cpu', cores: 8 }, gpus, disk_free: 500e9 });
const mac8 = () => hardware.detectHardware({
  run: async () => { throw new Error('no program is run on a Mac'); }, platform: 'darwin', arch: 'arm64',
  osmod: { totalmem: () => 8 * GIB, freemem: () => 4 * GIB, cpus: () => Array(8).fill({ model: 'Apple M2' }), homedir: () => '/Users/x' },
  statfs: () => ({ bavail: 100, bsize: 1e9 }), env: {}, exists: () => false, now: () => new Date('2026-12-20T10:00:00Z'),
});
const start = (hw, more = {}) => chooseModels({ installed: [], hw: hardware.forModelChoice(hw), recommended: tiers.chooseTier(hw, TIERS), ...more });
const onDisk = (name) => ({ name, size: LIBRARY[name]?.size || 2497280480, family: 'qwen3', parameterSize: '4.0B', capabilities: ['completion', 'tools'] });

test('a small PC or Mac downloads a model the library has, with tools, that answers at once, and uses it from then on', async () => {
  for (const [what, hw] of [['8 GB', pc(8)], ['16 GB', pc(16)], ['8 GB card', pc(16, [card])], ['Mac with 8 GB', await mac8()]]) {
    const first = start(hw);
    assert.equal(first.text, 'qwen3:4b-instruct', what);
    assert.ok(first.pull.includes(first.text), what);
    const record = LIBRARY[first.text];
    assert.deepEqual([record.tools, record.thinks], [true, 'no'], what);
    // the next start, with the download in place
    const next = start(hw, { installed: [onDisk(first.text)], saved: { text: first.text } });
    assert.equal(next.text, first.text, what);
    assert.ok(!next.pull.includes(first.text), what);
  }
});

test('every model a first start can download is in the library and does not always think', () => {
  for (const tier of TIERS) {
    for (const name of [tier.text, tier.vision]) {
      assert.ok(LIBRARY[name]?.model, name);
      assert.notEqual(LIBRARY[name].thinks, 'always', name);
    }
  }
});

test('who has qwen3:4b keeps it, chosen or not, and nothing is downloaded in its place', () => {
  // also with the new name chosen and its download never finished
  for (const saved of [null, { text: 'qwen3:4b' }, { text: 'qwen3:4b-instruct' }]) {
    const c = start(pc(16), { installed: [onDisk('qwen3:4b')], saved });
    assert.equal(c.text, 'qwen3:4b');
    assert.ok(!c.pull.some((name) => name.startsWith('qwen3')), String(c.pull));
  }
});

test('without Ollama and without an earlier choice the model of this PC is named, not the fixed default qwen2.5:7b', async () => {
  const { modelsWithoutOllama } = require('../models');
  for (const [what, hw] of [['8 GB', pc(8)], ['16 GB', pc(16)], ['Mac with 8 GB', await mac8()]]) {
    const mine = modelsWithoutOllama({ hw: hardware.forModelChoice(hw), recommended: tiers.chooseTier(hw, TIERS) });
    assert.equal(mine.text, start(hw).text, what);              // the one a start with Ollama downloads
    assert.equal(mine.text, 'qwen3:4b-instruct', what);
    assert.ok(mine.embedding && mine.vision, what);
  }
  assert.equal(modelsWithoutOllama({}).text, 'qwen2.5:7b');     // no table found: the fixed default, as before
  const src = require('fs').readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  assert.match(src, /chooseWithoutOllama\(/);
});

test('the download size of the chosen model is in the start text, in every language, from the table that matches the model hub', () => {
  const fs = require('fs');
  const i18n = require('../i18n');
  const file = tiers.tiersFile(path.join(__dirname, '..', '..'));
  for (const tier of TIERS) for (const name of [tier.text, ...(tier.text_also || []), tier.vision]) assert.ok(tiers.sizeOf(file, name), `no size for ${name}`);
  assert.equal(tiers.sizeOf(file, 'qwen3:4b-instruct'), '2.5 GB');
  assert.equal(tiers.sizeOf(file, 'nomic-embed-text:latest'), '274 MB');
  assert.equal(tiers.sizeOf(file, 'unknown:1b'), null);
  assert.equal(tiers.sizeOf(file, '_about'), null);
  const src = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  assert.match(src, /sizeOf\(modelTiers\.tiersFile\(engineDir\(\)\), name\)/);
  for (const code of i18n.LANGUAGES.filter((c) => c !== 'en')) {
    for (const key of ['Downloading AI model {model} (about {size})...', 'The download is about {size}.']) {
      const text = i18n.tIn(code, key, { model: 'm', size: '2.5 GB' });
      assert.notEqual(text, i18n.format(key, { model: 'm', size: '2.5 GB' }), `${code}: ${key}`);
      assert.match(text, /2\.5 GB/, code);
    }
  }
});

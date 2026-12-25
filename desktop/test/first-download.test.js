// Before Ollama is downloaded on a new PC, the start page names once how much the first start downloads in all:
// Ollama and the AI models chosen for this PC (first-download.js, diagnostics.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { firstDownloadTotal, firstDownloadHere, inGb } = require('../first-download');
const { buildErrorPage } = require('../diagnostics');
const modelTiers = require('../model-tiers');

const KEY = 'With the AI models for this computer, the first start downloads about {size} in all.';
const TIERS = path.join(__dirname, '..', '..', 'backend', 'app', 'core', 'model_tiers.json');
const sizes = { 'qwen3:8b': '5.2 GB', 'qwen2.5vl:7b': '6.0 GB', 'nomic-embed-text': '274 MB', 'gemma3:4b': '3.3 GB' };
const sizeOf = (name) => sizes[name] || null;

test('sizes of the model table are read in GB', () => {
  assert.equal(inGb('5.2 GB'), 5.2);
  assert.equal(inGb('512 MB'), 0.5);
  assert.equal(inGb('big'), null);
  assert.equal(inGb(null), null);
});

test('the total is Ollama and every chosen model, in whole GB, rounded up', () => {
  // 2 + 5.2 + 0.27 + 6.0 = 13.47
  assert.equal(firstDownloadTotal({ models: ['qwen3:8b', 'nomic-embed-text', 'qwen2.5vl:7b'], sizeOf }), '14 GB');
  // a model that reads images too is chat and image model: it is downloaded once (2 + 3.3 + 0.27)
  assert.equal(firstDownloadTotal({ models: ['gemma3:4b', 'nomic-embed-text', 'gemma3:4b:latest'], sizeOf }), '6 GB');
  assert.equal(firstDownloadTotal({ models: ['nomic-embed-text:latest'], sizeOf, ollamaGb: 0 }), '1 GB');
  assert.equal(firstDownloadTotal({ models: ['qwen3:8b'], sizeOf: () => '3.0 GB', ollamaGb: 2 }), '5 GB');
});

test('no total when a size is not known: a wrong figure is worse than none', () => {
  assert.equal(firstDownloadTotal({ models: ['qwen3:8b', 'llava'], sizeOf }), null);
  assert.equal(firstDownloadTotal({ models: [], sizeOf }), null);
  assert.equal(firstDownloadTotal({ models: ['qwen3:8b'] }), null);
  assert.equal(firstDownloadTotal(), null);
});

test('every model of every hardware tier has a size, so a new PC always gets its total', () => {
  const tiers = modelTiers.loadTiers(TIERS);
  assert.ok(tiers && tiers.length);
  for (const tier of tiers) {
    const total = firstDownloadTotal({ models: [tier.text, 'nomic-embed-text', tier.vision], sizeOf: (n) => modelTiers.sizeOf(TIERS, n) });
    assert.match(String(total), /^\d+ GB$/, `tier ${tier.id}`);
    assert.ok(parseInt(total, 10) >= 5 && parseInt(total, 10) <= 40, `tier ${tier.id}: ${total}`);
  }
});

test('on this PC: from the models the engine start chose; not after an earlier first start, not with a model missing', () => {
  const engineDir = path.join(__dirname, '..', '..');
  assert.equal(modelTiers.tiersFile(engineDir), TIERS);
  const env = { DEFAULT_TEXT_MODEL: 'qwen3:8b', DEFAULT_EMBEDDING_MODEL: 'nomic-embed-text', DEFAULT_VISION_MODEL: 'qwen2.5vl:7b' };
  assert.equal(firstDownloadHere({ saved: null, engineDir, env }), '14 GB');
  assert.equal(firstDownloadHere({ saved: { text: 'qwen3:8b' }, engineDir, env }), null);
  assert.equal(firstDownloadHere({ saved: null, engineDir, env: { ...env, DEFAULT_VISION_MODEL: '' } }), null);
  assert.equal(firstDownloadHere({ saved: null, engineDir, env: { ...env, DEFAULT_TEXT_MODEL: 'qwen2.5:7b' } }), null);
  assert.equal(firstDownloadHere({ saved: null, engineDir: path.join(__dirname, 'nowhere'), env }), null);
});

test('the start page names the total once, beside "Install Ollama for me", and only when it is known', () => {
  const base = { docker: 'not-needed', ollama: false, ollamaInstalled: false, ollamaInstaller: true, missingModels: [], backend: false };
  const withTotal = buildErrorPage({ ...base, engine: { ok: true, native: true, firstDownload: '14 GB' } });
  assert.equal(withTotal.split('the first start downloads about 14 GB in all.').length - 1, 1);
  assert.ok(withTotal.indexOf('about 14 GB in all') < withTotal.indexOf('Install Ollama for me'));
  for (const engine of [{ ok: true, native: true }, { ok: true, native: true, firstDownload: null }]) {
    assert.doesNotMatch(buildErrorPage({ ...base, engine }), /in all\./);
  }
  // Ollama is installed (only not running), or the page cannot install it: no download of Ollama is offered, no total
  assert.doesNotMatch(buildErrorPage({ ...base, ollamaInstalled: true, engine: { ok: true, firstDownload: '14 GB' } }), /in all\./);
  assert.doesNotMatch(buildErrorPage({ ...base, ollamaInstaller: false, engine: { ok: true, firstDownload: '14 GB' } }), /in all\./);
});

test('the sentence exists in every language of the app, with its {size}', () => {
  const dir = path.join(__dirname, '..', 'locales');
  const files = fs.readdirSync(dir).filter((f) => f.endsWith('.json'));
  assert.ok(files.length >= 9);
  for (const f of files) {
    const text = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'))[KEY];
    assert.ok(text && text !== KEY, `${f}: not translated`);
    assert.ok(text.includes('{size}'), `${f}: {size} is missing`);
  }
});

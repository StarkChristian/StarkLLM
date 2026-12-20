// Context window of web tasks (context-size.js): per model instead of a fixed 16384, the same rules as the engine.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const cs = require('../context-size');

const GIB = 1024 ** 3;
const show = (ctx = 40960) => ({ model_info: {
  'general.architecture': 'qwen3', 'qwen3.context_length': ctx, 'qwen3.block_count': 36, 'qwen3.attention.head_count': 32,
  'qwen3.attention.head_count_kv': 8, 'qwen3.attention.key_length': 128, 'qwen3.attention.value_length': 128,
} });

test('the estimate matches the engine: CJK 1/char, digits 1, Latin chars/3.5', () => {
  assert.strictEqual(cs.estimateTokens(''), 0);
  assert.strictEqual(cs.estimateTokens('a'.repeat(350)), 100);
  assert.strictEqual(cs.estimateTokens('请问这封信是什么意思'), 10);
  assert.strictEqual(cs.estimateTokens('1234567890'), 10);
  assert.strictEqual(cs.estimateTokens('\u0628'.repeat(25)), 10);
});

test('model limit, cache size and memory cap', () => {
  const kv = cs.kvBytesPerToken(show());
  assert.strictEqual(cs.modelContextLength(show()), 40960);
  assert.strictEqual(kv, 36 * 8 * 256 * 2);
  assert.strictEqual(cs.memoryCap({ gpus: [] }, 5 * GIB, kv), 16384);
  assert.strictEqual(cs.memoryCap({ gpus: [{ kind: 'integrated', vram_total: 16 * GIB }] }, 5 * GIB, kv), 16384);
  assert.strictEqual(cs.memoryCap({ gpus: [{ kind: 'discrete', vram_total: 12 * GIB }] }, 5.2 * GIB, kv), 24576);
  assert.strictEqual(cs.chooseContext(8192, 131072, 32768), 8192);
  assert.strictEqual(cs.chooseContext(null, 131072, 32768), 16384);
  assert.strictEqual(cs.configuredMax({ STARKLLM_CONTEXT_MAX: '65536' }), 65536);
  assert.strictEqual(cs.configuredMax({}), 32768);
});

function fakeOllama(routes) {
  const calls = [];
  const post = async (url, init) => {
    calls.push(url);
    const r = routes[url.replace(/^.*\/api\//, '')];
    if (!r) return { ok: false, status: 500, json: async () => ({}) };
    return { ok: true, status: 200, json: async () => r };
  };
  return { post, calls };
}

test('a normal step keeps 16384; a large one grows up to the model window; cached per model', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ctx-'));
  const hw = path.join(dir, 'hardware.json');
  fs.writeFileSync(hw, JSON.stringify({ gpus: [{ kind: 'discrete', vram_total: 24 * GIB }] }));
  const { post, calls } = fakeOllama({ show: show(131072), tags: { models: [{ name: 'qwen3:8b', size: 5 * GIB }] } });
  const sizer = cs.createContextSizer({ post, ollamaUrl: 'http://127.0.0.1:11434', hardwareFile: hw, env: {} });
  const small = [{ role: 'user', content: 'Open the page' }];
  const big = [{ role: 'user', content: 'x'.repeat(80000) }];
  assert.strictEqual(await sizer.numCtx('qwen3:8b', small, []), 16384);
  assert.strictEqual(await sizer.numCtx('qwen3:8b', big, []), 32768);
  assert.strictEqual(await sizer.numCtx('qwen3:8b', small, []), 32768); // only grows: no reload between steps
  assert.strictEqual(calls.filter((u) => u.endsWith('/api/show')).length, 1);
});

test('without /api/show the web task keeps the old 16384; a small model limit wins', async () => {
  const down = cs.createContextSizer({ post: async () => { throw new Error('refused'); }, ollamaUrl: 'x', hardwareFile: '/nonexistent', env: {} });
  assert.strictEqual(await down.numCtx('m', [{ role: 'user', content: 'x'.repeat(80000) }], []), 16384);
  const { post } = fakeOllama({ show: show(8192) });
  const small = cs.createContextSizer({ post, ollamaUrl: 'x', hardwareFile: '/nonexistent', env: {} });
  assert.strictEqual(await small.numCtx('m', [{ role: 'user', content: 'hi' }], []), 8192);
});

test('webtask.js asks the sizer instead of a fixed 16384', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.ok(src.includes("require('./context-size')"));
  assert.ok(!/num_ctx:\s*16384/.test(src));
  assert.ok(/num_ctx:\s*numCtx/.test(src));
});

// backend/tests/always_thinks_templates.json: the templates of Ollama's library, also read by the engine's test
test('only a model whose template always opens a thought gets an ended one; the request of every other stays as it is', async () => {
  const { models, templates } = require('../../backend/tests/always_thinks_templates.json');
  const { ENDED } = require('../always-thinks');
  const messages = [{ role: 'user', content: 'Open the page' }];
  for (const [model, m] of Object.entries(models)) {
    const { post } = fakeOllama({ show: { ...show(), template: templates[m.template] }, tags: { models: [] } });
    const sizer = cs.createContextSizer({ post, ollamaUrl: 'http://127.0.0.1:11434', hardwareFile: 'none', env: {} });
    const body = { model, messages, tools: [{}], think: false, options: {} };
    await sizer.numCtx(model, messages, []);
    if (m.always_thinks) {
      assert.deepStrictEqual(sizer.request(body), { ...body, think: true, messages: [...messages, { role: 'assistant', content: '', thinking: ENDED }] }, model);
      assert.strictEqual(sizer.request({ ...body, think: true }).messages, messages);
    } else {
      assert.strictEqual(sizer.request(body), body, model);
    }
  }
});

test('the ended thought is the same as the engine\'s', () => {
  const engine = fs.readFileSync(path.join(__dirname, '..', '..', 'backend', 'app', 'services', 'always_thinks.py'), 'utf8');
  const words = (text) => text.replace(/\\n|["'+\s]/g, '');
  assert.ok(words(engine).includes(words(require('../always-thinks').ENDED)));
});

test('a web task sends its request through it', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(src, /JSON\.stringify\(contextSizer\(\)\.request\(\{\s+model, messages/);
});

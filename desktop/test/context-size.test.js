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
  assert.strictEqual(cs.estimateTokens('\u0628'.repeat(25)), 14); // as the engine: 25 / 1.8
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

test('a model the chat has loaded with a larger window keeps it; a smaller one does not make the step smaller', async () => {
  const routes = { show: show(131072), ps: { models: [{ name: 'qwen3:8b', context_length: 32768 }, { name: 'other:1b', context_length: 4096 }] } };
  const { post } = fakeOllama(routes);
  const sizer = cs.createContextSizer({ post, ollamaUrl: 'http://127.0.0.1:11434', hardwareFile: '/nonexistent', env: {} });
  const step = [{ role: 'user', content: 'Open the page' }];
  assert.strictEqual(await sizer.numCtx('qwen3:8b', step, []), 32768);
  assert.strictEqual(await sizer.numCtx('other:1b', step, []), 16384);
  routes.ps = { models: [] };   // unloaded: back to what the step needs
  assert.strictEqual(await sizer.numCtx('qwen3:8b', step, []), 16384);
});

test('Persian and Arabic text is counted like the engine counts it', () => {
  // the numbers of backend/app/services/context_budget.estimate_tokens for the same texts
  const fa = '\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645 \u0641\u0631\u062f\u0627 \u0628\u0631\u0648\u0645 '.repeat(100);
  const n = cs.estimateTokens(fa);
  assert.strictEqual(n, 975);
  assert.strictEqual(cs.estimateTokens('\u06f1\u06f2\u06f3\u06f4\u06f5'), 8);
});

test('a model where only every fourth layer has a growing cache', () => {
  const info = { 'general.architecture': 'qwen35', 'qwen35.block_count': 32, 'qwen35.attention.head_count': 16, 'qwen35.attention.key_length': 256,
    'qwen35.attention.value_length': 256, 'qwen35.full_attention_interval': 4, 'qwen35.context_length': 262144 };
  const layers = Array.from({ length: 32 }, (_, i) => ((i + 1) % 4 ? 0 : 4));
  assert.strictEqual(cs.kvBytesPerToken({ model_info: { ...info, 'qwen35.attention.head_count_kv': layers } }), 8 * 4 * 512 * 2);
  assert.strictEqual(cs.kvBytesPerToken({ model_info: { ...info, 'qwen35.attention.head_count_kv': 4 } }), 8 * 4 * 512 * 2);
});

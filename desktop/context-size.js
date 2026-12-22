// The context window of a web task (context management step 1, 29 Nov 2026): the same rules as the engine's
// backend/app/services/context_budget.py, so a web task and the chat ask Ollama for the same sizes.
//  * per model: min(the model's own limit from Ollama's /api/show, what fits in the video memory next to the model
//    (<data>/hardware.json, written by hardware.js), the setting STARKLLM_CONTEXT_MAX (default 32768));
//  * never below the 16384 every web task got before, unless the model cannot do more; 16384 when /api/show fails;
//  * per request the smallest of 16384, 32768, ... that holds the prompt, so a normal step keeps today's window and only
//    a large one (terminal mode with many files) gets more. Per model it only grows: a new size reloads the model. A model
//    the chat has loaded with a larger window (Ollama's /api/ps) keeps it, for the same reason.
const fs = require('fs');
const path = require('path');

const DEFAULT_CONTEXT = 16384;
const MIN_CONTEXT = 2048;
const ANSWER_TOKENS = 1024;
const GIB = 1024 ** 3;
const GPU_USABLE = 0.9;
const WORK_BUFFERS = 0.75 * GIB;
const CACHE_SLACK = 1.2;
const STEP = 8192;
const CACHE_MS = 10 * 60 * 1000;
const FAILED_CACHE_MS = 60 * 1000;

const CJK = /[⺀-⿟　-ヿ㄀-ㇿ㐀-䶿一-鿿ꥠ-꥿가-퟿豈-﫿＀-￯]|[\ud840-\ud8bf][\udc00-\udfff]/g;
// Arabic script with the (non-)joiners of Persian half-spaces: fewer characters per token than the other scripts
const ARABIC = /[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff\u200c\u200d]/g;
const OTHER_SCRIPT = /[Ͱ-῿Ⰰ-ⷿꙀ-ꣿיִ-\ufdff\ufe70-\ufefc]/g;
const DIGIT = /[\d\u0660-\u0669\u06f0-\u06f9]/g;

// The same estimate as context_budget.estimate_tokens: CJK 1 token/char, digits 1, Arabic script chars/1.8, other scripts chars/2.5, the rest chars/3.5.
function estimateTokens(text) {
  const s = String(text || '');
  if (!s) return 0;
  const count = (re) => (s.match(re) || []).length;
  const cjkMatches = s.match(CJK) || [];
  const cjkUnits = cjkMatches.reduce((n, m) => n + m.length, 0);
  const arabic = count(ARABIC);
  const other = (s.replace(ARABIC, '').match(OTHER_SCRIPT) || []).length; // Arabic letters are in both: counted once
  const digits = count(DIGIT);
  const rest = Math.max(0, s.length - cjkUnits - arabic - other - digits);
  return Math.ceil(cjkMatches.length + digits + arabic / 1.8 + other / 2.5 + rest / 3.5);
}

function neededWindow(messages, tools, numPredict) {
  let n = 0;
  for (const m of messages || []) n += estimateTokens(m && m.content) + 4;
  if (tools && tools.length) n += estimateTokens(JSON.stringify(tools));
  return n + (Number.isInteger(numPredict) && numPredict > 0 ? numPredict : ANSWER_TOKENS) + 256;
}

function modelInfoValue(show, suffix) {
  const info = (show && show.model_info) || {};
  if (typeof info !== 'object') return null;
  const arch = String(info['general.architecture'] || '');
  if (arch && Object.prototype.hasOwnProperty.call(info, `${arch}.${suffix}`)) return info[`${arch}.${suffix}`];
  for (const [k, v] of Object.entries(info)) if (k.endsWith('.' + suffix)) return v;
  return null;
}

function positiveInt(v) {
  if (Array.isArray(v)) v = Math.max(0, ...v.filter((x) => typeof x === 'number'));
  return typeof v === 'number' && v > 0 ? Math.floor(v) : null;
}

function modelContextLength(show) {
  return positiveInt(modelInfoValue(show, 'context_length'));
}

function kvBytesPerToken(show) {
  const layers = positiveInt(modelInfoValue(show, 'block_count'));
  const heads = positiveInt(modelInfoValue(show, 'attention.head_count'));
  const perLayer = modelInfoValue(show, 'attention.head_count_kv');
  const kvHeads = positiveInt(perLayer) || heads;
  // Qwen3.5 and others: only every n-th layer has a cache that grows with the window (context_budget.kv_bytes_per_token)
  const every = positiveInt(modelInfoValue(show, 'full_attention_interval'));
  let keyLen = positiveInt(modelInfoValue(show, 'attention.key_length'));
  let valueLen = positiveInt(modelInfoValue(show, 'attention.value_length'));
  if (!(keyLen && valueLen)) {
    const embed = positiveInt(modelInfoValue(show, 'embedding_length'));
    if (!(embed && heads)) return null;
    keyLen = valueLen = Math.floor(embed / heads);
  }
  if (!(layers && kvHeads)) return null;
  const cached = Array.isArray(perLayer) && perLayer.length === layers
    ? perLayer.reduce((n, h) => n + (h > 0 ? h : 0), 0)
    : (every > 1 ? Math.max(1, Math.floor(layers / every)) : layers) * kvHeads;
  return cached * (keyLen + valueLen) * 2;
}

// As model_fit.graphics_card: the graphics card of its own with the most video memory.
function graphicsCard(hw) {
  const cards = ((hw && hw.gpus) || []).filter((g) => g && g.kind !== 'integrated' && (g.vram_total || 0) > 0);
  return cards.length ? cards.reduce((a, b) => (b.vram_total > a.vram_total ? b : a)) : null;
}

function memoryCap(hw, modelBytes, kvPerToken) {
  const card = graphicsCard(hw);
  if (!card || !modelBytes || !kvPerToken) return DEFAULT_CONTEXT;
  const free = card.vram_total * GPU_USABLE - modelBytes - WORK_BUFFERS;
  const tokens = free > 0 ? Math.floor(free / (kvPerToken * CACHE_SLACK)) : 0;
  return Math.max(DEFAULT_CONTEXT, Math.floor(tokens / STEP) * STEP);
}

function configuredMax(env = process.env) {
  const v = parseInt(env.STARKLLM_CONTEXT_MAX || '', 10);
  return Math.max(MIN_CONTEXT, Number.isFinite(v) && v > 0 ? v : 32768);
}

function chooseContext(modelLimit, memCap, configMax) {
  return Math.max(MIN_CONTEXT, Math.min(modelLimit || DEFAULT_CONTEXT, memCap, configMax));
}

// The window for one request: the smallest of 16384, 32768, ... that holds it, at most maxSize (a smaller model limit wins).
function windowFor(need, maxSize) {
  let size = DEFAULT_CONTEXT;
  while (size < need && size < maxSize) size *= 2;
  return Math.max(MIN_CONTEXT, Math.min(size, maxSize));
}

// Does the model begin every answer with an open thought, whatever "think" says ("qwen3:4b")? Read from its template, as
// the engine does (backend/app/services/always_thinks.py; both are tested with backend/tests/always_thinks_templates.json).
function opensAThought(template) {
  const text = typeof template === 'string' ? template : '';
  const start = text.slice(Math.max(0, text.lastIndexOf('assistant'))); // what stands in front of the answer
  return text.includes('.Thinking') && start.includes('<think>') && !start.includes('</think>') && !/\.(?:IsThinkSet|Think)\b/.test(start);
}

/**
 * deps.post(url, init) -> fetch-like response (through the network layer); deps.ollamaUrl; deps.hardwareFile: path of
 * <data>/hardware.json; deps.env; deps.now. Returns { maxContext(model), numCtx(model, messages, tools, numPredict),
 * alwaysThinks(model): known after numCtx() }.
 */
function createContextSizer({ post, ollamaUrl, hardwareFile, env = process.env, now = () => Date.now() }) {
  const cache = new Map();
  const used = new Map();
  const readHardware = () => {
    try { return JSON.parse(fs.readFileSync(hardwareFile, 'utf8')); } catch { return {}; }
  };
  const json = async (url, body) => {
    const res = await post(url, { method: body ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
    if (!res.ok) throw new Error(`Ollama ${res.status}`);
    return res.json();
  };
  // Ollama leaves a list out of the short answer (null or []): only the long one has the heads of every layer
  async function readLayers(model, show) {
    const info = (show && show.model_info) || {};
    const key = Object.keys(info).find((k) => k.endsWith('.attention.head_count_kv') && (!info[k] || (Array.isArray(info[k]) && !info[k].length)));
    if (!key) return;
    try {
      const full = await json(`${ollamaUrl}/api/show`, { model, verbose: true });
      if (Array.isArray((full.model_info || {})[key])) info[key] = full.model_info[key];
    } catch { /* counted as if all layers were alike */ }
  }
  async function maxContext(model) {
    const hit = cache.get(model);
    if (hit && now() - hit.at < hit.ttl) return hit.size;
    let size;
    let thinks = false;
    let ttl = CACHE_MS;
    try {
      const show = await json(`${ollamaUrl}/api/show`, { model });
      thinks = opensAThought(show && show.template);
      await readLayers(model, show);
      const kv = kvBytesPerToken(show);
      let cap = DEFAULT_CONTEXT;
      if (kv) {
        let modelBytes = null;
        try {
          const tags = await json(`${ollamaUrl}/api/tags`);
          const m = ((tags && tags.models) || []).find((x) => x && x.name === model);
          modelBytes = m ? positiveInt(m.size) : null;
        } catch { /* no size: no larger window */ }
        cap = memoryCap(readHardware(), modelBytes, kv);
      }
      size = chooseContext(modelContextLength(show), cap, configuredMax(env));
    } catch {
      size = Math.min(DEFAULT_CONTEXT, configuredMax(env));
      ttl = FAILED_CACHE_MS;
    }
    cache.set(model, { size, thinks, at: now(), ttl });
    return size;
  }
  // the window the model is loaded with now; 0 when it is not loaded or Ollama does not say
  async function loadedWindow(model) {
    try {
      const ps = await json(`${ollamaUrl}/api/ps`);
      const m = ((ps && ps.models) || []).find((x) => x && (x.name === model || x.model === model || x.name === `${model}:latest`));
      return (m && positiveInt(m.context_length)) || 0;
    } catch { return 0; }
  }
  async function numCtx(model, messages, tools, numPredict) {
    const max = await maxContext(model);
    const size = Math.max(windowFor(neededWindow(messages, tools, numPredict), max), Math.min(used.get(model) || 0, max));
    used.set(model, size);
    return Math.max(size, await loadedWindow(model));
  }
  return { maxContext, numCtx, alwaysThinks: (model) => Boolean((cache.get(model) || {}).thinks) };
}

function hardwareFileIn(userData) {
  return path.join(userData, 'data', 'hardware.json');
}

module.exports = {
  createContextSizer, estimateTokens, neededWindow, modelContextLength, kvBytesPerToken, memoryCap, chooseContext, windowFor,
  configuredMax, hardwareFileIn, opensAThought, DEFAULT_CONTEXT,
};

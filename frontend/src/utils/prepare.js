// Settings > Privacy & network > Prepare: what to download before the connection is closed, one after another, and
// (when the user asked for it) closing afterwards. Pure, with fetch passed in, so node tests it.

// what can be prepared, in the order it is downloaded; "on": preselected
const ORDER = [
  ['chat_model', 'model', true], ['search_model', 'model', true], ['ocr_language', 'ocr', true], ['speech_small', 'speech', true],
  ['image_model', 'model', false], ['speech_large', 'speech', false], ['reranker', 'reranker', false],
];
const ADMIN_ONLY = new Set(['ocr', 'reranker']);

// -> [{ key, kind, present (true/false/null), name, code, bytes, on, locked }]; locked: only the administrator may
export function prepareItems(data) {
  const parts = data?.parts || {};
  const plan = data?.plan || {};
  return ORDER.filter(([key]) => parts[key]).map(([key, kind, on]) => {
    const p = { ...parts[key], ...(plan[key] || {}) };
    const locked = ADMIN_ONLY.has(kind) && data.can_manage === false;
    // a text recognition that is not there cannot use a language
    const usable = key !== 'ocr_language' || parts.ocr?.present !== false;
    return { key, kind, present: parts[key].present, name: p.name || '', code: p.code || '', bytes: p.bytes || 0, locked, on: on && !locked && parts[key].present === false && usable, usable };
  }).filter((i) => i.usable);
}

export const totalBytes = (items, chosen) => items.filter((i) => chosen.has(i.key)).reduce((n, i) => n + i.bytes, 0);

// room that must stay free besides the downloads
const SPARE = 2e9;
export function spaceProblem(items, chosen, free) {
  const need = totalBytes(items, chosen) + SPARE;
  return typeof free === 'number' && free > 0 && need > free ? { need, free } : null;
}

export class PrepareError extends Error {
  constructor(code, message) { super(message || code); this.code = code; }
}

const headers = (token) => ({ Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' });

async function failed(res) {
  const body = await res.json().catch(() => ({}));
  const detail = body && body.detail;
  const text = typeof detail === 'string' ? detail : (detail && (detail.message || detail.code)) || `HTTP ${res.status}`;
  if (res.status === 409 && /offline/i.test(text)) return new PrepareError('offline', text);
  return new PrepareError(res.status === 403 ? 'not_allowed' : 'failed', text);
}

async function pullModel(item, { token, fetchFn, signal, onPercent }) {
  const res = await fetchFn('/api/v1/chat/models/pull', { method: 'POST', headers: headers(token), body: JSON.stringify({ model_name: item.name }), signal });
  if (!res.ok) throw await failed(res);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let rest = '';
  let last = {};
  const sizes = new Map(); // one figure for the whole model: Ollama reports each of its files
  const line = (text) => {
    if (!text.trim()) return;
    let msg;
    try { msg = JSON.parse(text); } catch (_) { return; }
    if (msg.error) throw new PrepareError(/offline/i.test(msg.error) ? 'offline' : 'failed', msg.error);
    last = msg;
    if (msg.digest && msg.total) {
      sizes.set(msg.digest, [msg.completed || 0, msg.total]);
      const sum = [...sizes.values()].reduce(([a, b], [c, d]) => [a + c, b + d], [0, 0]);
      onPercent(Math.floor((100 * sum[0]) / sum[1]));
    }
  };
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const lines = (rest + decoder.decode(value, { stream: true })).split('\n');
    rest = lines.pop();
    lines.forEach(line);
  }
  line(rest);
  // a stream that just ends was interrupted, also when no error was said
  if (last.status !== 'success') throw new PrepareError('interrupted', last.status || 'interrupted');
}

async function installScanLanguage(item, { token, fetchFn, signal }) {
  const res = await fetchFn(`/api/v1/ocr/languages/${encodeURIComponent(item.code)}/install`, { method: 'POST', headers: headers(token), signal });
  if (!res.ok) throw await failed(res);
  const info = await res.json();
  // downloaded is not yet used: scans are read with the chosen languages, at most max_languages of them
  const wanted = info.wanted || [];
  if (!wanted.includes(item.code) && wanted.length < (info.max_languages || 4)) {
    const put = await fetchFn('/api/v1/ocr/languages', { method: 'PUT', headers: headers(token), body: JSON.stringify({ languages: [...wanted, item.code] }), signal });
    if (!put.ok) throw await failed(put);
  }
}

async function poll(read, { signal, wait }) {
  for (;;) {
    if (signal && signal.aborted) throw new PrepareError('stopped');
    const s = await read();
    if (s.done) return;
    if (s.failed) throw new PrepareError(s.failed === 'offline' ? 'offline' : 'failed', s.failed);
    await wait(2000);
  }
}

async function installSpeech(item, o) {
  const { token, fetchFn, signal } = o;
  const res = await fetchFn(`/api/v1/voice/models/${item.key}/install`, { method: 'POST', headers: headers(token), signal });
  if (!res.ok) throw await failed(res);
  await poll(async () => {
    const r = await fetchFn('/api/v1/voice/models', { headers: headers(token), signal });
    if (!r.ok) throw await failed(r);
    const s = (await r.json())[item.key] || {};
    return { done: s.present && s.state !== 'downloading', failed: s.state === 'failed' ? s.error : s.state === 'idle' && !s.present ? 'download_failed' : '' };
  }, o);
}

async function installReranker(item, o) {
  const { token, fetchFn, signal, onPercent } = o;
  const res = await fetchFn('/api/v1/reranker/install', { method: 'POST', headers: headers(token), signal });
  if (!res.ok) throw await failed(res);
  await poll(async () => {
    const r = await fetchFn('/api/v1/reranker', { headers: headers(token), signal });
    if (!r.ok) throw await failed(r);
    const s = await r.json();
    const job = s.download || {};
    if (job.total) onPercent(Math.floor((100 * (job.done || 0)) / job.total));
    return { done: s.installed && job.state !== 'downloading', failed: job.state === 'failed' ? job.error || 'download_failed' : '' };
  }, o);
}

const INSTALL = { model: pullModel, ocr: installScanLanguage, speech: installSpeech, reranker: installReranker };

/**
 * Downloads the chosen items one after another. onState(key, { state: 'waits'|'downloading'|'done'|'failed', percent, error }).
 * One that fails does not stop the others, except when the connection was closed or the user stopped.
 * close: turns the switch on when everything chosen is here; nothing is closed after a failure.
 * -> { ok, stopped, closed, failed: [keys] }
 */
export async function runPrepare({ items, chosen, token, onState = () => {}, signal, close = null, fetchFn = (...a) => fetch(...a), wait = (ms) => new Promise((r) => setTimeout(r, ms)) }) {
  const todo = items.filter((i) => chosen.has(i.key) && i.present !== true && !i.locked);
  todo.forEach((i) => onState(i.key, { state: 'waits' }));
  const bad = [];
  let stopped = false;
  for (const item of todo) {
    if (signal && signal.aborted) { stopped = true; break; }
    onState(item.key, { state: 'downloading', percent: null });
    try {
      await INSTALL[item.kind](item, { token, fetchFn, signal, wait, onPercent: (percent) => onState(item.key, { state: 'downloading', percent }) });
      onState(item.key, { state: 'done' });
    } catch (e) {
      if (signal && signal.aborted) { stopped = true; onState(item.key, { state: 'failed', error: 'stopped' }); break; }
      bad.push(item.key);
      onState(item.key, { state: 'failed', error: e.code || 'failed' });
      if (e.code === 'offline') { stopped = true; break; }
    }
  }
  const ok = !stopped && bad.length === 0;
  let closed = false;
  if (ok && close) { await close(); closed = true; }
  return { ok, stopped, closed, failed: bad };
}

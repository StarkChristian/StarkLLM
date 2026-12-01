// Prepare for work without internet: what is offered, downloaded one after another, and closed only when all is here.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { prepareItems, runPrepare, spaceProblem, totalBytes } from '../src/utils/prepare.js';

const data = (over = {}, more = {}) => ({
  can_manage: true,
  parts: {
    chat_model: { present: false }, search_model: { present: false, name: 'nomic-embed-text', bytes: 274e6 }, image_model: { present: false },
    ocr: { present: true }, ocr_language: { present: false, code: 'fas', name: 'Persian', bytes: 4e6 }, speech_small: { present: false, bytes: 145e6 },
    speech_large: { present: false, bytes: 1.62e9 }, reranker: { present: false, bytes: 358e6 }, ...over,
  },
  plan: { chat_model: { name: 'qwen3:4b', bytes: 2.5e9 }, image_model: { name: 'gemma3:4b', bytes: 3.3e9 }, disk_free: 50e9 }, ...more,
});
const ok = (body = {}) => ({ ok: true, status: 200, json: async () => body });
const no = (status, detail) => ({ ok: false, status, json: async () => ({ detail }) });
const stream = (...lines) => {
  const chunks = [...lines.map((l) => new TextEncoder().encode(`${JSON.stringify(l)}\n`))];
  return { ok: true, status: 200, body: { getReader: () => ({ read: async () => (chunks.length ? { value: chunks.shift(), done: false } : { done: true }) }) } };
};
const success = () => stream({ status: 'pulling', digest: 'a', total: 100, completed: 50 }, { status: 'success' });

function engine(answers = {}) {
  const calls = [];
  const fetchFn = async (url, o = {}) => {
    const call = `${o.method || 'GET'} ${url}`;
    calls.push(o.body ? `${call} ${o.body}` : call);
    for (const [k, v] of Object.entries(answers)) if (call.startsWith(k) || `${call} ${o.body || ''}`.includes(k)) return typeof v === 'function' ? v() : v;
    if (url.endsWith('/pull')) return success();
    if (url.includes('/ocr/') && url.endsWith('/install')) return ok({ wanted: ['eng', 'deu'], max_languages: 4 });
    if (url.endsWith('/voice/models')) return ok({ speech_small: { present: true, state: 'idle' }, speech_large: { present: true, state: 'idle' } });
    if (url.endsWith('/reranker')) return ok({ installed: true, download: { state: 'idle', done: 1, total: 1 } });
    return ok({});
  };
  return { calls, fetchFn };
}
const run = async (chosen, { answers, items = prepareItems(data()), ...more } = {}) => {
  const e = engine(answers);
  const states = [];
  let closed = 0;
  const r = await runPrepare({ items, chosen: new Set(chosen), token: 't', fetchFn: e.fetchFn, wait: async () => {}, onState: (k, s) => states.push([k, s.state, s.percent ?? s.error ?? null]), close: async () => { closed++; }, ...more });
  return { r, states, closed, calls: e.calls };
};
const ALL = ['chat_model', 'search_model', 'image_model', 'ocr_language', 'speech_small', 'speech_large', 'reranker'];

test('what is offered and preselected: the small things everyone needs, with the model for this PC', () => {
  const items = prepareItems(data());
  assert.deepEqual(items.filter((i) => i.on).map((i) => i.key), ['chat_model', 'search_model', 'ocr_language', 'speech_small']);
  assert.equal(items.find((i) => i.key === 'chat_model').name, 'qwen3:4b');
  assert.equal(prepareItems(data({ chat_model: { present: true } })).find((i) => i.key === 'chat_model').on, false);
  assert.equal(prepareItems(data({ chat_model: { present: null } })).find((i) => i.key === 'chat_model').on, false, 'not known is not missing');
  assert.ok(!prepareItems(data({ ocr: { present: false } })).some((i) => i.key === 'ocr_language'), 'no text recognition, no language');
  const other = prepareItems(data({}, { can_manage: false }));
  assert.deepEqual(other.filter((i) => i.locked).map((i) => i.key).sort(), ['ocr_language', 'reranker']);
  assert.ok(!other.find((i) => i.key === 'ocr_language').on);
});

test('the room on the disk', () => {
  const items = prepareItems(data());
  assert.equal(totalBytes(items, new Set(['search_model', 'speech_small'])), 419e6);
  assert.equal(spaceProblem(items, new Set(ALL), 50e9), null);
  const p = spaceProblem(items, new Set(['chat_model']), 3e9);
  assert.ok(p.need > 4e9 && p.free === 3e9);
  assert.equal(spaceProblem(items, new Set(ALL), undefined), null, 'not known: not blocked');
});

test('everything, one after another, then it closes by itself', async () => {
  const { r, states, closed, calls } = await run(ALL);
  assert.deepEqual(r, { ok: true, stopped: false, closed: true, failed: [] });
  assert.equal(closed, 1);
  assert.deepEqual(states.filter((s) => s[1] === 'done').map((s) => s[0]), ['chat_model', 'search_model', 'ocr_language', 'speech_small', 'image_model', 'speech_large', 'reranker']);
  assert.ok(states.some((s) => s[0] === 'chat_model' && s[1] === 'downloading' && s[2] === 50));
  assert.ok(calls.includes('POST /api/v1/chat/models/pull {"model_name":"qwen3:4b"}'));
  assert.ok(calls.includes('PUT /api/v1/ocr/languages {"languages":["eng","deu","fas"]}'), 'the language is used, not only downloaded');
  const first = (s) => calls.findIndex((c) => c.includes(s));
  assert.ok(first('qwen3:4b') < first('nomic') && first('nomic') < first('/ocr/'));
});

test('without the wish it stays connected', async () => {
  const { r } = await run(['speech_small'], { close: null });
  assert.deepEqual(r, { ok: true, stopped: false, closed: false, failed: [] });
});

test('one that fails does not stop the others, and nothing is closed', async () => {
  const { r, closed, states } = await run(['chat_model', 'search_model', 'speech_small'], { answers: { qwen3: () => stream({ error: 'no such model' }) } });
  assert.deepEqual(r, { ok: false, stopped: false, closed: false, failed: ['chat_model'] });
  assert.equal(closed, 0);
  assert.deepEqual(states.filter((s) => s[1] === 'done').map((s) => s[0]), ['search_model', 'speech_small']);
});

test('a download that just ends was interrupted: not taken for complete', async () => {
  const { r, states, closed } = await run(['chat_model'], { answers: { qwen3: () => stream({ status: 'pulling', digest: 'a', total: 100, completed: 99 }) } });
  assert.deepEqual([r.ok, closed], [false, 0]);
  assert.deepEqual(states.at(-1), ['chat_model', 'failed', 'interrupted']);
});

test('the connection closed meanwhile stops the rest', async () => {
  for (const answer of [() => stream({ error: 'Fully offline mode is on: the connection was blocked.' }), () => no(409, { code: 'offline' })]) {
    const { r, calls, closed, states } = await run(['chat_model', 'search_model'], { answers: { qwen3: answer } });
    assert.deepEqual([r.ok, r.stopped, closed], [false, true, 0]);
    assert.ok(!calls.some((c) => c.includes('nomic')));
    assert.deepEqual(states.at(-1), ['chat_model', 'failed', 'offline']);
  }
});

test('the user stops: nothing more is asked, nothing is closed', async () => {
  const stop = new AbortController();
  const { r, calls, closed } = await run(['chat_model', 'search_model'], { signal: stop.signal, answers: { qwen3: () => { stop.abort(); throw new Error('aborted'); } } });
  assert.deepEqual([r.ok, r.stopped, closed], [false, true, 0]);
  assert.equal(calls.length, 1);
});

test('speech and search models are waited for until they are here, or said to have failed', async () => {
  let n = 0;
  const waiting = { 'GET /api/v1/voice/models': () => ok({ speech_small: n++ < 2 ? { present: false, state: 'downloading' } : { present: true, state: 'idle' } }) };
  assert.equal((await run(['speech_small'], { answers: waiting })).r.ok, true);
  assert.equal(n, 3);
  const bad = { 'GET /api/v1/voice/models': () => ok({ speech_small: { present: false, state: 'failed', error: 'download_failed' } }) };
  assert.deepEqual((await run(['speech_small'], { answers: bad })).r.failed, ['speech_small']);
  const gone = { 'GET /api/v1/voice/models': () => ok({ speech_small: { present: false, state: 'idle' } }) };
  assert.deepEqual((await run(['speech_small'], { answers: gone })).r.failed, ['speech_small'], 'the engine started again meanwhile: not waited for ever');
  const broken = { 'GET /api/v1/reranker': () => ok({ installed: false, download: { state: 'failed', error: 'checksum' } }) };
  assert.deepEqual((await run(['reranker'], { answers: broken })).r.failed, ['reranker']);
});

test('what is here already, or only for the administrator, is not downloaded', async () => {
  const items = prepareItems(data({ chat_model: { present: true } }, { can_manage: false }));
  const { r, calls } = await run(['chat_model', 'ocr_language'], { items });
  assert.deepEqual(calls, []);
  assert.equal(r.ok, true);
});

test('a scan language is not added when four are chosen already', async () => {
  const full = { 'POST /api/v1/ocr/languages/fas/install': () => ok({ wanted: ['eng', 'deu', 'fra', 'spa'], max_languages: 4 }) };
  const { r, calls } = await run(['ocr_language'], { answers: full });
  assert.equal(r.ok, true);
  assert.ok(!calls.some((c) => c.startsWith('PUT')));
});

test('a switch that cannot be turned on is an error, not a success', async () => {
  await assert.rejects(run(['speech_small'], { close: async () => { throw new Error('engine_unreachable'); } }), /engine_unreachable/);
});

test('the list is there while connected, leaving it stops the downloads, and its result is announced', () => {
  const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'components');
  assert.match(fs.readFileSync(path.join(src, 'WhatWorks.jsx'), 'utf8'), /!offline && data\.plan && <PrepareList/);
  const list = fs.readFileSync(path.join(src, 'PrepareList.jsx'), 'utf8');
  assert.match(list, /useEffect\(\(\) => \(\) => \{ if \(stop\.current\) stop\.current\.abort\(\); \}, \[\]\)/);
  assert.match(list, /role="status">\{result\}/);
  assert.match(list, /close: closeAfter \? \(\) => setOffline\(token, true\) : null/);
});

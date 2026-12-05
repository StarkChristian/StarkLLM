// Context management step 2: the API client, the context meter of a chat and the plan and notes of a web task.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createApi, ApiError } from '../src/api/client.js';
import { contextLevel, meterView, contextUrl, contextSummaryUrl } from '../src/utils/contextMeter.js';
import { reduceWebTask, initialWebTask, previousWebTask } from '../src/utils/webTask.js';

const response = (status, body, type = 'application/json') => ({
  status, ok: status >= 200 && status < 300,
  headers: { get: (k) => (k.toLowerCase() === 'content-type' ? type : null) },
  json: async () => (typeof body === 'string' ? JSON.parse(body) : body),
  text: async () => (typeof body === 'string' ? body : JSON.stringify(body)),
});

test('the client sends the token once, JSON bodies, and reads JSON', async () => {
  const calls = [];
  const api = createApi({ fetchImpl: async (url, init) => { calls.push({ url, init }); return response(200, { ok: 1 }); }, getToken: () => 'tok' });
  assert.deepEqual(await api.post('/api/v1/x', { model: 'm' }), { ok: 1 });
  assert.equal(calls[0].init.method, 'POST');
  assert.equal(calls[0].init.headers.Authorization, 'Bearer tok');
  assert.equal(calls[0].init.headers['Content-Type'], 'application/json');
  assert.equal(calls[0].init.body, '{"model":"m"}');
  await api.get('/api/v1/y', { token: 'other' });
  assert.equal(calls[1].init.headers.Authorization, 'Bearer other');
  assert.equal(calls[1].init.body, undefined);
});

test('a 401 is one path: the app is told and the call throws; other errors carry the engine\'s detail', async () => {
  let out = 0;
  const api401 = createApi({ fetchImpl: async () => response(401, {}), getToken: () => 't', onUnauthorized: () => { out++; } });
  await assert.rejects(api401.get('/a'), (e) => e instanceof ApiError && e.status === 401);
  assert.equal(out, 1);
  const api404 = createApi({ fetchImpl: async () => response(404, { detail: 'Chat not found' }), getToken: () => 't', onUnauthorized: () => { out++; } });
  await assert.rejects(api404.del('/b'), (e) => e.status === 404 && e.message === 'Chat not found');
  assert.equal(out, 1);
  const api422 = createApi({ fetchImpl: async () => response(422, { detail: [{ msg: 'field required' }] }), getToken: () => 't' });
  await assert.rejects(api422.post('/c', {}), /field required/);
});

test('the meter: levels, nothing before the first answer, "summarise now" only for a half full chat', () => {
  assert.equal(contextLevel(10), 'ok');
  assert.equal(contextLevel(70), 'high');
  assert.equal(contextLevel(95), 'full');
  assert.equal(contextLevel(null), '');
  assert.equal(meterView({ percent: null, summary: null }), null);
  assert.equal(meterView(null), null);
  const half = meterView({ percent: 55.4, summary: null });
  assert.equal(half.percent, 55);
  assert.equal(half.offerSummary, true);
  assert.equal(meterView({ percent: 55, summary: null }, { generating: true }).offerSummary, false);
  const done = meterView({ percent: 40, summary: '## Facts\n- 4711', summarised_messages: 12 });
  assert.equal(done.folded, 12);
  assert.equal(done.offerSummary, false);
  assert.equal(meterView({ percent: 130 }).percent, 100);
  assert.equal(contextUrl(7), '/api/v1/chat/session/7/context');
  assert.equal(contextSummaryUrl(7), '/api/v1/chat/session/7/context/summary');
});

test('a web task card gets the plan with its ticks and the notes; a follow-up carries the notes', () => {
  let s = reduceWebTask(initialWebTask('Train or bus?'), { type: 'started' });
  s = reduceWebTask(s, { type: 'plan', steps: ['train', 'bus', 'compare'] });
  assert.deepEqual(s.plan, { steps: ['train', 'bus', 'compare'], done: [] });
  s = reduceWebTask(s, { type: 'plan', steps: ['train', 'bus', 'compare'], done: [1, 'x', 2] });
  assert.deepEqual(s.plan.done, [1, 2]);
  s = reduceWebTask(s, { type: 'notes', notes: [{ text: 'ICE 49 EUR', host: 'bahn.de' }, { text: '' }] });
  assert.deepEqual(s.notes, [{ text: 'ICE 49 EUR', host: 'bahn.de' }]);
  s = reduceWebTask(s, { type: 'answer', text: 'The bus.', notes: [{ text: 'ICE 49 EUR', host: 'bahn.de' }, { text: 'Bus 19 EUR', host: 'flix.de' }] });
  assert.equal(s.notes.length, 2);
  const prev = previousWebTask([{ role: 'user', content: 'Train or bus?' }, { role: 'assistant', content: 'The bus.', webTask: s }]);
  assert.deepEqual(prev.notes, ['ICE 49 EUR', 'Bus 19 EUR']);
  assert.equal(reduceWebTask(s, { type: 'plan', steps: 'x' }), s, 'a plan that is no list changes nothing');
});

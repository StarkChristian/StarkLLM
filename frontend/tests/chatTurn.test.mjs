// B16 (MSI, 2.7.1-t1): a long answer runs, Stop, at once a new question. The first question kept "[Generation stopped]",
// the second got the first's partial answer, the whole second answer was lost.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { answerEnd, createAnswers, messageKey, newTurnId, patchTurn, stopOnEngine, STOPPED_MARK } from '../src/utils/chatTurn.js';

const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const deferred = () => { let resolve; const promise = new Promise((r) => { resolve = r; }); return { promise, resolve }; };
const tick = () => new Promise((r) => setTimeout(r, 0));

function chat() {
  const log = [];
  let last = null;
  let messages = [];
  const stores = [];
  const answers = createAnswers({
    stop: (a) => { const d = deferred(); stores.push({ a, d }); log.push(`stop ${a.turnId}`); return d.promise; },
    onStopped: (a, stored) => { messages = patchTurn(messages, a.turnId, { content: stored ? stored.content : a.text }); log.push(`stored ${a.turnId}`); },
  });
  const ask = async (name) => {
    messages = [...messages, { role: 'user', content: name }, { role: 'assistant', content: '', turnId: name }];
    const a = answers.begin({ turnId: name, chatId: 7 });
    last = a;
    await answers.settled(a);
    if (!a.stopped) log.push(`ask ${name}`);
    return a;
  };
  const piece = (a, text) => { a.text += text; messages = patchTurn(messages, a.turnId, { content: a.text }); };
  return { answers: { ...answers, stop: () => answers.stop(last), settled: () => answers.settled({ chatId: 7 }), current: () => answers.here({ chatId: 7 }) }, ask, piece, stores, log, shown: () => messages.filter((m) => m.role === 'assistant').map((m) => m.content) };
}

test('a new question waits until the stopped answer is stored', async () => {
  const c = chat();
  await c.ask('first');
  c.answers.stop();
  const second = c.ask('second');
  await tick();
  assert.deepEqual(c.log, ['ask first', 'stop first']); // not asked yet
  c.stores[0].d.resolve({ content: 'part of first' });
  await second;
  assert.deepEqual(c.log, ['ask first', 'stop first', 'stored first', 'ask second']);
});

test('what still comes of the first answer is not written into the second', async () => {
  const c = chat();
  const first = await c.ask('first');
  c.piece(first, 'A1 ');
  c.answers.stop();
  c.stores[0].d.resolve({ content: 'A1 all that is stored' });
  const second = await c.ask('second');
  c.piece(second, 'B1');
  c.piece(first, 'late');                     // a piece that was on its way
  assert.equal(c.shown()[1], 'B1');
  assert.equal(c.answers.end(first), false);  // the first's end does not end the second
  assert.equal(c.answers.current(), second);
  assert.equal(c.answers.end(second), true);
});

test('the chat shows the text that is stored, not the text the page had read', async () => {
  const c = chat();
  const a = await c.ask('first');
  c.piece(a, 'two lines');
  const done = c.answers.stop();
  c.stores[0].d.resolve({ content: 'two lines and a third' });
  await done;
  assert.deepEqual(c.shown(), ['two lines and a third']);
});

test('the engine does not answer the stop: the text the page has stays, and the next question goes', async () => {
  const c = chat();
  const a = await c.ask('first');
  c.piece(a, 'part');
  c.answers.stop();
  c.stores[0].d.resolve(Promise.reject(new TypeError('Failed to fetch')));
  await c.ask('second');
  assert.deepEqual(c.shown(), ['part', '']);
  assert.equal(c.log.at(-1), 'ask second');
});

test('two stops one after the other are stored in their order', async () => {
  const c = chat();
  await c.ask('first');
  c.answers.stop();
  const second = c.ask('second');
  c.answers.stop();                          // stopped while it still waited for the first
  await tick();
  c.stores[1].d.resolve({ content: 'second' });
  await tick();
  assert.ok(!c.log.includes('stored second'));
  c.stores[0].d.resolve({ content: 'first' });
  await second;
  await c.answers.settled();
  assert.deepEqual(c.log, ['ask first', 'stop first', 'stop second', 'stored first', 'stored second']); // never asked
});

test('nothing to stop', () => assert.equal(chat().answers.stop(), null));

test('a turn of another chat changes nothing (the same list)', () => {
  const list = [{ role: 'user', content: 'q', turnId: 'x' }];
  assert.equal(patchTurn(list, 'x', { content: 'y' }), list); // the question is not the answer
  assert.equal(patchTurn([], 'x', {}).length, 0);
  assert.notEqual(newTurnId(), newTurnId());
});

test('a stored message and one that is not stored yet never have the same key', () => {
  const list = [{ id: 1 }, { role: 'user' }, { turnId: 'a' }, { id: 3 }, { turnId: 'b', id: 2 }, { role: 'system' }];
  assert.equal(new Set(list.map(messageKey)).size, list.length);
  assert.match(readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8'), /key=\{messageKey\(msg, i\)\}/);
});

test('the note under an answer that is not whole', () => {
  const a = (over) => answerEnd({ role: 'assistant', content: 'text', ...over });
  assert.equal(a({}), null);
  assert.equal(a({ status: null }), null);
  assert.equal(a({ status: 'complete' }), null);
  for (const s of ['stopped', 'incomplete', 'error', 'generating']) assert.equal(a({ status: s }), s);
  assert.equal(a({ content: STOPPED_MARK }), 'stopped-before');           // also one stored before there was a status
  assert.equal(a({ status: 'error', isError: true }), null);              // the error itself is shown
  assert.equal(answerEnd({ role: 'user', status: 'stopped' }), null);
});

// ── the engine ──
function engine(routes) {
  const calls = [];
  const fetch = async (url, o) => {
    const name = url.replace('/api/v1/chat/', '');
    calls.push([name, JSON.parse(o.body)]);
    const r = routes[name](JSON.parse(o.body));
    return { ok: r.status === 200, status: r.status, json: async () => r.body };
  };
  return { calls, fetch };
}
const answer = (over = {}) => ({ requestIds: ['r1'], chatId: 7, text: 'some text', note: '', ...over });

test('stop names the question and returns the stored answer', async () => {
  const e = engine({ stop: () => ({ status: 200, body: { content: 'stored', chat_id: 7, question_id: 3 } }) });
  const r = await stopOnEngine(answer({ requestIds: ['r1', 'compare'] }), { fetch: e.fetch, headers: {} });
  assert.deepEqual(e.calls, [['stop', { request_id: 'r1' }], ['stop', { request_id: 'compare' }]]);
  assert.equal(r.content, 'stored');
});

test('an older engine gets the text the page has (never an empty one)', async () => {
  for (const [text, want] of [['some text', 'some text'], ['', STOPPED_MARK]]) {
    const e = engine({ stop: () => ({ status: 404 }), 'save-partial': () => ({ status: 200, body: {} }) });
    const r = await stopOnEngine(answer({ text }), { fetch: e.fetch, headers: {} });
    assert.deepEqual(e.calls[1], ['save-partial', { chat_id: 7, content: want }]);
    assert.equal(r.content, want);
  }
});

test('the note of a timeout stands behind the stored text, under its question', async () => {
  for (const [stored, want] of [['text', 'text\n\n*[late]*'], [STOPPED_MARK, '*[late]*']]) {
    const e = engine({ stop: () => ({ status: 200, body: { content: stored, chat_id: 7, question_id: 3 } }), 'save-partial': () => ({ status: 200, body: {} }) });
    const r = await stopOnEngine(answer({ note: '*[late]*' }), { fetch: e.fetch, headers: {} });
    assert.deepEqual(e.calls[1], ['save-partial', { chat_id: 7, question_id: 3, content: want }]);
    assert.equal(r.content, want);
  }
});

test('the engine is gone: no error, no endless wait', async () => {
  assert.equal(await stopOnEngine(answer(), { fetch: async () => { throw new TypeError('x'); }, headers: {} }), null);
  const hangs = (url, o) => new Promise((_, reject) => o.signal.addEventListener('abort', () => reject(new Error('limit'))));
  assert.equal(await stopOnEngine(answer(), { fetch: hangs, headers: {}, timeoutMs: 20 }), null);
});

// ── the app ──
test('the app writes answers by their turn, never into "the last message"', () => {
  assert.equal(app.match(/msgs\[msgs\.length - 1\] = /g), null);
  assert.doesNotMatch(app, /abortControllerRef/);
  const send = app.slice(app.indexOf('const handleSendMessage ='), app.indexOf('const handleStopGeneration ='));
  assert.match(send, /await answers\.settled\(answer\)/);
  assert.match(send, /request_id: answer\.turnId/);
  assert.match(send, /answers\.end\(answer\)/);
  const image = app.slice(app.indexOf('const handleImageQuestion ='), app.indexOf('const updateCompare ='));
  assert.match(image, /form\.append\('request_id', answer\.turnId\)/);
  assert.match(app.slice(app.indexOf('const handleTruncateChat ='), app.indexOf('const handleRegenerateMessage =')), /await answers\.settled\(place\(\)\)/);
});

test('a timed-out answer says the model was silent, not that the user stopped it (film test 21 Dec, all languages)', async () => {
  const { answerEnd, withTimeoutEnd, TIMEOUT_MARK } = await import('../src/utils/chatTurn.js');
  // the engine keeps it as a stopped answer: status 'stopped', the mark behind the text
  const stored = { role: 'assistant', status: 'stopped', content: `Part of the answer\n\n${TIMEOUT_MARK}` };
  assert.equal(answerEnd(stored), 'timeout');
  const shown = withTimeoutEnd(stored);
  assert.equal(shown.content, 'Part of the answer');
  assert.equal(shown.status, 'timeout');
  assert.equal(answerEnd(shown), 'timeout');
  assert.equal(withTimeoutEnd({ role: 'assistant', status: 'stopped', content: TIMEOUT_MARK }).content, '');
  // a real Stop stays "stopped"; other messages stay the same object
  const stopped = { role: 'assistant', status: 'stopped', content: 'Part' };
  assert.equal(answerEnd(stopped), 'stopped');
  assert.equal(withTimeoutEnd(stopped), stopped);
  const fs = await import('node:fs');
  for (const code of ['de', 'es', 'fr', 'it', 'pt', 'ru', 'hi', 'id', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(dict['This answer stopped because the AI model wrote nothing for three minutes. Please try again.'], code);
  }
});

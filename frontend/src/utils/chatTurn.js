// The answer being written in the chat: every question with its answer is a turn with an id of its own, so nothing of one
// answer is ever written into another, and a new question waits until a stopped answer is stored.
//
// MSI, 2.7.1-t1 (B16): the page wrote into "the last message", saved a stopped answer with text it had not read yet,
// and let the next question go while the first answer was still being stored.
// No imports: the tests run this file in Node.

// what the engine stores when an answer was stopped before its first word (services/answer_runs.py)
export const STOPPED_MARK = '*[Generation stopped]*';
// the engine answers a stop within 10 s at the latest; then the next question goes anyway
export const STOP_TIMEOUT_MS = 12000;

export function newTurnId() {
  const c = globalThis.crypto;
  if (c && c.randomUUID) return c.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

// The messages with the answer (or the upload line) of this turn changed; the same list when the turn is not in it (another chat is open).
// patch: the new values, or a function of the message that returns them.
export function patchTurn(messages, turnId, patch) {
  const k = messages.findIndex((m) => m.turnId === turnId && m.role !== 'user');
  if (k < 0) return messages;
  const next = [...messages];
  next[k] = { ...next[k], ...(typeof patch === 'function' ? patch(next[k]) : patch) };
  return next;
}

// The question of a turn, with the id the engine stored it under (X-Question-ID).
export const questionTurn = (turnId) => `q-${turnId}`;
export function withQuestionId(messages, turnId, id) {
  const k = messages.findIndex((m) => m.turnId === questionTurn(turnId));
  if (k < 0 || !id || messages[k].id === id) return messages;
  const next = [...messages];
  next[k] = { ...next[k], id };
  return next;
}

// Which messages the engine has: not the greeting, the lines of uploads, the notes of the page, a question that was
// never sent. Regenerate and "Save & Submit" counted those too, deleted too little, and the question was stored twice,
// the old answer stood in the prompt of the new one (S02, S03).
const isStored = (messages, k) => {
  const m = messages[k];
  if (m.role === 'system' || m.greeting || m.interrupted) return false;
  if (m.role === 'assistant') return !m.isError;
  return !(messages[k + 1] && messages[k + 1].unsent);
};
// What to delete from this message on: { from_message_id?, keep_count }, or null when the engine has none of it.
export function cutFrom(messages, index) {
  let keep = 0;
  for (let k = 0; k < index; k++) if (isStored(messages, k)) keep++;
  const first = messages.slice(index).findIndex((m, k) => isStored(messages, index + k));
  if (first < 0) return null;
  const id = messages[index + first].id;
  return id ? { from_message_id: id, keep_count: keep } : { keep_count: keep };
}

// What React knows a message by. A stored message's id and the place of a message that is not stored yet can be the
// same number: then the chat kept showing a message that was gone (an old question above a new chat).
export function messageKey(msg, index) {
  if (msg.turnId) return `turn-${msg.turnId}`;
  return msg.id ? `id-${msg.id}` : `at-${index}`;
}

// Why an answer is not whole, for the note under it: 'stopped', 'stopped-before' (before its first word), 'incomplete'
// (StarkLLM was closed, or the connection ended), 'error', 'generating' (another window), or null.
export function answerEnd(msg) {
  if (!msg || msg.role !== 'assistant' || msg.isError) return null;
  if ((msg.content || '').trim() === STOPPED_MARK) return 'stopped-before';
  return ['stopped', 'incomplete', 'error', 'generating'].includes(msg.status) ? msg.status : null;
}

// Asks the engine to stop an answer (all its requests: a comparison has a second one) and returns what is stored of it
// ({ content, chat_id, question_id, ... }), or null when the engine did not say. An engine without /chat/stop (before
// 2.7.1) gets the text the page has, as before.
export async function stopOnEngine(answer, { fetch: fetchImpl, headers, timeoutMs = STOP_TIMEOUT_MS }) {
  const post = (path, body) => {
    const limit = new AbortController();
    const timer = setTimeout(() => limit.abort(), timeoutMs);
    return fetchImpl(`/api/v1/chat/${path}`, {
      method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: limit.signal,
    }).finally(() => clearTimeout(timer));
  };
  const results = await Promise.all(answer.requestIds.map((id) => post('stop', { request_id: id })
    .then(async (res) => ({ status: res.status, body: res.ok ? await res.json() : null }), () => ({ status: 0, body: null }))));
  const first = results[0];
  if (first.status === 404 || first.status === 405) {
    if (!answer.chatId) return null;
    const content = answer.text.trim() ? answer.text : STOPPED_MARK;
    try { await post('save-partial', { chat_id: answer.chatId, content }); } catch { return null; }
    return { content, chat_id: answer.chatId };
  }
  let stored = first.body;
  if (stored && answer.note && answer.chatId && stored.question_id) {
    // why it ended ("Response timed out") stands behind the stored text
    const text = stored.content && stored.content !== STOPPED_MARK ? stored.content : '';
    const content = text ? `${text}\n\n${answer.note}` : answer.note;
    try { await post('save-partial', { chat_id: answer.chatId, question_id: stored.question_id, content }); } catch { /* the text itself is stored */ }
    stored = { ...stored, content };
  }
  return stored;
}

// The one answer being written, and the stopped one that is still being stored.
//   stop(answer): stopOnEngine above, with the page's fetch; onStopped(answer, stored): show what is stored
export function createAnswers({ stop, onStopped }) {
  let current = null;
  let pending = null;
  return {
    current: () => current,
    begin({ turnId = newTurnId(), chatId = null } = {}) {
      const answer = { turnId, requestIds: [turnId], chatId, text: '', note: '', stopped: false, controller: new AbortController() };
      current = answer;
      return answer;
    },
    // true when this answer was still the current one (the caller may show that nothing is being written any more)
    end(answer) {
      if (current !== answer) return false;
      current = null;
      return true;
    },
    // Stops the current answer; the promise ends when it is stored (it never fails). null: nothing to stop.
    stop(note = '') {
      const answer = current;
      if (!answer) return null;
      current = null;
      answer.stopped = true;
      answer.note = note;
      const before = pending;
      const done = (async () => {
        let stored = null;
        try { stored = await stop(answer); } catch { stored = null; }
        if (before) await before;
        onStopped(answer, stored);
        return stored;
      })();
      pending = done;
      done.then(() => { if (pending === done) pending = null; });
      answer.controller.abort();
      return done;
    },
    // a new question waits for this: the stopped answers are stored
    settled: () => pending || Promise.resolve(),
  };
}

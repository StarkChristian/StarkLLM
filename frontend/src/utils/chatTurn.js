// The answer being written in the chat: every question with its answer is a turn with an id of its own, so nothing of one
// answer is ever written into another, and a new question waits until a stopped answer is stored.
//
// MSI, 2.7.1-t1 (B16): the page wrote into "the last message", saved a stopped answer with text it had not read yet,
// and let the next question go while the first answer was still being stored.
// No imports: the tests run this file in Node.

// what the engine stores when an answer was stopped before its first word (services/answer_runs.py)
export const STOPPED_MARK = '*[Generation stopped]*';
// what stands behind an answer the page gave up on after 180 seconds without a word (App.jsx); the engine keeps it as
// a stopped answer, but nobody pressed Stop: the note says the model was silent, not "You stopped this answer"
export const TIMEOUT_MARK = '*[Response timed out]*';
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
// The messages without this turn: its question never came to the engine and is in the message box again.
export function withoutTurn(messages, turnId) {
  return messages.filter((m) => m.turnId !== turnId && m.turnId !== questionTurn(turnId));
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
  const keep = storedCount(messages, index);
  const first = messages.slice(index).findIndex((m, k) => isStored(messages, index + k));
  if (first < 0) return null;
  const id = messages[index + first].id;
  return id ? { from_message_id: id, keep_count: keep } : { keep_count: keep };
}

// How many of the first `end` messages the engine has.
export function storedCount(messages, end) {
  let n = 0;
  for (let k = 0; k < Math.min(end, messages.length); k++) if (isStored(messages, k)) n++;
  return n;
}

// What React knows a message by. A stored message's id and the place of a message that is not stored yet can be the
// same number: then the chat kept showing a message that was gone (an old question above a new chat).
export function messageKey(msg, index) {
  if (msg.turnId) return `turn-${msg.turnId}`;
  return msg.id ? `id-${msg.id}` : `at-${index}`;
}

// Why an answer is not whole, for the note under it: 'stopped' (the user pressed Stop), 'stopped-before' (before its
// first word), 'timeout' (the model wrote nothing for 180 seconds), 'incomplete'
// (StarkLLM was closed, or the connection ended), 'error', 'generating' (another window), or null.
export function answerEnd(msg) {
  if (!msg || msg.role !== 'assistant' || msg.isError) return null;
  if (msg.tooSlow || msg.status === 'slow') return null; // the page ended it as too slow, and the answer says so itself (utils/slowAnswer.js)
  if ((msg.content || '').trim() === STOPPED_MARK) return 'stopped-before';
  if ((msg.content || '').trimEnd().endsWith(TIMEOUT_MARK)) return 'timeout';
  return ['stopped', 'incomplete', 'error', 'generating', 'timeout'].includes(msg.status) ? msg.status : null;
}

// An answer that timed out, as the chat shows it: without the English mark, with the status 'timeout' (its note says
// why it ended, in the language of the answer). Every other message stays the same object.
export function withTimeoutEnd(msg) {
  if (!msg || msg.role !== 'assistant' || msg.isError) return msg;
  const content = String(msg.content || '').trimEnd();
  if (!content.endsWith(TIMEOUT_MARK)) return msg;
  return { ...msg, content: content.slice(0, -TIMEOUT_MARK.length).trimEnd(), status: 'timeout' };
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
    // tooSlow: stored as "slow", so that a reload does not call it "You stopped this answer." (utils/slowAnswer.js)
    try { await post('save-partial', { chat_id: answer.chatId, question_id: stored.question_id, content, ...(answer.tooSlow ? { reason: 'slow' } : {}) }); } catch { /* the text itself is stored */ }
    stored = { ...stored, content };
  }
  return stored;
}

// The answers being written, each in its own chat: going to another chat leaves them running (S04: opening a new chat
// killed the answer without a hint). A new question of a chat waits until a stopped answer of that chat is stored.
//   stop(answer): stopOnEngine above, with the page's fetch; onStopped(answer, stored): show what is stored;
//   onChange(): an answer began or ended; onEnd(answer): it ended by itself, not by Stop
// A place is what the page shows: { chatId, view }; view is a number that changes with every chat that is opened. An
// answer in a chat that is not created yet belongs to the view it was asked in.
export function createAnswers({ stop, onStopped, onChange = () => {}, onEnd = () => {} }) {
  const running = new Map();   // turnId -> answer
  const storing = new Map();   // answer -> promise: stopped, not stored yet
  const at = (answer, place) => (answer.chatId != null ? String(answer.chatId) === String(place.chatId) : answer.view === place.view);
  const settled = (place) => Promise.all([...storing].filter(([a]) => at(a, place)).map(([, done]) => done)).then(() => {});
  return {
    begin({ turnId = newTurnId(), chatId = null, view = 0 } = {}) {
      const answer = { turnId, requestIds: [turnId], chatId, view, text: '', note: '', fields: {}, stopped: false, startedAt: Date.now(), controller: new AbortController() };
      running.set(turnId, answer);
      onChange();
      return answer;
    },
    end(answer) {
      if (running.get(answer.turnId) !== answer) return false;
      running.delete(answer.turnId);
      onChange();
      onEnd(answer);
      return true;
    },
    // the answer that is being written where the page is, or null
    here: (place) => [...running.values()].find((a) => at(a, place)) || null,
    all: () => [...running.values()],
    // Stops this answer; the promise ends when it is stored (it never fails). null: it is not running.
    stop(answer, note = '') {
      if (!answer || running.get(answer.turnId) !== answer) return null;
      running.delete(answer.turnId);
      answer.stopped = true;
      answer.note = note;
      const before = settled(answer);
      const done = (async () => {
        let stored = null;
        try { stored = await stop(answer); } catch { stored = null; }
        await before;
        onStopped(answer, stored);
        return stored;
      })();
      storing.set(answer, done);
      done.then(() => storing.delete(answer));
      answer.controller.abort();
      onChange();
      return done;
    },
    // a new question of this place waits for this: its stopped answers are stored
    settled,
  };
}

// A chat that is read while its answer is being written: the part the engine has stored becomes the live answer again.
export function withRunningAnswer(messages, answer) {
  if (!answer) return messages;
  const live = { ...answer.fields, role: 'assistant', content: answer.text, turnId: answer.turnId };
  const q = messages.findIndex((m) => m.role === 'user' && answer.questionId && m.id === answer.questionId);
  if (q < 0) return messages;
  const next = [...messages];
  next[q] = { ...next[q], turnId: questionTurn(answer.turnId) };
  const part = next[q + 1];
  if (part && part.role === 'assistant' && (part.question_id === answer.questionId || part.status === 'generating' || part.interrupted)) {
    next[q + 1] = { ...live, id: part.interrupted ? undefined : part.id, timestamp: part.timestamp };
  } else {
    next.splice(q + 1, 0, live);
  }
  return next;
}

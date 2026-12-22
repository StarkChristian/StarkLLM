// A question that could not be sent, or whose answer broke off (MSI, 2.7.1-t1, C02: "Error: Failed to fetch"). The
// words are chosen by the app (App.jsx); here only which case it is. No imports: the tests run this file in Node.

// 'unreachable': the engine did not answer at all. 'busy': it is starting or restarting. 'failed': it answered with an
// error. 'cut': the answer had begun when the connection ended.
export function sendProblem(err, textSoFar = '') {
  if ((textSoFar || '').trim()) return 'cut';
  const status = err && err.status;
  if (!status) return 'unreachable';
  return status === 502 || status === 503 || status === 504 ? 'busy' : 'failed';
}

// The questions that never reached the engine, per chat, so they are still there after a look at another chat. Only in
// the memory of this page: the text of a question is not written to disk outside the (protected) database.
export function createUnsent() {
  const kept = new Map();
  const key = (chatId, workspaceId) => (chatId ? `chat-${chatId}` : `ws-${workspaceId}`);
  return {
    keep: (chatId, workspaceId, text) => { kept.set(key(chatId, workspaceId), text); },
    get: (chatId, workspaceId) => kept.get(key(chatId, workspaceId)) || '',
    drop: (chatId, workspaceId) => { kept.delete(key(chatId, workspaceId)); },
    clear: () => kept.clear(),
  };
}

// The chat without the failed question at its end (it is asked again and shown again), else the same list.
export function withoutUnsent(messages, text) {
  const n = messages.length;
  const [q, a] = [messages[n - 2], messages[n - 1]];
  return a && a.unsent && a.failedText === text && q && q.role === 'user' ? messages.slice(0, n - 2) : messages;
}

// The question and its note again, when its chat is opened.
export function withUnsent(messages, text, note) {
  if (!text) return messages;
  return [...messages.filter((m) => !m.greeting), { role: 'user', content: text }, { role: 'assistant', content: note, isError: true, failedText: text, unsent: true }];
}

// The chat list of the open window, kept current: a chat started on the phone (or in another window) appeared only after
// a reload, because the list was read at start, on a search and after the window's own actions (Android and Mac test,
// 26 Dec 2026, A2). It is read again every CHAT_LIST_MS, like the documents, while the window is visible. Pure, node
// tests it (tests/chatListPoll.test.mjs).

export const CHAT_LIST_MS = 20000;

/** The list to keep: the one shown when nothing changed (no new drawing every 20 s), else the new one. */
export function keepIfSame(shown, read) {
  if (!Array.isArray(read)) return shown;
  if (!Array.isArray(shown) || shown.length !== read.length) return read;
  const key = (c) => JSON.stringify(c, Object.keys(c || {}).sort());
  return shown.every((c, i) => key(c) === key(read[i])) ? shown : read;
}

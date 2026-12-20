// Which answers are worth a notice of the computer ("Your answer is ready", desktop/answer-notice.js): those that took
// long and ended well. The desktop app adds the last condition, that its window is not in front, and makes the text;
// from here it gets only the numbers of the workspace and the chat. Off: Settings › Chat, kept on this computer.
// No imports: the tests run this file in Node.
export const LONG_MS = 10000;
const KEY = 'starkllm_answer_notice';

export const noticeBridge = (win = globalThis.window) => (win && win.starkllmDesktop && win.starkllmDesktop.answers) || null;

export function noticeOn(storage = globalThis.localStorage) {
  try { return storage.getItem(KEY) !== 'off'; } catch { return true; }
}

export function setNoticeOn(on, storage = globalThis.localStorage) {
  try { if (on) storage.removeItem(KEY); else storage.setItem(KEY, 'off'); } catch { /* private window */ }
}

// The chat to tell about, or null. answer: from createAnswers (chatTurn.js); failed: it ended with an error.
export function noticeFor(answer, now = Date.now()) {
  if (!answer || answer.stopped || answer.failed || !answer.chatId || !answer.workspaceId || !answer.text.trim()) return null;
  if (!(now - answer.startedAt >= LONG_MS)) return null;
  return { workspaceId: answer.workspaceId, chatId: answer.chatId };
}

export function tellReady(answer, { bridge = noticeBridge(), on = noticeOn(), now = Date.now() } = {}) {
  const place = bridge && on ? noticeFor(answer, now) : null;
  if (place) bridge.ready(place);
  return Boolean(place);
}

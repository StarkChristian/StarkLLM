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

// macOS asks the user for permission when the first notice is sent, and does not show that notice. So on a Mac nothing
// is sent before the user was asked here: above the message box, once, after the first answer that took ASK_MS. Only
// "Yes" lets macOS ask. Not at the first start: there is nothing yet that a notice would be good for.
export const ASK_MS = 20000;
const ASKED = 'starkllm_answer_notice_asked'; // 'yes' or 'no', the user's answer; 'yes': macOS has asked too
const onMac = () => /Mac/.test(globalThis.navigator?.platform || '');

export function noticeAsked(storage = globalThis.localStorage) {
  try { return storage.getItem(ASKED) !== null; } catch { return true; } // no storage: it would be asked after every answer
}

let question = null; // the chat whose answer took long, while the question is open
const listeners = new Set();
export const noticeQuestion = {
  get: () => question,
  subscribe: (listener) => { listeners.add(listener); return () => listeners.delete(listener); },
  set: (place) => { question = place; listeners.forEach((l) => l()); },
};

// The user wants to be told something (an answer, the weekly backup): macOS asks for its permission, once
export function allowNotices({ bridge = noticeBridge(), storage = globalThis.localStorage, mac = onMac() } = {}) {
  if (!mac) return;
  try {
    if (storage.getItem(ASKED) === 'yes') return;
    storage.setItem(ASKED, 'yes');
  } catch { /* private window */ }
  noticeQuestion.set(null);
  bridge?.allow?.();
}

// The user's answer, here or with the switch in Settings
export function answerNotice(yes, { bridge = noticeBridge(), storage = globalThis.localStorage, mac = onMac() } = {}) {
  setNoticeOn(yes, storage);
  noticeQuestion.set(null);
  if (yes) allowNotices({ bridge, storage, mac });
  else try { if (!noticeAsked(storage)) storage.setItem(ASKED, 'no'); } catch { /* private window */ }
}

export function tellReady(answer, { bridge = noticeBridge(), on = noticeOn(), now = Date.now(), mac = onMac(), asked = noticeAsked() } = {}) {
  const place = bridge && on ? noticeFor(answer, now) : null;
  if (place && mac && !asked) {
    if (now - answer.startedAt >= ASK_MS) noticeQuestion.set(place);
    return false;
  }
  if (place) bridge.ready(place);
  return Boolean(place);
}

// "Rewind to here" and "New chat from here" (engine: services/chat_rewind.py), without React: what leaves the chat,
// what goes back into the message box, what is copied, and when "Undo" is still offered.
// No imports of the app: the tests run this file in Node.
import { cutFrom, storedCount } from './chatTurn.js';

// The first message that leaves the chat. A question goes with what follows, and its text comes back into the message
// box to be changed; after an answer only what follows it goes.
export function rewindStart(messages, index) {
  const m = messages[index];
  return m && m.role === 'user' ? index : index + 1;
}

// What the engine is asked to move: { from_message_id?, keep_count }, or null when it has none of what leaves.
export function rewindCut(messages, index) {
  return cutFrom(messages, rewindStart(messages, index));
}

// The question as the user wrote it, for the message box: without the note of an image that is not kept.
export function questionText(msg) {
  if (!msg || msg.role !== 'user') return '';
  return String(msg.content || '').replace(/\n\n\u{1F5BC} [^\n]+$/u, '');
}

export const hadImage = (msg) => Boolean(msg && msg.role === 'user' && (msg.imageFile || /\n\n\u{1F5BC} [^\n]+$/u.test(msg.content || '')));

// What the new chat copies: up to this message by its id, or by the count of stored messages (an answer just
// written has no id on the page yet); null when the engine has nothing up to here.
export function forkBody(messages, index) {
  const m = messages[index];
  if (!m) return null;
  if (m.id && m.role !== 'system') return { message_id: m.id };
  const n = storedCount(messages, index + 1);
  return n > 0 ? { keep_count: n } : null;
}

// Whether the engine offers both at all: /api/v1/version says so (STARKLLM_CHAT_REWIND). Until the answer is in, and
// with an engine that does not say it, the menu is not shown: a menu that only answers with an error helps nobody.
export const rewindOffered = (version) => Boolean(version && version.chat_rewind === true);

// Whether the menu is offered for a message: a question or a whole answer, while no answer is being written.
export function canBranchAt(messages, index, isGenerating) {
  const m = messages[index];
  return Boolean(m && !isGenerating && (m.role === 'user' || m.role === 'assistant') && !m.isError && !m.greeting
    && !m.interrupted && String(m.content || '').length > 0);
}

// The last rewind of this chat can still be undone while nothing new was asked in it (the engine checks it too).
export function undoableRewind(last, chatId, messages) {
  if (!last || chatId == null || last.chatId !== chatId) return null;
  return (messages || []).slice(last.length).every((m) => m.role === 'system') ? last : null;
}

// Which text tells why "Undo" did not work: 'changed' (the chat went on) or 'gone' (the part is no longer in the trash).
export function undoProblem(status, data) {
  const code = data && data.detail && data.detail.code;
  if (status === 409 || code === 'chat_changed') return 'changed';
  if (status === 404 || code === 'gone') return 'gone';
  return 'failed';
}

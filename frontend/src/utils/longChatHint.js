// Lucy suggests a new chat with a summary when a chat gets long (components/LongChatHint.jsx). The engine says when a
// chat is long (GET /chat/{id}/context "long": it has a summary and older messages no longer fit word for word,
// services/long_chat.py). The offer comes at most once per chat, never while an answer is written or a summary is made;
// the chats it was shown in are kept on this PC only.

export const SEEN_KEY = 'starkllm_long_chat_hint_seen';
export const MAX_SEEN = 300;

export function seenChats(storage = globalThis.localStorage) {
  try {
    const list = JSON.parse(storage.getItem(SEEN_KEY) || '[]');
    return Array.isArray(list) ? list.filter((id) => Number.isInteger(id)) : [];
  } catch {
    return [];
  }
}

export function markSeen(chatId, storage = globalThis.localStorage) {
  if (!Number.isInteger(chatId)) return;
  const list = seenChats(storage).filter((id) => id !== chatId);
  list.push(chatId);
  try { storage.setItem(SEEN_KEY, JSON.stringify(list.slice(-MAX_SEEN))); } catch { /* private window: shown again next time */ }
}

// ctx: GET /chat/{id}/context of this chat (null while not loaded, or of another chat while it loads)
export function offerNewChat(ctx, { chatId, generating, seen }) {
  return Boolean(Number.isInteger(chatId) && ctx && ctx.long === true && String(ctx.summary || '').trim()
    && !ctx.running && !generating && !(seen || []).includes(chatId));
}

// a chat started from the summary of another one: {id, title} of that chat (null when it was deleted), or null
export function continuedFrom(ctx) {
  if (!ctx || ctx.upto_message_id !== 0 || !String(ctx.summary || '').trim()) return null;
  const from = ctx.continued_from;
  return { from: from && Number.isInteger(from.id) ? { id: from.id, title: String(from.title || '') } : null };
}

// What was typed and not sent, per chat (and for a chat that has no number yet): it is still there after a look at
// Settings or at another chat. Only in the memory of this window: nothing is written to the disk, so protection at rest
// and "delete" have nothing to look after. Cleared by sending, signing out and another account (hooks/useDraft.js).
// No imports: the tests run this file in Node.

export const draftKey = (workspaceId, chatId) => (chatId != null ? `chat-${chatId}` : `new-${workspaceId ?? 0}`);

const EMPTY = Object.freeze({ text: '', image: null });

// image: { file, url } with a preview url, given back to the browser (release) when the image goes
export function createDrafts({ release = (url) => URL.revokeObjectURL(url) } = {}) {
  const kept = new Map();
  const listeners = new Set();
  const changed = () => listeners.forEach((l) => l());
  const get = (key) => kept.get(key) || EMPTY;
  const put = (key, next) => {
    const before = get(key);
    if (before.image && before.image !== next.image) release(before.image.url);
    if (next.text || next.image) kept.set(key, next); else kept.delete(key);
    changed();
  };
  return {
    get,
    // text: the new text, or a function of the text before
    setText: (key, text) => { const d = get(key); put(key, { ...d, text: typeof text === 'function' ? text(d.text) : text }); },
    setImage: (key, image) => put(key, { ...get(key), image }),
    forget: (key) => { if (kept.has(key)) put(key, EMPTY); },
    clear: () => [...kept.keys()].forEach((key) => put(key, EMPTY)),
    // the new chat got its number: what is typed stays in its box
    move: (from, to) => {
      if (!kept.has(from) || kept.has(to)) return;
      kept.set(to, kept.get(from));
      kept.delete(from);
      changed();
    },
    subscribe: (listener) => { listeners.add(listener); return () => listeners.delete(listener); },
  };
}

export const drafts = createDrafts();

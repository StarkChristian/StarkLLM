// What was typed and not sent, per chat (and for a chat that has no number yet): it is still there after a look at
// Settings or at another chat. Only in the memory of this window: nothing is written to the disk, so protection at rest
// and "delete" have nothing to look after. Cleared by sending, signing out and another account (hooks/useDraft.js).
// No imports: the tests run this file in Node.

export const draftKey = (workspaceId, chatId) => (chatId != null ? `chat-${chatId}` : `new-${workspaceId ?? 0}`);

// the next picture of the page, or 60 ms when the window is not drawn (covered, minimised)
function soon(fn) {
  let done = false;
  const once = () => { if (!done) { done = true; fn(); } };
  requestAnimationFrame(once);
  setTimeout(once, 60);
}

const EMPTY = Object.freeze({ text: '', image: null });

// image: { file, url } with a preview url, given back to the browser (release) when the image goes
export function createDrafts({ release = (url) => URL.revokeObjectURL(url), later = soon } = {}) {
  const kept = new Map();
  const listeners = new Set();
  const changed = () => listeners.forEach((l) => l());
  let telling = false;
  const get = (key) => kept.get(key) || EMPTY;
  const put = (key, next, tell = changed) => {
    const before = get(key);
    if (before.image && before.image !== next.image) release(before.image.url);
    if (next.text || next.image) kept.set(key, next); else kept.delete(key);
    tell();
  };
  return {
    get,
    // text: the new text, or a function of the text before
    setText: (key, text) => { const d = get(key); put(key, { ...d, text: typeof text === 'function' ? text(d.text) : text }); },
    // typed by the user: kept at once, the page hears of it once per picture. A text expander, dictation or a tool that
    // types has no pause between two keys; a page drawn anew for each of them lost letters (React gives up after 50
    // updates in a row while another one waits).
    typeText: (key, text) => put(key, { ...get(key), text }, () => {
      if (telling) return;
      telling = true;
      later(() => { telling = false; changed(); });
    }),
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

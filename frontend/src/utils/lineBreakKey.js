// Keys of every text field of the app, in one place (main.jsx installs it before the pages see a key):
// - Ctrl+Enter (on a Mac also Cmd+Enter) starts a new line in a field with several lines, like Shift+Enter; it never
//   sends. Enter alone does what it did.
// - While a word is being chosen (Japanese, Chinese, Korean input), the keys belong to that choice: Enter took the word
//   and sent the half-written message at the same time, the arrow keys moved the list behind it.
// No imports: the tests run this file in Node.

// 229 is the key code browsers give a key that the input method has taken
export const isChoosingWord = (e) => Boolean(e.isComposing || e.keyCode === 229);

export const isLineBreakKey = (e) => e.key === 'Enter' && Boolean(e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey;

export function handleKey(e, doc = globalThis.document) {
  if (isChoosingWord(e)) { e.stopImmediatePropagation(); return; } // the browser still gets it
  const field = e.target;
  if (!isLineBreakKey(e) || !field || field.tagName !== 'TEXTAREA') return;
  e.preventDefault();
  e.stopImmediatePropagation();
  // as if typed: at the cursor, over a selection, with undo, and the page hears of it ('input')
  if (!field.readOnly && !field.disabled) doc.execCommand('insertText', false, '\n');
}

export function installLineBreakKey(win = globalThis.window) {
  win.addEventListener('keydown', (e) => handleKey(e, win.document), true);
}

// A chat title that fits its row in the chat list (Sidebar.jsx, ChatTitle): as many whole words as fit, then "…".
// The CSS ellipsis cuts where the box ends, in the middle of a word (rc3: two Persian titles ended in half a word).
// Words are split at spaces only: a Persian word with a zero-width non-joiner (a half-space) stays one word.
// No imports: the tests run this file in Node.

const TRAILING = /[\s,.;:\-\u060c\u061b]+$/u; // what a cut title must not end with before its "…" (also Arabic , and ;)

// text: the full title; width: the free width in pixels; measure(s): the width of s in the title's font.
// A title that fits is returned as it is. A first word that alone does not fit is returned whole: the CSS ellipsis then
// cuts it, the only case where a word must be cut.
export function fitWords(text, width, measure, ellipsis = '…') {
  const full = String(text || '');
  if (!(width > 0) || measure(full) <= width) return full;
  const words = full.replace(/…$/u, '').trim().split(/\s+/u);
  const cut = (n) => words.slice(0, n).join(' ').replace(TRAILING, '') + ellipsis;
  // the most words that fit (the width grows with the words: a binary search)
  let lo = 0;
  let hi = words.length - 1;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (measure(cut(mid)) <= width) lo = mid; else hi = mid - 1;
  }
  return lo > 0 ? cut(lo) : full;
}

// measure(s) for an element's font, with one shared canvas (the font of the row, so Persian letters are measured
// joined, as they are drawn)
let canvas = null;
export function textMeasure(el) {
  const cs = getComputedStyle(el);
  canvas = canvas || document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  const font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  return (s) => { ctx.font = font; return ctx.measureText(s).width; };
}

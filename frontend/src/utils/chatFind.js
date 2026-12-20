// Finding words in the open chat (components/ChatFind.jsx): how two pieces of text are compared in every script, and
// which text of the page counts. Arabic and Persian are written as \u escapes (scripts/check-languages.py).
// No imports: the tests run this file in Node.

// Letters that people type in more than one way: Persian and Arabic keyboards have their own yeh and kaf, teh marbuta
// is often typed as heh, Turkish has an i without a dot, German ss for the sharp s; typographic quotes and dashes.
const SAME = {
  '\u0649': '\u06cc', '\u064a': '\u06cc', '\u0643': '\u06a9', '\u0629': '\u0647', '\u0671': '\u0627',
  '\u066b': '.', '\u066c': ',', '\u060c': ',', '\u061f': '?', '\u061b': ';',
  '\u0131': 'i', '\u00df': 'ss',
  '\u2018': "'", '\u2019': "'", '\u201a': "'", '\u2032': "'", '\u201c': '"', '\u201d': '"', '\u201e': '"', '\u00ab': '"', '\u00bb': '"',
  '\u2010': '-', '\u2011': '-', '\u2012': '-', '\u2013': '-', '\u2014': '-', '\u2212': '-',
};
// accents of Latin letters, vowel signs of Arabic and the long stroke between its letters, and characters without a
// shape (direction marks, the joiner inside Persian words): whoever searches does not type them
const UNTYPED = /[\u0300-\u036f\u0640\u064b-\u065f\u0670\u06d6-\u06ed\u00ad]|\p{Cf}/u;

const digit = (c) => {
  const n = c.codePointAt(0);
  if (n >= 0x660 && n <= 0x669) return String(n - 0x660);
  return n >= 0x6f0 && n <= 0x6f9 ? String(n - 0x6f0) : c;
};

// a letter and its accent as two characters; Japanese and Korean letters stay whole, there the mark makes another sound
const apart = (text) => [...text.normalize('NFKC')].map((c) => (/[\u3040-\u30ff\uac00-\ud7af]/.test(c) ? c : c.normalize('NFKD'))).join('');

// BREAK stands between two paragraphs: no match goes over it.
export const BREAK = '\u0001';

// The text as it is compared, and for each of its characters the place it comes from: { text, at }.
export function fold(source) {
  let text = '';
  const at = [];
  let i = 0;
  for (const char of source) {
    if (/\s/.test(char)) {
      if (text && !text.endsWith(' ')) { text += ' '; at.push(i); }
    } else {
      for (const part of apart(apart(char).toLowerCase())) {
        if (UNTYPED.test(part)) continue;
        const same = SAME[part] || digit(part);
        text += same;
        for (let k = 0; k < same.length; k++) at.push(i);
      }
    }
    i += char.length;
  }
  return { text, at };
}

// Every place of the words in the text: [start, end) in the source, from first to last, none over another.
export function matches(source, query) {
  const want = fold(query).text.trim();
  if (!want) return [];
  const { text, at } = fold(source);
  const found = [];
  for (let k = text.indexOf(want); k >= 0; k = text.indexOf(want, k + want.length)) {
    const last = at[k + want.length - 1];
    found.push([at[k], last + (source.codePointAt(last) > 0xffff ? 2 : 1)]);
  }
  return found;
}

// what is on the page but not part of the conversation: buttons, pictures, times, words only for screen readers
const NOT_TEXT = 'button, textarea, input, select, svg, .sr-only, [aria-hidden="true"], [data-find-skip], .code-block-header';
const BLOCK = 'p, li, td, th, h1, h2, h3, h4, h5, h6, pre, blockquote, summary, div, bdi[style]';

// The words in this part of the conversation: { text, nodes: [{ node, start }] }
export function conversationText(box, doc = globalThis.document) {
  const nodes = [];
  let text = '';
  let block = null;
  const walker = doc.createTreeWalker(box, 5 /* elements and text */, {
    acceptNode: (n) => (n.nodeType === 1 && n.matches(NOT_TEXT) ? 2 /* with everything in it */ : 1),
  });
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.nodeType === 1) { if (n.tagName === 'BR') text += ' '; continue; }
    const here = n.parentElement.closest(BLOCK);
    if (here !== block) { text += BREAK; block = here; }
    nodes.push({ node: n, start: text.length });
    text += n.data;
  }
  return { text, nodes };
}

// The places of the words as ranges of the page, in the order of the conversation. seen (a WeakMap) keeps what was
// found in each message: while an answer grows only that answer is compared again.
export function findInConversation(box, query, seen = new WeakMap(), doc = globalThis.document) {
  return [...box.querySelectorAll('[data-message-key]')].flatMap((message) => {
    const { text, nodes } = conversationText(message, doc);
    const had = seen.get(message);
    if (had && had.query === query && had.text === text && had.ranges.every((r) => r.startContainer.isConnected && !r.collapsed)) return had.ranges;
    const ranges = rangesIn(text, nodes, query, doc);
    seen.set(message, { query, text, ranges });
    return ranges;
  });
}

function rangesIn(text, nodes, query, doc) {
  const nodeAt = (place) => {
    let lo = 0, hi = nodes.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (nodes[mid].start <= place) lo = mid; else hi = mid - 1; }
    return nodes[lo];
  };
  return matches(text, query).map(([from, to]) => {
    const a = nodeAt(from), b = nodeAt(to - 1);
    const range = doc.createRange();
    range.setStart(a.node, from - a.start);
    range.setEnd(b.node, Math.min(b.node.data.length, to - b.start));
    return range;
  });
}

// The hit to begin with: the first one from the top edge of the view on, else the last one above it. tops: their places.
export function firstHit(tops, viewTop) {
  const k = tops.findIndex((top) => top >= viewTop);
  return k >= 0 ? k : tops.length - 1;
}

// Ctrl+F, on a Mac the command key; also where the F key writes another script (Persian, Arabic)
export const isFindKey = (e) => Boolean((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey
  && (e.key === 'f' || e.key === 'F' || (e.code === 'KeyF' && !/^[a-z]$/i.test(e.key))));

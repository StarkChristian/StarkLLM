// The dots at the side of the chat (#711): one per question of the open chat, to find an earlier question and go there.
// Here is what they show and where, without React and without the page, so that it can be tested. The component is
// components/ChatDots.jsx. Samples and the reasons: design/chat-dots-2026 (branch design/chat-dots).
import { messageKey, STOPPED_MARK } from './chatTurn.js';
import { toolResultOf } from './toolResult.js';
import { spokenText } from './announce.js';

/** fewer questions need no dots */
export const MIN_QUESTIONS = 3;
/** the height of the button of a dot (WCAG 2.5.8: at least 24 px), however small the dot is */
export const DOT_STEP = 24;
/** the free space beside the text the dots need; with less they fold into one button */
export const MIN_SPACE = 56;

// Whether a question is a tool result StarkLLM wrote itself. While an answer streams in, the list of messages is new
// for every word, but the messages before it are the same objects: each is looked at once.
const own = new WeakMap();
function isOwnQuestion(msg, before, headings) {
  if (msg.role !== 'user') return false;
  const known = own.get(msg);
  if (known && known.before === before) return known.value;
  const value = !toolResultOf(msg, before, headings);
  own.set(msg, { before, value });
  return value;
}

const sameItem = (a, b) => a.key === b.key && a.index === b.index && a.id === b.id && a.answer === b.answer && a.answerId === b.answerId;

/**
 * The questions of a chat: [{ key, index, id, answer, answerId }]; index and answer are places in messages (answer -1:
 * none yet). before: the last result; it is returned itself when nothing changed, so React has nothing to draw again
 * while an answer streams in.
 */
export function questionsOf(messages, headings, before = []) {
  const items = [];
  for (let i = 0; i < messages.length; i++) {
    const msg = messages[i];
    if (isOwnQuestion(msg, messages[i - 1], headings)) {
      items.push({ key: messageKey(msg, i), index: i, id: msg.id || null, answer: -1, answerId: null });
    } else if (msg.role === 'assistant' && items.length) {
      // the last one counts: after a tool call the real answer comes with the next message
      const item = items[items.length - 1];
      item.answer = i;
      item.answerId = msg.id || null;
    }
  }
  return items.length === before.length && items.every((item, k) => sameItem(item, before[k])) ? before : items;
}

// The end of a shortened text: at a space, when there is one near it. Japanese and Chinese have none, and a space far
// before the end would leave nearly nothing.
const NEAR = 30;
function shorten(text, max) {
  const cut = [...text.slice(0, max + 1)].slice(0, -1).join('');   // not through the middle of a character of two parts
  const space = cut.search(/\s+\S*$/);
  return `${space >= cut.length - NEAR ? cut.slice(0, space) : cut} \u2026`;
}

// The text of a preview is plain text: marks of Markdown are taken out, and React writes it as text, never as HTML.
const texts = new WeakMap();
export function previewText(msg, max = 220) {
  if (!msg || msg.role === 'system') return '';
  const content = String(msg.content || '');
  const known = texts.get(msg);
  if (known && known.content === content && known.max === max) return known.text;
  let text = '';
  if (content.trim() && content.trim() !== STOPPED_MARK) {
    const start = content.slice(0, max * 12);               // a long answer is not read to its end for two lines
    text = msg.role === 'user' ? start.replace(/\s+/g, ' ').trim() : spokenText(start, max);
    if (text.length > max + 2) text = shorten(text, max);
  }
  texts.set(msg, { content, max, text });
  return text;
}

/** whether the question or its answer is pinned; pins: the set of the pinned message ids */
export const isPinnedQuestion = (item, pins) => Boolean((item.id && pins.has(item.id)) || (item.answerId && pins.has(item.answerId)));

/** how many dots fit into a height; more than fit: the two rows of the arrows are taken off */
export function dotsThatFit(height, total) {
  const all = Math.max(1, Math.floor(height / DOT_STEP));
  return total <= all ? total : Math.max(1, all - 2);
}

export const keepFirst = (first, fit, total) => Math.max(0, Math.min(first, total - fit));

/** the first dot that is drawn, so that index is in the middle */
export const firstAround = (index, fit, total) => keepFirst(Math.round(index + 0.5 - fit / 2), fit, total);

/** the first dot that is drawn, moved only as far as needed to show index */
export function firstShowing(first, index, fit, total) {
  if (index < first) return keepFirst(index, fit, total);
  if (index >= first + fit) return keepFirst(index - fit + 1, fit, total);
  return keepFirst(first, fit, total);
}

/**
 * The size of a dot (1: at rest). hot: the dot that is pointed at (-1: none); at: the pointer, between the dots;
 * wave: whether the neighbours swell too (not with reduced motion); the last dots at an end are smaller when more
 * follow behind it.
 */
export function dotScale({ index, hot, at = hot, current, pinned, wave, first, fit, total }) {
  let s = 1;
  if (hot >= 0) {
    if (wave) s = 1 + 1.6 * Math.exp(-((index - at) ** 2) / 3);
    if (index === hot) return Math.max(s, 2.4);
    if (pinned) s = Math.min(s, 1.5);                       // its ring needs room
  }
  if (current) return Math.max(s, 1.6);
  const above = first > 0 ? index - first : Infinity;
  const below = first + fit < total ? first + fit - 1 - index : Infinity;
  const end = Math.min(above, below);
  return s * (end === 0 ? 0.5 : end === 1 ? 0.75 : 1);
}

/** the question the reader is at: topOf(k) is the top of question k (rising), line the height where one reads */
export function questionAt(total, topOf, line) {
  let low = 0;
  let high = total - 1;
  while (low < high) {
    const mid = Math.ceil((low + high) / 2);
    if (topOf(mid) <= line) low = mid; else high = mid - 1;
  }
  return low;
}

/** the dot a key moves to, or null for a key that does nothing here */
export function dotForKey(key, index, total) {
  const to = { ArrowDown: index + 1, ArrowUp: index - 1, PageDown: index + 10, PageUp: index - 10, Home: 0, End: total - 1 }[key];
  return to === undefined ? null : Math.max(0, Math.min(total - 1, to));
}

// Arabic and Persian write two letters with different characters, and a zero-width non-joiner between parts of a word:
// what is typed finds both forms. The Turkish capital i with a dot would become two characters. One character for one character, so a place in the form is a place in the text.
const SAME = { '\u064a': '\u06cc', '\u0649': '\u06cc', '\u0643': '\u06a9', '\u200c': ' ' };
export const searchForm = (s) => String(s).replace(/\u0130/g, 'i').toLowerCase().replace(/[\u064a\u0649\u0643\u200c]/g, (c) => SAME[c]);

// the whole plain text of a message and its search form, made once: typing in the search field only compares
const wholes = new WeakMap();
function whole(msg) {
  if (!msg) return { plain: '', form: '' };
  const content = String(msg.content || '');
  const known = wholes.get(msg);
  if (known && known.content === content) return known;
  const text = content.trim() === STOPPED_MARK ? '' : content;
  const plain = (msg.role === 'user' ? text.replace(/\s+/g, ' ').trim() : spokenText(text, Infinity)).normalize('NFC');
  const made = { content, plain, form: searchForm(plain) };
  wholes.set(msg, made);
  return made;
}

const wordsOf = (query) => searchForm(String(query).normalize('NFC')).split(/\s+/).filter(Boolean);

/** the questions with all the words, in the question or anywhere in its answer */
export function findQuestions(items, messages, query) {
  const words = wordsOf(query);
  if (!words.length) return items;
  return items.filter((item) => {
    const question = whole(messages[item.index]).form;
    const answer = whole(messages[item.answer]).form;
    return words.every((w) => question.includes(w) || answer.includes(w));
  });
}

/**
 * One line of a found message: [{ text, hit }]. The line begins a little before the first word that was found, so that
 * it is seen also when it stands deep in a long answer.
 */
export function foundLine(msg, query, max = 160) {
  const { plain, form } = whole(msg);
  const words = form.length === plain.length ? wordsOf(query) : [];
  const places = words.map((w) => form.indexOf(w)).filter((p) => p >= 0);
  const from = places.length ? Math.min(...places) : 0;
  const space = plain.lastIndexOf(' ', from - 15) + 1;
  const start = from <= 30 ? 0 : space >= from - 15 - NEAR ? space : from - 15; // no space near (Japanese, Chinese)
  const end = Math.min(plain.length, start + max);
  const parts = [];
  if (start > 0) parts.push({ text: '\u2026 ', hit: false });
  let at = start;
  while (at < end) {
    let next = end;
    let word = '';
    for (const w of words) {
      const p = form.indexOf(w, at);
      if (p >= 0 && (p < next || (p === next && w.length > word.length))) { next = p; word = w; }
    }
    if (next > at) parts.push({ text: plain.slice(at, next), hit: false });
    if (word) parts.push({ text: plain.slice(next, next + word.length), hit: true });
    at = word ? next + word.length : end;
  }
  if (end < plain.length) parts.push({ text: ' \u2026', hit: false });
  return parts;
}

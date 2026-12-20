// Mixed directions in an answer (owner, 3 Dec 2026: "very important"). An Arabic or Persian answer holds Latin words,
// numbers with units, file names, code, web addresses, lists and tables; an English answer may quote Persian or
// Arabic. The browser's bidi algorithm alone scrambles such text: "Windows 11" is shown as "11 Windows", "16 GB" as
// "GB 16", "C++" as "++C", "+49 30 1234567" back to front, a closing bracket or a full stop jumps to the other end,
// list markers stand on the wrong side and a table mixes its columns.
//
// The rule here is per block, not per page:
//  * the answer has one main direction (answerDirection): the page's, unless the text clearly reads the other way;
//  * every paragraph, heading, list item, table cell and block quote gets its own dir (blockDirection): the direction
//    of its first letter, unless the block only starts with a foreign name ("StarkLLM" in front of a Persian
//    sentence). A block of one or two foreign words (a name in a list or in a table cell) keeps the side of the
//    answer, and its words are kept in their own order;
//  * a list takes the direction of most of its items, a table of most of its cells (the columns then run that way);
//  * inside a right-to-left block the left-to-right runs are isolated (<bdi dir="ltr">): the technical runs of
//    utils/bidi.js (ltrRuns) and Latin terms with digits or signs (latinRuns); inside a left-to-right block the
//    right-to-left runs (rtlRuns); a quotation in the other direction as a whole, with its own punctuation;
//  * inline code is left to right everywhere; code blocks are block tokens and are never touched (CSS keeps them
//    left to right).
// While an answer is streamed the same rule runs on every piece: a direction is only left when at least three words
// speak against it, so the first Latin word of a Persian answer does not flip it.
// Pure, no React: node tests it (tests/answerDirection.test.mjs).
import { EXTENSIONS, firstStrong, ltrRuns, pageDirection, wordDirections } from './bidi.js';

const RTL = '\\u0590-\\u08ff\\ufb1d-\\ufdff\\ufe70-\\ufefc';
const RTL_CHAR = new RegExp(`[${RTL}]`);
const STRONG = /\p{L}/u;
const otherOf = (dir) => (dir === 'rtl' ? 'ltr' : 'rtl');

/** The direction of the last letter ('rtl' / 'ltr'), '' when the text has no letter. */
export function lastStrong(text) {
  const chars = Array.from(String(text ?? ''));
  for (let i = chars.length - 1; i >= 0; i -= 1) {
    if (STRONG.test(chars[i])) return RTL_CHAR.test(chars[i]) ? 'rtl' : 'ltr';
  }
  return '';
}

function without(text, runs) {
  let out = '';
  let at = 0;
  for (const { start, end } of runs) {
    if (start < at) continue;
    out += `${text.slice(at, start)} `;
    at = end;
  }
  return out + text.slice(at);
}

// file names, web addresses, paths, dates and versions are Latin in every language: they do not say which way a
// sentence reads
const withoutTechnicalRuns = (text) => without(String(text ?? ''), ltrRuns(String(text ?? '')));

// "..." (straight or typographic), guillemets and low-high quotes on one line
const QUOTED = /(["\u201c\u201e\u00ab])([^"\u201c\u201d\u201e\u00ab\u00bb\n]{1,400})(["\u201d\u201c\u00bb])/g;
const CLOSES = { '"': '"', '\u201c': '\u201d', '\u201e': '\u201c\u201d', '\u00ab': '\u00bb' };

function quotations(text) {
  const out = [];
  for (const m of text.matchAll(QUOTED)) {
    if (!CLOSES[m[1]].includes(m[3])) continue;
    const start = m.index + m[1].length;
    out.push({ start, end: start + m[2].length });
  }
  return out;
}

// a quotation that is still open at the end of the text: an answer that is being written
function openQuotation(text, closed) {
  const from = closed.length ? closed[closed.length - 1].end + 1 : 0;
  const at = text.slice(from).search(/["\u201c\u201e\u00ab]/);
  return at < 0 ? [] : [{ start: from + at + 1, end: text.length }];
}

// a Latin word as a sentence has it ("the", "opens", "with"), not a name ("Docker", "RTX") or a term ("qwen3")
const SENTENCE_WORD = /^[^A-Za-z\u00c0-\u024f\d]*[a-z\u00df-\u00ff][A-Za-z\u00c0-\u024f'\u2019-]*[^A-Za-z\u00c0-\u024f\d]*$/;

// What says which way a block reads: its own words. Not a quotation (an English sentence may quote a Persian one),
// unless the block is nothing else; and not a short Latin term with a digit or a sign ("Docker Desktop 4.36",
// "16 GB RAM", "C++"), which stands in Persian text as it does in English text.
function measure(text) {
  let own = withoutTechnicalRuns(text);
  const closed = quotations(own);
  const unquoted = without(own, [...closed, ...openQuotation(own, closed)]);
  if (firstStrong(unquoted)) own = unquoted;
  const s = without(own, latinRuns(own).filter(({ start, end }) => own.slice(start, end).split(/[ \u00a0]+/).length <= 3));
  return {
    first: firstStrong(s),
    last: lastStrong(own),
    words: wordDirections(s),
    sentence: s.split(/\s+/).filter((word) => SENTENCE_WORD.test(word)).length,
  };
}

/** 'rtl' or 'ltr' for a text read in a context of the direction `prior` (the page for an answer, the answer for a
 *  block), '' when the text has no letter. The context is only left on clear evidence:
 *   - no word of the context's direction: at least three words of the other one (one or two are a name or a term);
 *     Latin words must look like a sentence, not like a name ("Visual Studio Code" alone turns nothing);
 *   - a right-to-left context: a Persian sentence is often full of Latin names, also in front. Only an English
 *     sentence turns the block: more Latin words than Persian ones, two of them words of a sentence, and three
 *     times as many when the block starts with a Persian word ("<Persian word> is the Persian word for how.");
 *   - a left-to-right context: a block that starts with an Arabic or Persian letter is right to left unless an
 *     English sentence follows the word; a block that starts with a Latin name is right to left when it has more
 *     Persian words than Latin ones, or at least two and more than Latin sentence words. */
export function decideDirection(text, prior = 'ltr') {
  const { first, last, words, sentence } = measure(text);
  if (!first) return '';
  const other = otherOf(prior);
  if (words[prior] === 0) return words[other] >= 3 && (other === 'rtl' || sentence >= 1) ? other : prior;
  if (prior === 'rtl') {
    return sentence >= 2 && words.ltr > words.rtl && (first === 'ltr' || words.ltr >= 3 * words.rtl) ? 'ltr' : 'rtl';
  }
  if (first === 'rtl') return sentence >= 1 && words.ltr >= words.rtl && last === 'ltr' ? 'ltr' : 'rtl';
  return words.rtl > words.ltr || (words.rtl >= 2 && words.rtl > sentence) ? 'rtl' : 'ltr';
}

/** The main direction of an answer in a page of the direction uiDir. blocks: the texts of its paragraphs, headings,
 *  list items and table cells (a string is split at empty lines). Every block of at least three words votes with
 *  its words (at most 20) for the direction it reads in; a tie or no vote: the page's. */
export function answerDirection(blocks, uiDir = 'ltr') {
  const list = Array.isArray(blocks) ? blocks : String(blocks ?? '').split(/\n\s*\n/);
  const votes = { rtl: 0, ltr: 0 };
  for (const block of list) {
    const { words } = measure(block);
    const total = words.rtl + words.ltr;
    if (total < 3) continue;
    const dir = decideDirection(block, uiDir);
    if (dir) votes[dir] += Math.min(total, 20);
  }
  if (votes.rtl > votes.ltr) return 'rtl';
  if (votes.ltr > votes.rtl) return 'ltr';
  return uiDir === 'rtl' ? 'rtl' : 'ltr';
}

/** A block of an answer: { dir, inner }. dir is the block's direction; inner is set ('rtl' / 'ltr') when the block
 *  keeps the answer's side but holds only one or two words of the other direction: they are then isolated as a whole,
 *  so "Thank you!" in a Persian answer keeps its exclamation mark at its end. */
export function blockDirection(text, answerDir = 'ltr') {
  const dir = decideDirection(text, answerDir) || answerDir;
  const other = otherOf(answerDir);
  const words = wordDirections(withoutTechnicalRuns(text)); // here a term counts: "9.3 GB" alone in a table cell
  if (dir === answerDir && words[answerDir] === 0 && words[other] > 0) return { dir, inner: other };
  return { dir, inner: '' };
}

// ── Latin terms in a right-to-left block ──────────────────────────────────────────────────────────────────────────
// A run is a chain of Latin words and numbers joined by a space or a sign: "Windows 11", "16 GB RAM", "qwen3:14b",
// "C++ Redistributable (x64)", "USB-C", "42 tok/s", "-5 °C". Only a run with a digit or a sign is isolated: plain
// Latin words ("Visual Studio Code") are already shown in their order.
const L = 'A-Za-z\\u00c0-\\u024f';
const WORD = `\\d*[${L}][${L}0-9]*`;
const NUM = '\\d+(?:[.,:]\\d+)*';
const ATOM = `(?:[.#@$\\u20ac\\u00a3~]?${WORD}(?:\\+\\+|[+#])?(?![${L}0-9])|[-\\u2212+]?[$\\u20ac\\u00a3]?${NUM}(?:[ \\u00a0]?(?:[%\\u2030$\\u20ac\\u00a3]|\\u00b0[CF]?))?)`;
const JOIN = "(?: [-\\u2013&+\\u00d7=/*] |, |[ \\u00a0]|[-_./:+&'\\u2019\\u00d7=*@\\\\])";
const CHAIN = `${ATOM}(?:${JOIN}${ATOM})*`;
const LATIN_RUN = new RegExp([
  '(?<![\\w+])\\+\\d[\\d ()/-]{5,}\\d', // a telephone number: +49 30 1234567
  `(?<![${L}0-9.,:])${ATOM}(?:${JOIN}(?:${ATOM}|\\(${CHAIN}\\)))*`,
].join('|'), 'g');

// a number in front of a Latin word belongs to it only when the word is a unit: "16 GB" is one run, in
// "<year> 2026 Windows <...>" the year belongs to the sentence
const UNITS = new Set(('GB MB KB TB PB GiB MiB KiB kB Gb Mb kb bit bits byte bytes kg g mg km m cm mm nm mi ft ms s '
  + 'sec min h hr Hz kHz MHz GHz W kW MW GW Wh kWh MWh V mV kV A mA mAh Ah K px pt em rem dpi ppi fps rpm bps kbps Mbps '
  + 'Gbps l L ml mL x AM PM am pm token tokens tok core cores thread threads GPU CPU RAM VRAM EUR USD GBP CHF').split(' '));
const LEADING_NUMBERS = new RegExp(`^((?:[-\\u2212+]?${NUM}(?:[ \\u00a0]?(?:%|\\u00b0))?(?:, |[ \\u00a0]))+)([.#@$\\u20ac\\u00a3~]?\\d*[${L}][${L}0-9]*)`);
const LAST_NUMBER = new RegExp(`[-\\u2212+]?${NUM}[ \\u00a0]$`);
const LATIN_LETTER = new RegExp(`[${L}]`);

/** The Latin terms of a text that need isolation in right-to-left text: [{ start, end }]. */
export function latinRuns(text) {
  const out = [];
  const s = String(text ?? '');
  for (const m of s.matchAll(LATIN_RUN)) {
    let start = m.index;
    let run = m[0];
    // ".docx" after an Arabic file name, "#" or "@" inside a word: the sign belongs to what stands before it
    if (/^[.#@$\u20ac\u00a3~]/.test(run) && start > 0 && !/[\s([]/.test(s[start - 1])) {
      start += 1;
      run = run.slice(1);
    }
    const head = LEADING_NUMBERS.exec(run);
    if (head) {
      const unit = LAST_NUMBER.exec(head[1]);
      const cut = unit && UNITS.has(head[2]) ? unit.index : head[1].length;
      start += cut;
      run = run.slice(cut);
    }
    if (!LATIN_LETTER.test(run)) {
      // numbers only: a sum ("2 + 2 = 4"), a signed number ("-5") and a telephone number keep their order
      // ... and a number with its percent, per-mille, degree or currency sign: after an Arabic letter the browser
      // reads digits as Arabic numbers and draws "87%" as "%87"
      if (!/[=+\u00d7*%\u2030\u00b0$\u20ac\u00a3]/.test(run) && !/^[-\u2212]\d/.test(run)) continue;
    } else if (!/[^A-Za-z\u00c0-\u024f \u00a0]/.test(run)) {
      continue; // plain words
    }
    out.push({ start, end: start + run.length });
  }
  return out;
}

// ── Right-to-left words in a left-to-right block ──────────────────────────────────────────────────────────────────
// Arabic or Persian words with the spaces, numbers and dashes between them, and "!" or "?" at their end. Isolated,
// a number after them ("... appears 3 times") stays where the English sentence has it.
const RW = `[${RTL}][${RTL}\\u200c\\u200d]*`;
const RTL_RUN = new RegExp(`${RW}(?:(?:[ \\u00a0]|[ \\u00a0]?[-\\u2013/:,][ \\u00a0]?)(?:\\d+(?:[.,:/]\\d+)*%?[ \\u00a0])?${RW})*[!?]*`, 'g');

// A file name in Arabic script with a Latin ending is one right-to-left run in every block: the name, the dot, the
// ending, read from the right (the ending is drawn at the left end, as a right-to-left file list shows it).
const RTL_FILE = new RegExp(`${RW}(?:[ \\u00a0_-]${RW}|[ \\u00a0_-]?\\d+)*\\.(?:${EXTENSIONS})(?![\\w])`, 'gi');

/** The file names in Arabic script of a text: [{ start, end }]. */
export function rtlFileRuns(text) {
  const out = [];
  for (const m of String(text ?? '').matchAll(RTL_FILE)) out.push({ start: m.index, end: m.index + m[0].length });
  return out;
}

/** The right-to-left runs of a text: [{ start, end }]. */
export function rtlRuns(text) {
  const out = [];
  for (const m of String(text ?? '').matchAll(RTL_RUN)) out.push({ start: m.index, end: m.index + m[0].length });
  return out;
}

// ── Quotations ────────────────────────────────────────────────────────────────────────────────────────────────────
// A quotation that reads the other way than its block is isolated as a whole: its full stop or question mark stays
// at its own end.

/** The quotations of a text that read the other way than blockDir: [{ start, end, dir }] (without the marks). */
export function quotedRuns(text, blockDir = 'ltr') {
  const out = [];
  const other = otherOf(blockDir);
  const s = String(text ?? '');
  for (const { start, end } of quotations(s)) {
    const { first, words } = measure(s.slice(start, end));
    if (first === other && words[other] > words[blockDir]) out.push({ start, end, dir: other });
  }
  return out;
}

/** All runs of a text token to isolate in a block of the direction blockDir, in order, not overlapping. */
export function isolatedRuns(text, blockDir = 'ltr') {
  const s = String(text ?? '');
  const quotes = quotedRuns(s, blockDir);
  const plain = blockDir === 'rtl'
    ? [...ltrRuns(s), ...latinRuns(s)].map((r) => ({ ...r, dir: 'ltr' }))
    : rtlRuns(s).map((r) => ({ ...r, dir: 'rtl' }));
  const files = rtlFileRuns(s).map((r) => ({ ...r, dir: 'rtl' }));
  const inQuote = (r) => quotes.some((q) => r.start < q.end && r.end > q.start);
  const inFile = (r) => files.some((f) => r.start < f.end && r.end > f.start);
  const runs = [...quotes, ...files.filter((r) => !inQuote(r)), ...plain.filter((r) => !inQuote(r) && !inFile(r))].sort((a, b) => a.start - b.start || b.end - a.end);
  const out = [];
  for (const run of runs) {
    const last = out[out.length - 1];
    if (last && run.start < last.end) {
      if (run.end > last.end && run.dir === last.dir) last.end = run.end; // two rules found parts of one run
      continue;
    }
    out.push({ ...run });
  }
  return out;
}

// a short left-to-right run (a file name, a term, a short address) is not broken at its hyphens (CSS: .keep-together)
const KEEP = 40;
// a longer file name goes to a line of its own and is only broken when it is wider than the answer (CSS: .keep-whole)
const FILE_NAME = new RegExp(`^\\[?[^\\s\\[\\]/\\\\]+\\.(?:${EXTENSIONS})\\]?$`, 'i');
const keepClass = (run) => (run.length <= KEEP ? 'keep-together' : FILE_NAME.test(run) ? 'keep-whole' : '');

// "[letter.txt]" as the model writes it: the square brackets belong to the name, or a line ends between them
function withBrackets(text, { start, end, dir }) {
  const named = dir === 'ltr' && text[start - 1] === '[' && text[end] === ']' && FILE_NAME.test(text.slice(start, end));
  return named ? { start: start - 1, end: end + 1, dir } : { start, end, dir };
}

const URL_TEXT = /^(?:(?:https?|ftp|file):\/\/|www\.|mailto:)/i;

function isolateInline(children, blockDir, Token) {
  const out = [];
  let inLink = 0;
  const text = (content) => {
    if (!content) return;
    const tok = new Token('text', '', 0);
    tok.content = content;
    out.push(tok);
  };
  for (let k = 0; k < children.length; k += 1) {
    const tok = children[k];
    if (tok.type === 'link_open') {
      let label = '';
      for (let j = k + 1; j < children.length && children[j].type !== 'link_close'; j += 1) label += children[j].content || '';
      const address = tok.markup === 'linkify' || tok.markup === 'autolink' || URL_TEXT.test(label);
      if (address || !RTL_CHAR.test(label)) {
        if (blockDir === 'rtl') tok.attrSet('dir', 'ltr');
        if (address && label.length <= KEEP) tok.attrJoin('class', 'keep-together');
      } else if (blockDir === 'ltr' && firstStrong(label) === 'rtl') {
        tok.attrSet('dir', 'rtl');
      }
      inLink += 1;
      out.push(tok);
    } else if (tok.type === 'link_close') {
      inLink = Math.max(0, inLink - 1);
      out.push(tok);
    } else if (tok.type === 'code_inline') {
      tok.attrSet('dir', 'ltr');
      const keep = keepClass(tok.content);
      if (keep) tok.attrJoin('class', keep);
      out.push(tok);
    } else if (tok.type === 'text' && !inLink && tok.content) {
      const runs = isolatedRuns(tok.content, blockDir).map((run) => withBrackets(tok.content, run));
      if (!runs.length) { out.push(tok); continue; }
      let at = 0;
      for (const { start, end, dir } of runs) {
        text(tok.content.slice(at, start));
        const open = new Token('bdi_open', 'bdi', 1);
        open.attrSet('dir', dir);
        const keep = dir === 'ltr' && keepClass(tok.content.slice(start, end));
        if (keep) open.attrJoin('class', keep);
        out.push(open);
        text(tok.content.slice(start, end));
        out.push(new Token('bdi_close', 'bdi', -1));
        at = end;
      }
      text(tok.content.slice(at));
    } else {
      out.push(tok);
    }
  }
  return out;
}

// the words of a block as the reader sees them: no markup, no address behind a link, no code
function plainText(inline) {
  let out = '';
  for (const tok of inline.children || []) {
    if (tok.type === 'text') out += tok.content;
    else if (tok.type === 'softbreak' || tok.type === 'hardbreak') out += '\n';
    else if (tok.type === 'code_inline') out += ' ';
  }
  return out;
}

// Code is left to right, but an Arabic or Persian text inside it (a string, a comment) would take the numbers and
// signs that follow it into its own run: print("<Persian>:", 2 + 2) was drawn with "2 + 2" in front of the text.
// Every such run is isolated, so the code keeps the order it was written in.
const CODE = /(<code[^>]*>)([\s\S]*?)(<\/code>)/g;
const CODE_RTL = new RegExp(`${RW}(?:[ \\u00a0]+${RW})*`, 'g');

/** The HTML of a code block or of inline code with its right-to-left runs isolated. */
export function isolateRtlInCode(html) {
  if (!RTL_CHAR.test(html)) return html;
  return html.replace(CODE, (all, open, body, close) => open
    + body.split(/(<[^>]*>)/).map((part, n) => (n % 2 ? part : part.replace(CODE_RTL, '<bdi dir="rtl">$&</bdi>'))).join('')
    + close);
}

const majority = (dirs, fallback) => {
  const rtl = dirs.filter((d) => d === 'rtl').length;
  const ltr = dirs.length - rtl;
  if (rtl > ltr) return 'rtl';
  if (ltr > rtl) return 'ltr';
  return dirs[0] || fallback;
};

const CONTAINER = /^(blockquote|bullet_list|ordered_list|list_item|table)_(open|close)$/;

/** markdown-it: every block of an answer gets its dir, lists and tables theirs, and the runs of the other direction
 *  inside a block and inside code are isolated (see the head of this file). uiDir: 'rtl' / 'ltr' or a function that gives it. */
export function answerDirections(md, uiDir = pageDirection) {
  md.core.ruler.push('answer_directions', (state) => {
    const ui = (typeof uiDir === 'function' ? uiDir() : uiDir) === 'rtl' ? 'rtl' : 'ltr';
    const tokens = state.tokens;
    const plain = new Map();
    const all = [];
    for (const tok of tokens) {
      if (tok.type !== 'inline') continue;
      const words = plainText(tok);
      plain.set(tok, words);
      all.push(words);
    }
    const answerDir = answerDirection(all, ui);
    const open = []; // the lists, list items, block quotes and tables around the current block
    for (let i = 0; i < tokens.length; i += 1) {
      const tok = tokens[i];
      const container = CONTAINER.exec(tok.type);
      if (container && container[2] === 'open') {
        open.push({ kind: container[1], tok, dirs: [], items: [] });
        continue;
      }
      if (container) {
        const box = open.pop();
        if (!box) continue;
        let dir;
        if (box.kind === 'bullet_list' || box.kind === 'ordered_list') {
          dir = majority(box.items.map((item) => item.dir), answerDir);
          // an item that reads the other way keeps its marker inside its own line (CSS: .other-direction)
          for (const item of box.items) if (item.dir !== dir) item.tok.attrJoin('class', 'other-direction');
        } else if (box.kind === 'table') {
          dir = majority(box.dirs, answerDir);
        } else {
          dir = box.dirs[0] || answerDir; // a list item or a block quote: its first block
        }
        box.tok.attrSet('dir', dir);
        const parent = open[open.length - 1];
        if (box.kind === 'list_item' && parent) parent.items.push({ tok: box.tok, dir });
        continue;
      }
      if (tok.type !== 'inline' || i === 0) continue;
      const block = tokens[i - 1];
      if (!/^(paragraph|heading|th|td)_open$/.test(block.type)) continue;
      const { dir, inner } = blockDirection(plain.get(tok), answerDir);
      if (!block.hidden) block.attrSet('dir', dir); // a tight list item has no paragraph tag: the item carries it
      for (const box of open) box.dirs.push(dir);
      if (!tok.children || !tok.children.length) continue;
      const children = isolateInline(tok.children, inner || dir, state.Token);
      if (inner) {
        const wrap = new state.Token('bdi_open', 'bdi', 1);
        wrap.attrSet('dir', inner);
        const keep = inner === 'ltr' && keepClass(plain.get(tok));
        if (keep) wrap.attrJoin('class', keep);
        tok.children = [wrap, ...children, new state.Token('bdi_close', 'bdi', -1)];
      } else {
        tok.children = children;
      }
    }
  });
  for (const name of ['fence', 'code_block', 'code_inline']) {
    const rule = md.renderer.rules[name];
    if (rule) md.renderer.rules[name] = (...args) => isolateRtlInCode(rule(...args));
  }
  return md;
}

// Mixed directions (§53): in the Arabic and Persian UI a file name, a sender, an ID, a path, a model name, an e-mail
// address or an amount is a left-to-right island in right-to-left text. Without isolation the browser's bidi
// algorithm moves its neutral ends: "01-ornek-elektrik-faturasi.png · Elif Yıldız" was shown as
// "ornek-elektrik-faturasi.png · Elif Yıldız-01", "A.S." as ".A.S", "tax-…-09" as "tax--09".
//
//  * In JSX such a value goes into <bdi> (or an element with dir="auto"): it takes its own direction and does not
//    mix with the text around it.
//  * In a string (a t() placeholder, a title attribute, a joined line) it is wrapped in FIRST STRONG ISOLATE ...
//    POP DIRECTIONAL ISOLATE, the plain-text form of <bdi>: invisible, and harmless in left-to-right text.
//  * Text of a document (the source viewer, the passages of an answer) is not the UI: every paragraph takes the
//    direction of its own first letters (dir="auto" with unicode-bidi: plaintext), so an English letter stays
//    left to right in the Arabic UI and an Arabic letter right to left in the English UI.
// Pure, no React: node tests it (tests/bidi.test.mjs).

export const FSI = '⁨';
export const PDI = '⁩';

const ISOLATED = /^⁨[\s\S]*⁩$/;

/** "Elif Yıldız" -> FSI + "Elif Yıldız" + PDI; empty stays empty, an isolated text is not wrapped twice. */
export function isolate(value) {
  if (value === null || value === undefined) return '';
  const s = String(value);
  if (!s || ISOLATED.test(s)) return s;
  return `${FSI}${s}${PDI}`;
}

// Latin names inside a translated label of the Arabic or Persian UI ("<Persian> (Lucy by StarkLLM)", "(UPnP / NAT-PMP)"):
// each run of Latin words is isolated, so the bracket around it stays with it (2.8, website review). Other UIs and
// labels without right-to-left letters are returned as they are.
const LATIN_NAME = /[A-Za-z][\w.+-]*(?:(?: \/ | |-)[A-Za-z0-9][\w.+-]*)*/g;

/** "<Persian> (Lucy by StarkLLM)" -> "<Persian> (" + FSI + "Lucy by StarkLLM" + PDI + ")" in a right-to-left UI. */
export function isolateLatinNames(text, uiDir = pageDirection()) {
  const s = String(text ?? '');
  if (uiDir !== 'rtl' || !RTL_RANGE.test(s)) return s;
  return s.replace(LATIN_NAME, (m) => isolate(m));
}

// A web address with Arabic or Persian words in its path ("https://fa.wikipedia.org/wiki/<word>/<word>"): in a
// left-to-right line the browser joins the words with the "/" between them into one right-to-left run and turns their
// order around. Every part between the signs of the address is isolated on its own (2.8, website review).
const URL_PARTS = /([/?#&=])/;

/** The address with each part that holds right-to-left letters isolated; an address without them stays as it is. */
export function isolateUrlParts(url) {
  const s = String(url ?? '');
  if (!RTL_RANGE.test(s)) return s;
  return s.split(URL_PARTS).map((part) => (RTL_RANGE.test(part) ? isolate(part) : part)).join('');
}

/** The parts of a line, each isolated, joined: joinIsolated(['a.png', 'Elif'], ' · '). Empty parts are left out. */
export function joinIsolated(parts, separator = ' · ') {
  return (parts || []).filter((p) => p !== null && p !== undefined && String(p) !== '').map(isolate).join(separator);
}

/** A translated text with one {name} placeholder, split around it, so JSX can put the value into <bdi>:
 *  splitAround('Keep the first answer ({model})', 'model') -> ['Keep the first answer (', ')']. No placeholder:
 *  [text, ''] (the value is then left out, as t() would). */
export function splitAround(text, name) {
  const s = String(text ?? '');
  const mark = `{${name}}`;
  const at = s.indexOf(mark);
  if (at < 0) return [s, ''];
  return [s.slice(0, at), s.slice(at + mark.length)];
}

// Typed text (the message box, a sent question, a chat title) in mixed directions (owner, 2.7.0 rc6: "RTL and LTR
// get mixed up while writing prompts"). The browser's rule, dir="auto" or unicode-bidi: plaintext, looks only at the
// FIRST letter: "StarkLLM, how does it work?" written in Persian (a Persian question with the Latin name in front)
// became left to right, its question mark at the wrong end. Here the words decide: in the Arabic and Persian UI a
// text is right to left unless it is mainly Latin (more than twice as many left-to-right words), so a Persian
// sentence with an English product name stays right to left while it is typed; in the other UIs most words decide,
// a tie by the first letter.

// Hebrew, Arabic, Syriac, Thaana, NKo, Samaritan, Mandaic and their presentation forms; only letters count, so
// Arabic-Indic digits (U+0660-0669, U+06F0-06F9) do not decide.
const RTL_RANGE = /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]/;
const LETTER = /\p{L}/u;

function letterDirection(ch) {
  if (!LETTER.test(ch)) return '';
  return RTL_RANGE.test(ch) ? 'rtl' : 'ltr';
}

/** The direction of the first letter ('rtl' / 'ltr'), '' when the text has no letter. */
export function firstStrong(text) {
  for (const ch of String(text ?? '')) {
    const d = letterDirection(ch);
    if (d) return d;
  }
  return '';
}

/** Words (separated by spaces) by the direction of their first letter; "report_final-2026.pdf" is one word. */
export function wordDirections(text) {
  let rtl = 0;
  let ltr = 0;
  for (const word of String(text ?? '').split(/\s+/)) {
    const d = firstStrong(word);
    if (d === 'rtl') rtl += 1;
    else if (d === 'ltr') ltr += 1;
  }
  return { rtl, ltr };
}

/** 'rtl' or 'ltr' for a typed text, '' without letters (then the UI's). Right-to-left UI: 'ltr' only for a text that
 *  is mainly Latin (left-to-right words more than twice the right-to-left ones). Other UIs: most words, a tie by
 *  the first letter. */
export function textDirection(text, uiDir = 'ltr') {
  const { rtl, ltr } = wordDirections(text);
  if (!rtl && !ltr) return '';
  if (uiDir === 'rtl') return ltr > 2 * rtl ? 'ltr' : 'rtl';
  if (rtl > ltr) return 'rtl';
  if (ltr > rtl) return 'ltr';
  return firstStrong(text);
}

/** The message box: { dir, perLine }. dir is the direction of the whole text ('' without letters). perLine is true
 *  when every line's first letter already gives that line's own direction: then each line may keep its own
 *  (unicode-bidi: plaintext; a Persian line and an English line below it each read right). When one line starts with
 *  a word of the other direction (a Persian line that starts with "StarkLLM"), the box takes dir for all lines. */
export function boxDirection(text, uiDir = 'ltr') {
  const dir = textDirection(text, uiDir);
  if (!dir) return { dir: '', perLine: false };
  const perLine = String(text).split('\n').every((line) => {
    const first = firstStrong(line);
    return !first || first === textDirection(line, uiDir);
  });
  return { dir, perLine };
}

// A textarea has one direction for all its lines, and unicode-bidi: plaintext looks only at each line's first letter.
// So a Persian line that starts with "StarkLLM" and an English line below it could not both read right: one of them
// was turned around ("?How do I install it on Windows" in the Persian UI, the question mark in the middle of an Arabic
// line in the Arabic UI). The message box shows such a line with an invisible RIGHT-TO-LEFT MARK (or LEFT-TO-RIGHT
// MARK) in front, the strong letter the browser looks for. The marks are only in the box, never in the text that is
// kept and sent (withoutLineMarks), and the caret is kept in its place across them (shownIndex, plainIndex).

export const LRM = '‎';
export const RLM = '‏';
const LINE_MARKS = /(^|\n)[‎‏]+/g;

/** The mark a line needs in front: '' when its first letter already gives the direction of most of its words. */
export function lineMark(line, uiDir = 'ltr') {
  const first = firstStrong(line);
  const dir = textDirection(line, uiDir);
  if (!first || !dir || first === dir) return '';
  return dir === 'rtl' ? RLM : LRM;
}

/** The text as the message box shows it: a line whose first letter has the other direction than its words gets a
 *  mark in front, so every line reads right with unicode-bidi: plaintext. */
export function withLineMarks(text, uiDir = 'ltr') {
  return String(text ?? '').split('\n').map((line) => lineMark(line, uiDir) + line).join('\n');
}

/** What the box holds without the marks at the start of its lines: the text that is kept and sent. */
export function withoutLineMarks(shown) {
  return String(shown ?? '').replace(LINE_MARKS, '$1');
}

/** A caret position in the box (with marks) -> the same place in the text (without them). */
export function plainIndex(shown, index) {
  const s = String(shown ?? '');
  return withoutLineMarks(s.slice(0, Math.max(0, Math.min(index, s.length)))).length;
}

/** A caret position in the text -> the place in the box, after the mark of its line (typing goes on inside the line). */
export function shownIndex(text, uiDir, index) {
  const s = String(text ?? '');
  const at = Math.max(0, Math.min(index, s.length));
  let marks = 0;
  let start = 0;
  for (const line of s.split('\n')) {
    if (start > at) break;
    marks += lineMark(line, uiDir).length;
    start += line.length + 1;
  }
  return at + marks;
}

/** dir of a one-line search field: the direction of what is typed (textDirection), undefined while it is empty or has
 *  no letters (then the page's, and its placeholder reads in the UI's direction). Without it an English search in the
 *  Arabic or Persian UI was shown as "?How does StarkLLM work". */
export function inputDirection(value) {
  return textDirection(value, pageDirection()) || undefined;
}

/** The direction of the page: <html dir="rtl"> in Arabic and Persian (i18n/locales.js, applyLanguage). */
export function pageDirection() {
  return typeof document !== 'undefined' && document.documentElement && document.documentElement.dir === 'rtl' ? 'rtl' : 'ltr';
}

/** markdown-it: a paragraph, heading, list item or table cell whose first word has the other direction than most of
 *  its words gets dir="rtl"/"ltr" (the CSS gives such elements unicode-bidi: isolate instead of plaintext). The
 *  others keep plaintext: their first letter is right. */
export function paragraphDirections(md, uiDir = pageDirection) {
  md.core.ruler.push('paragraph_direction', (state) => {
    const ui = typeof uiDir === 'function' ? uiDir() : uiDir;
    const tokens = state.tokens;
    for (let i = 0; i < tokens.length - 1; i += 1) {
      const open = tokens[i];
      if (!/^(paragraph|heading|th|td)_open$/.test(open.type)) continue;
      const inline = tokens[i + 1];
      if (inline.type !== 'inline') continue;
      const first = firstStrong(inline.content);
      const dir = textDirection(inline.content, ui);
      if (!first || !dir || first === dir) continue;
      let target = open;
      if (open.hidden) {
        // a tight list: the paragraph has no tag of its own, the list item takes the direction
        target = null;
        for (let j = i - 1; j >= 0; j -= 1) {
          if (tokens[j].type === 'list_item_open' && tokens[j].level === open.level - 1) { target = tokens[j]; break; }
          if (tokens[j].level < open.level - 1) break;
        }
        if (!target) continue;
      }
      target.attrSet('dir', dir);
    }
  });
  return md;
}

// Left-to-right islands in a right-to-left answer (§54). Inside an Arabic or Persian paragraph of the model's answer a
// web address, a file name, a path, an e-mail address, a Latin date, a version or an amount with its currency code
// was reordered by the browser: its neutral ends (digits, "-", "/", ".") joined the right-to-left text around it, so
// "05-national-tax-office-statement.pdf" was shown as "national-tax-office-statement.pdf-05", the link
// "https://ar.wikipedia.org/wiki/<Arabic title>" as "<Arabic title>/https://ar.wikipedia.org/wiki" and "12 December
// 2026" as "December 2026 12". Here such runs become <bdi dir="ltr">, a link whose text is a web address or has no
// right-to-left letter and inline code get dir="ltr" (both isolate the run, a link stays a link). Only in a
// right-to-left paragraph: in a left-to-right one these runs are read correctly already. Code blocks are untouched
// (they are block tokens, never inline text).

const MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
  + '|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec';
export const EXTENSIONS = 'pdf|docx?|xlsx?|pptx?|od[tsp]|rtf|txt|md|csv|tsv|json|xml|ya?ml|html?|epub|eml|msg|png|jpe?g|gif'
  + '|webp|bmp|tiff?|heic|svg|mp3|mp4|m4a|wav|ogg|webm|mov|zip|7z|rar|tar|gz|exe|msi|ps1|bat|cmd|sh|py|m?js|jsx|tsx?'
  + '|css|log|ini|cfg|conf|toml|sql|db|ics|vcf';
const CURRENCIES = 'EUR|USD|GBP|CHF|TRY|JPY|CNY|CAD|AUD|NZD|SEK|NOK|DKK|PLN|CZK|HUF|INR|BRL|MXN|IRR|IRT|AED|SAR|EGP|QAR|KWD';
const AMOUNT = String.raw`\d+(?:[.,]\d+)*`;
// the end of a run never takes the sentence's punctuation ("... see report.pdf." / Arabic comma, question mark)
const OPEN_END = String.raw`[^\s<>"'\u00ab\u00bb\u060c\u061b\u061f]`;

const LTR_RUN = new RegExp([
  String.raw`(?:https?|ftp|file):\/\/${OPEN_END}+`, // web address
  String.raw`(?<![\w.-])www\.${OPEN_END}+`,
  String.raw`(?<![\w.%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}`, // e-mail address
  String.raw`(?<![\w])[A-Za-z]:\\${OPEN_END}*`, // Windows path
  String.raw`(?<![\w.\/-])(?:~|\.\.?)\/[\w.\/-]+|(?<![\w.\/-])\/[\w.-]+(?:\/[\w.-]+)+\/?`, // other paths
  String.raw`(?<![\w.+-])[A-Za-z0-9][\w.+-]*\.(?:${EXTENSIONS})(?![\w])`, // file name
  String.raw`(?<![\w.-])\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?(?![\w])`, // ISO date
  String.raw`(?<![\w.])\d{1,2}\.?\s+(?:${MONTHS})\b\.?(?:,?\s+\d{4}\b)?`, // 12 December 2026
  String.raw`\b(?:${MONTHS})\.?\s+\d{1,2}(?:st|nd|rd|th)?\b(?:,?\s+\d{4}\b)?`, // December 12, 2026
  String.raw`\b(?:${MONTHS})\.?\s+\d{4}\b`, // December 2026
  String.raw`(?<![\w.])v\d+(?:\.\d+)+(?:[-+][\w.]*\w)?(?![\w])|(?<![\w.])\d+\.\d+\.\d+(?:[-+][\w.]*\w)?(?![\w.])`, // version
  String.raw`\b(?:${CURRENCIES})\s?${AMOUNT}|(?<![\w.,])${AMOUNT}\s?(?:${CURRENCIES})\b`, // GBP 63.40, 84,20 EUR
].join('|'), 'gi');

// a run that stops at the sentence's punctuation: "see https://x.org/a." -> "https://x.org/a"; a closing bracket
// stays only when the run opened it ("https://en.wikipedia.org/wiki/Aachen_(city)")
function trimRun(run) {
  let s = run;
  for (;;) {
    const last = s.slice(-1);
    if (/[.,;:!?]/.test(last)) { s = s.slice(0, -1); continue; }
    if (last === ')' && (s.match(/\(/g) || []).length < (s.match(/\)/g) || []).length) { s = s.slice(0, -1); continue; }
    if (last === ']' && (s.match(/\[/g) || []).length < (s.match(/\]/g) || []).length) { s = s.slice(0, -1); continue; }
    return s;
  }
}

/** The left-to-right runs of a text: [{ start, end }] (file names, web and e-mail addresses, paths, Latin and ISO
 *  dates, versions, amounts with a currency code). */
export function ltrRuns(text) {
  const out = [];
  const s = String(text ?? '');
  for (const m of s.matchAll(LTR_RUN)) {
    const run = trimRun(m[0]);
    if (run) out.push({ start: m.index, end: m.index + run.length });
  }
  return out;
}

const URL_TEXT = /^(?:(?:https?|ftp|file):\/\/|www\.|mailto:)/i;

function isolateInline(children, Token) {
  const out = [];
  let inLink = 0;
  for (let k = 0; k < children.length; k += 1) {
    const tok = children[k];
    if (tok.type === 'link_open') {
      let text = '';
      for (let j = k + 1; j < children.length && children[j].type !== 'link_close'; j += 1) text += children[j].content || '';
      if (tok.markup === 'linkify' || tok.markup === 'autolink' || URL_TEXT.test(text) || !RTL_RANGE.test(text)) {
        tok.attrSet('dir', 'ltr');
      }
      inLink += 1;
      out.push(tok);
    } else if (tok.type === 'link_close') {
      inLink = Math.max(0, inLink - 1);
      out.push(tok);
    } else if (tok.type === 'code_inline') {
      tok.attrSet('dir', 'ltr');
      out.push(tok);
    } else if (tok.type === 'text' && !inLink && tok.content) {
      const runs = ltrRuns(tok.content);
      if (!runs.length) { out.push(tok); continue; }
      let at = 0;
      const text = (content) => {
        if (!content) return;
        const t = new Token('text', '', 0);
        t.content = content;
        out.push(t);
      };
      for (const { start, end } of runs) {
        text(tok.content.slice(at, start));
        const open = new Token('bdi_open', 'bdi', 1);
        open.attrSet('dir', 'ltr');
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

/** markdown-it: in a right-to-left paragraph, heading, list item or table cell, the left-to-right runs (ltrRuns),
 *  links with a web address or Latin text, and inline code are isolated as left to right. */
export function isolateLtrRuns(md, uiDir = pageDirection) {
  md.core.ruler.push('ltr_runs', (state) => {
    const ui = typeof uiDir === 'function' ? uiDir() : uiDir;
    const tokens = state.tokens;
    for (let i = 1; i < tokens.length; i += 1) {
      const inline = tokens[i];
      if (inline.type !== 'inline' || !inline.children || !inline.children.length) continue;
      if (!/^(paragraph|heading|th|td)_open$/.test(tokens[i - 1].type)) continue;
      const dir = textDirection(inline.content, ui) || ui;
      if (dir !== 'rtl') continue;
      inline.children = isolateInline(inline.children, state.Token);
    }
  });
  return md;
}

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

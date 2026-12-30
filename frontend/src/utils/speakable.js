// What Talk mode and "Read aloud" speak of an answer (docs/design/live-voice.md). It is the same answer the chat
// shows: the model is never asked for a shorter one for the voice, because shorter answers lost or changed amounts,
// IBANs and dates. This step only changes the layout, in code, so that a voice can read it:
//   - a table row becomes one sentence, "row: column value, column value", with the column names of its first row;
//   - a list item and a heading become sentences of their own (a numbered item keeps its number);
//   - an IBAN is spelled in its groups of four, one sign after the other;
//   - the marks of the formatting, program code and web addresses are left out.
// Every number, amount, date and IBAN of the text stays as written (tests/talkSpeakable.test.mjs). The answer may
// still be being written: a line is turned the same way whatever comes after it, so the parts already read never
// change (utils/playParts.js reads part by part while the answer grows).

const SEPARATOR = /^[\s|:-]*-[\s|:-]*$/;           // |---|:--:| or a rule ---
const ROW = /^\s*\|/;
const BULLET = /^\s*[-*+•]\s+/;
const NUMBERED = /^\s*\d{1,3}[.)]\s+/;
const HEADING = /^\s*#{1,6}\s+/;
const QUOTE = /^\s*>\s?/;
const ENDS = /[.!?\u2026:;\u3002\uff01\uff1f\uff1a\uff1b\u061f\u06d4\u0964\u0965]\s*$/u;
const CJK = /[\u3040-\u30ff\u3400-\u9fff]/u;
const ARABIC_SCRIPT = /[\u0600-\u06ff]/u;

/** The comma and the colon of a row's own writing: the full-width ones in Chinese and Japanese, the Arabic comma in Arabic script. */
function marksOf(text) {
  if (CJK.test(text)) return { comma: '\uff0c', colon: '\uff1a' };
  if (ARABIC_SCRIPT.test(text)) return { comma: '\u060c ', colon: ': ' };
  return { comma: ', ', colon: ': ' };
}

/** The cells of a table row, without the pipes at its ends. */
function cellsOf(line) {
  return line.trim().replace(/^\|/, '').replace(/\|$/, '').split(/(?<!\\)\|/).map((cell) => cell.trim());
}

/** A line read as a sentence of its own: it ends with a full stop unless it ends with another mark. */
function sentence(text) {
  const words = text.trim();
  if (!words || ENDS.test(words.replace(/[*_`]+$/, ''))) return words;
  return words + (CJK.test(words) ? '。' : '.');
}

/** One table row as a sentence: its first cell, then "column value" for each other cell that is not empty. */
function rowSentence(names, cells) {
  const [label, ...rest] = cells;
  const values = rest
    .map((cell, i) => (cell ? [names[i + 1], cell].filter(Boolean).join(' ') : ''))
    .filter(Boolean);
  const { comma, colon } = marksOf(cells.join(' '));
  if (!label) return sentence(values.join(comma));
  return sentence(values.length ? `${label}${colon}${values.join(comma)}` : label);
}

/** The lines of a text, with tables, lists, headings and quotes as sentences. */
function lineByLine(text) {
  const out = [];
  let names = null;          // the column names of the table being read, from its first row
  for (const line of text.split('\n')) {
    if (ROW.test(line)) {
      if (SEPARATOR.test(line)) continue;
      const cells = cellsOf(line);
      if (!names) { names = cells; continue; }     // the first row names the columns: it is said with each row
      out.push(rowSentence(names, cells));
      continue;
    }
    names = null;
    if (SEPARATOR.test(line) && line.includes('-')) { out.push(''); continue; }
    if (HEADING.test(line)) { out.push(sentence(line.replace(HEADING, '').replace(/\s#+\s*$/, ''))); continue; }
    if (BULLET.test(line)) { out.push(sentence(line.replace(BULLET, ''))); continue; }
    if (NUMBERED.test(line)) { out.push(sentence(line.trim())); continue; }
    out.push(line.replace(QUOTE, ''));
  }
  return out.join('\n');
}

const IBAN = /(?<![\p{L}\p{N}])([A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]{4}){2,7}(?:[ \u00a0]?[A-Z0-9]{1,3})?)(?![\p{L}\p{N}])/gu;

/** An IBAN spelled for the voice: "DE48 6709 …" becomes "D E 4 8, 6 7 0 9, …". */
export function spelledIban(iban) {
  const compact = iban.replace(/[ \u00a0]/g, '');
  return compact.match(/.{1,4}/g).map((group) => group.split('').join(' ')).join(', ');
}

// a web address is not read: with https:// or http://, and one that starts with www. (the end of the sentence after it
// stays, so the voice still stops there)
const LINK = /(?:\bhttps?:\/\/|(?<![\p{L}\p{N}@.\/])www\.)\S*[^\s.,;:!?)\]»"'’”]/giu;

/** What is spoken of an answer: its words laid out for a voice, every fact as written. */
export function spokenText(markdown) {
  const text = String(markdown || '')
    .replace(/\r\n?/g, '\n')
    .replace(/```[\s\S]*?(?:```|$)/g, '\n')
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(LINK, ' ');
  return lineByLine(text)
    .replace(/\*\*|__|`/g, '')
    .replace(/(?<![\p{L}\p{N}*])\*(?=\S)|(?<=\S)\*(?![\p{L}\p{N}*])/gu, '')
    .replace(/\s*\|\s*/g, ', ')
    .replace(IBAN, (iban) => spelledIban(iban))
    .replace(/\n{3,}/g, '\n\n').trim();
}

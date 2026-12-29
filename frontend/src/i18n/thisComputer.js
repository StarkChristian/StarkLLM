// The app's texts say "computer" ("The answer is made on this computer"), on Windows and on a Mac alike. A text that
// still says "PC" (a newer text before its translation is switched) says "Mac" on a Mac: one rule for all texts and languages.
// In German, French, Spanish, Italian and Japanese "Mac" fits where "PC" stands ("auf diesem Mac", "ce Mac").
// Arabic, Persian, Chinese and most Turkish texts say "computer" anyway. Turkish endings follow the sound of the word:
// PC'de, but Mac'te. The same rule: desktop/this-computer.js (its test compares the two), backend/app/core/this_computer.py.
const WORD = /(?<![A-Za-z])PC(s?)(?:'(nizdeki|nizde|deki|den|de|ye))?(?![A-Za-z])/g;
const ENDINGS = { de: 'te', deki: 'teki', den: 'ten', ye: 'e', nizde: 'inizde', nizdeki: 'inizdeki' };

/** A text of the app (not what a user or a document wrote) as a Mac shows it. */
export function macWords(text) {
  return text.replace(WORD, (all, many, ending) => `Mac${many}${ending ? `'${ENDINGS[ending]}` : ''}`);
}

/** Shortcuts as a Mac keyboard names them: Ctrl+K (Strg+K in German) is the command key and K there.
 * The app takes both keys (utils/shortcuts.js); only the written name differs. */
const macKeys = (text) => text.replace(/(?<![A-Za-z])(Ctrl|Strg)\+/g, '\u2318');

/** A help article as a Mac shows it. edits: what differs by more than the word, from help/mac.json: [line, a piece of it,
 * the new piece]; null for the piece: the whole line, "": added at the end. A line that still names Windows tells of a
 * Windows PC and stays as it is. */
export function macHelp(article, edits = []) {
  const lines = article.split('\n');
  for (const [number, piece, text] of edits) {
    const line = lines[number - 1] ?? '';
    lines[number - 1] = piece === null ? text : piece === '' ? line + text : line.replace(piece, () => text);
  }
  return lines.map((line) => (line.includes('Windows') ? line : macKeys(macWords(line)))).join('\n');
}

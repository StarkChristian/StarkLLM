// The app's texts say "PC" ("The answer is made on this PC"). On a Mac they say "Mac" instead: one rule for all texts
// and languages, so no text exists twice and the texts on Windows stay as they are.
// In German, French, Spanish, Italian and Japanese "Mac" fits where "PC" stands ("auf diesem Mac", "ce Mac").
// Arabic, Persian, Chinese and most Turkish texts say "computer" anyway. Turkish endings follow the sound of the word:
// PC'de, but Mac'te. The same rule: frontend/src/i18n/thisComputer.js, backend/app/core/this_computer.py (test/this-computer.test.js compares).
const WORD = /(?<![A-Za-z])PC(s?)(?:'(nizdeki|nizde|deki|den|de|ye))?(?![A-Za-z])/g;
const ENDINGS = { de: 'te', deki: 'teki', den: 'ten', ye: 'e', nizde: 'inizde', nizdeki: 'inizdeki' };

/** A text of the app (not what a user or a document wrote) as a Mac shows it. */
function macWords(text) {
  return text.replace(WORD, (all, many, ending) => `Mac${many}${ending ? `'${ENDINGS[ending]}` : ''}`);
}

module.exports = { macWords };

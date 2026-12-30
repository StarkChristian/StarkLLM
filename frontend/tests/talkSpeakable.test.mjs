// Talk mode and "Read aloud" speak the answer the chat shows, laid out for a voice in code (utils/speakable.js).
// The model is never asked for a shorter answer: every number, amount, date and IBAN must reach the voice as written.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spokenText, spelledIban } from '../src/utils/speakable.js';
import { speechParts } from '../src/utils/speech.js';
import { partsOf } from '../src/utils/playParts.js';

// answers in every UI language: tables (also right to left), lists, native digits, solar, Hijri and Japanese era dates
const LANGUAGES = JSON.parse(fs.readFileSync(new URL('./fixtures/speakable-languages.json', import.meta.url), 'utf8'));

const IBAN = /(?<![\p{L}\p{N}])[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]{4}){2,7}(?:[ \u00a0]?[A-Z0-9]{1,3})?(?![\p{L}\p{N}])/gu;
const NUMBER = /\p{Nd}(?:[\p{Nd}.,:/'’\u066b\u066c-]*\p{Nd})?/gu;

/** The facts of an answer as the chat shows them: IBANs, and every number with its points, commas and dashes.
 *  Program code and web addresses are not read aloud, so they are left out here too. */
function factsOf(markdown) {
  const text = String(markdown)
    .replace(/```[\s\S]*?(?:```|$)/g, ' ')
    .replace(/\]\([^)]*\)/g, ']')
    .replace(/(?:\bhttps?:\/\/|(?<![\p{L}\p{N}@.\/])www\.)\S*[^\s.,;:!?)\]»"'’”]/giu, ' ');
  const ibans = text.match(IBAN) || [];
  const numbers = text.replace(IBAN, ' ').match(NUMBER) || [];
  return { ibans: ibans.map((i) => i.replace(/[ \u00a0]/g, '')), numbers };
}

function assertFactsKept(markdown) {
  const said = spokenText(markdown);
  const { ibans, numbers } = factsOf(markdown);
  const compact = said.replace(/[ ,]/g, '');
  for (const iban of ibans) assert.ok(compact.includes(iban), `IBAN ${iban} is said in full: ${said}`);
  let rest = said;
  for (const number of numbers) {
    const at = rest.indexOf(number);
    assert.ok(at >= 0, `"${number}" is said as written, in its order: ${said}`);
    rest = rest.slice(at + number.length);
  }
  return said;
}

const ANSWERS = {
  table: [
    'Bis Ende des Jahres sind fällig:',
    '',
    '| Was | Betrag | Fällig am |',
    '|---|---:|:---:|',
    '| **Steuerbescheid 2025** | 412,00 EUR | 15.12.2026 |',
    '| Nebenkosten 2025 | 268,40 EUR | 30.11.2026 |',
    '| Kontoführung | 6,90 EUR | ab 01.02.2027 |',
    '',
    'Überweisen Sie die Steuer auf **DE76 6005 0000 0001 2345 67**.',
  ].join('\n'),
  list: [
    '## Was Sie zahlen müssen',
    '',
    '*   **Nebenkostenabrechnung 2025:** 268,40 EUR (fällig am 30.11.2026)',
    '*   **Steuerbescheid 2025:** 412,00 EUR (fällig am 15.12.2026)',
    '- Die neue Bankverbindung der Hausverwaltung ist DE41 6709 0000 0098 7654 32, gültig ab 1. Januar 2027.',
    '1. Dauerauftrag ändern',
    '2. Ab dem 01.01.2027 230,00 EUR statt 235,00 EUR zahlen',
  ].join('\n'),
  numbers: 'Der Zusatzbeitrag steigt von 2,5 % auf 2,9 %. Aktenzeichen 512.38.774190.6, Kundennummer 4400-118-27, '
    + 'Telefon 0621 000 4400, um 08:12 Uhr. 15. Dezember ist der letzte Tag. 6.842,00 EUR sind das Einkommen, nicht die Nachzahlung.',
  english: '**Summary**\n\n| Item | Amount |\n|---|---|\n| Salary (gross, yearly) | 58,000.00 EUR |\n| Start | 1 February 2027 |\n\nSee [the letter](https://example.org/x?id=99).',
  // Persian digits and decimal mark, written as escapes: the amount 412.00 and the date 1405/09/24
  persianDigits: 'Amount \u06f4\u06f1\u06f2\u066b\u06f0\u06f0 EUR by \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f4. Account: DE76 6005 0000 0001 2345 67',
  japanese: '| 項目 | 金額 |\n|---|---|\n| 税金 | 412,00ユーロ |\n\n期限は2026年12月15日です',
};

test('every number, amount, date and IBAN of the answer is said as written', () => {
  for (const [name, answer] of Object.entries(ANSWERS)) {
    const said = assertFactsKept(answer);
    assert.doesNotMatch(said, /\*\*|\|\s|---|##|https?:/, `${name}: no marks of the formatting are read`);
  }
});

test('a table row is one sentence with the names of its columns', () => {
  const said = spokenText(ANSWERS.table);
  assert.match(said, /^Steuerbescheid 2025: Betrag 412,00 EUR, Fällig am 15\.12\.2026\.$/m);
  assert.match(said, /^Kontoführung: Betrag 6,90 EUR, Fällig am ab 01\.02\.2027\.$/m);
  assert.doesNotMatch(said, /Was, Betrag/, 'the first row names the columns and is not read on its own');
  assert.equal(spokenText('| 項目 | 金額 |\n|---|---|\n| 税金 | 412ユーロ |'), '税金\uff1a金額 412ユーロ。', 'the colon of the writing');
  assert.equal(spokenText('| a | | c |\n|---|---|---|\n| x |  | 3 |'), 'x: c 3.', 'an empty cell is left out');
});

test('list items and headings are sentences of their own; a numbered item keeps its number', () => {
  const said = spokenText(ANSWERS.list);
  assert.match(said, /^Was Sie zahlen müssen\.$/m);
  assert.match(said, /^Nebenkostenabrechnung 2025: 268,40 EUR \(fällig am 30\.11\.2026\)\.$/m);
  assert.match(said, /^1\. Dauerauftrag ändern\.$/m);
  assert.equal(spokenText('- **Wichtig:**'), 'Wichtig:', 'no second mark after a colon');
  assert.equal(spokenText('15. Dezember: letzter Tag'), '15. Dezember: letzter Tag.', 'a date at the start of a line stays');
});

test('an IBAN is spelled in its groups of four', () => {
  assert.equal(spelledIban('DE48 6709 0000 0012 3456 78'), 'D E 4 8, 6 7 0 9, 0 0 0 0, 0 0 1 2, 3 4 5 6, 7 8');
  assert.equal(spelledIban('LT353250012345678901'), 'L T 3 5, 3 2 5 0, 0 1 2 3, 4 5 6 7, 8 9 0 1');
  assert.match(spokenText('IBAN: DE41 6709 0000 0098 7654 32.'), /^IBAN: D E 4 1, 6 7 0 9, 0 0 0 0, 0 0 9 8, 7 6 5 4, 3 2\.$/);
  assert.equal(spokenText('Ein Wort wie ABCD1234 bleibt.'), 'Ein Wort wie ABCD1234 bleibt.');
});

test('while the answer is written, the parts already read never change', async () => {
  const all = [...Object.entries(ANSWERS), ...Object.entries(LANGUAGES).flatMap(([l, list]) => list.map((a, i) => [`${l} ${i}`, a]))];
  for (const [name, answer] of all) {
    const final = speechParts(spokenText(answer), 20, 60);
    for (let end = 1; end < answer.length; end += 1) {
      const now = speechParts(spokenText(answer.slice(0, end)), 20, 60);
      for (let n = 0; n < now.length - 1; n += 1) {
        assert.equal(now[n], final[n], `${name}: part ${n} after ${end} signs is the part read at the end`);
      }
    }
  }
  // the reader in Talk mode takes a part only when the next one has begun, or the answer is finished
  const parts = partsOf(() => ({ content: ANSWERS.table, writing: false }), new AbortController().signal);
  assert.equal(await parts(0), speechParts(spokenText(ANSWERS.table))[0]);
});

test('in every UI language every fact is said as written, and no sentence gets a second end mark', () => {
  assert.deepEqual(Object.keys(LANGUAGES).sort(), ['ar', 'de', 'en', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh']);
  for (const [language, answers] of Object.entries(LANGUAGES)) {
    for (const answer of answers) {
      const said = assertFactsKept(answer);
      assert.doesNotMatch(said, /[!?\u2026:;\u3002\uff01\uff1f\uff1a\u061f\u0964]\.$/mu, `${language}: ${said}`);
      assert.doesNotMatch(said, /\*\*|\|/, `${language}: no marks of the formatting`);
    }
  }
  const persian = spokenText(LANGUAGES.fa[0]).split('\n')[0];
  assert.ok(persian.includes('\u060c '), 'a Persian row is joined with the Persian comma');
  assert.match(spokenText(LANGUAGES.hi[1]), /\u0964$/m, 'a Hindi sentence keeps its own full stop');
});

test('a web address that starts with www. is not read either, and the sentence still ends', () => {
  // the Mac Talk check of 30 Dec 2026: "www.example.org" was read aloud letter by letter
  assert.equal(spokenText('Details: www.example.org.'), 'Details:  .');
  assert.equal(spokenText('See WWW.Stadt-Aachen.de/abfall) and call.'), 'See  ) and call.');
  assert.equal(spokenText('Visit https://example.org/a?x=1, then call.'), 'Visit  , then call.');
  assert.equal(spokenText('Write to info@www-post.de'), 'Write to info@www-post.de', 'an e-mail address stays');
  assert.equal(spokenText('awww.'), 'awww.', 'only a word that starts with www.');
  assert.equal(spokenText('Contract K-123 from www.amt.de: 120,00 EUR.'), 'Contract K-123 from  : 120,00 EUR.', 'the facts stay');
});

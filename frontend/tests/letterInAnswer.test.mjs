// The letter inside an answer of the chat (stranger test 2.8.4): Word and PDF of an answer that is a letter gave the
// question and the remarks of the app too. The letter alone is found by rule: salutation to closing and name.
import test from 'node:test';
import assert from 'node:assert/strict';
import { letterInAnswer } from '../src/utils/letterInAnswer.js';

const WITH_NOTES = (letter) => `Gladly, here is the letter:\n\n${letter}\n\nLet me know if you want changes.`;

// every language: salutation, a body line, closing, a name; the model's own sentences stay outside
const LETTERS = {
  en: ['Dear Sir or Madam,', 'Yours faithfully,', 'John Smith'],
  de: ['Sehr geehrte Damen und Herren,', 'Mit freundlichen Gr\u00fc\u00dfen', 'Max Mustermann'],
  es: ['Estimados se\u00f1ores:', 'Atentamente,', 'Ana Garc\u00eda'],
  fr: ['Madame, Monsieur,', 'Je vous prie d\u2019agr\u00e9er, Madame, Monsieur, l\u2019expression de mes salutations distingu\u00e9es.', 'Marie Dupont'],
  it: ['Gentili Signori,', 'Distinti saluti', 'Luca Rossi'],
  tr: ['Say\u0131n Yetkili,', 'Sayg\u0131lar\u0131mla,', 'Ay\u015fe Y\u0131lmaz'],
  zh: ['\u5c0a\u656c\u7684\u5148\u751f/\u5973\u58eb\uff1a', '\u6b64\u81f4', '\u5f20\u4f1f'],
  ja: ['\u7530\u4e2d\u69d8', '\u656c\u5177', '\u5c71\u7530\u592a\u90ce'],
  ar: ['\u0627\u0644\u0633\u064a\u062f \u0627\u0644\u0645\u062d\u062a\u0631\u0645\u060c', '\u062a\u0641\u0636\u0644\u0648\u0627 \u0628\u0642\u0628\u0648\u0644 \u0641\u0627\u0626\u0642 \u0627\u0644\u0627\u062d\u062a\u0631\u0627\u0645\u060c', '\u0623\u062d\u0645\u062f \u0639\u0644\u064a'],
  fa: ['\u062c\u0646\u0627\u0628 \u0622\u0642\u0627\u06cc \u0645\u062d\u062a\u0631\u0645\u060c', '\u0628\u0627 \u0627\u062d\u062a\u0631\u0627\u0645', '\u0639\u0644\u06cc \u0631\u0636\u0627\u06cc\u06cc'],
};

for (const [lang, [salutation, closing, name]] of Object.entries(LETTERS)) {
  test(`a letter in ${lang} is found, without the sentences before and after it`, () => {
    const letter = `${salutation}\n\nBody line of the letter number one.\n\n${closing}\n\n${name}`;
    const found = letterInAnswer(WITH_NOTES(letter));
    assert.ok(found, 'letter found');
    assert.equal(found.text, letter);
    assert.equal(found.lang, lang);
    assert.ok(!/Gladly|Let me know/.test(found.text));
  });
}

test('the subject line above the salutation belongs to the letter and names the file', () => {
  const found = letterInAnswer('Sure.\n\n**Betreff: K\u00fcndigung des Vertrags**\n\nSehr geehrte Damen und Herren,\n\nich k\u00fcndige.\n\nMit freundlichen Gr\u00fc\u00dfen\nMax Mustermann\n\nSagen Sie Bescheid, wenn etwas fehlt.');
  assert.equal(found.subject, 'K\u00fcndigung des Vertrags');
  assert.match(found.text, /^Betreff: K\u00fcndigung des Vertrags\n\nSehr geehrte/);
  assert.match(found.text, /Max Mustermann$/);
});

test('markdown marks, quotes and code fences around the letter are dropped', () => {
  const found = letterInAnswer('```\n> **Dear Sir or Madam,**\n>\n> I write about the lease.\n>\n> Kind regards,\n>\n> Jane Doe\n```');
  assert.equal(found.text, 'Dear Sir or Madam,\n\nI write about the lease.\n\nKind regards,\n\nJane Doe');
});

test('an address under the name is kept, a sentence of the model under it is not', () => {
  const found = letterInAnswer('Dear Mr Brown,\n\nPlease repair the heating.\n\nSincerely,\n\nJane Doe\n12 Oak Street\nLondon\nI hope this helps you to write to him quickly.');
  assert.match(found.text, /Jane Doe\n12 Oak Street\nLondon$/);
});

// counter cases: nothing that is no letter is cut out
test('an answer with no letter gives nothing', () => {
  assert.equal(letterInAnswer('The notice period is three months. Dear reader, that is all.'), null);
  assert.equal(letterInAnswer(''), null);
  assert.equal(letterInAnswer(null), null);
});

test('a salutation without a closing, or a closing without a salutation, is no letter', () => {
  assert.equal(letterInAnswer('Dear Sir or Madam,\n\nthe text goes on and on.'), null);
  assert.equal(letterInAnswer('The landlord wrote the lease.\n\nKind regards,\n\nJane'), null);
});

test('two letters in one answer are not guessed: the ordinary export stays', () => {
  const one = 'Dear A,\n\ntext\n\nKind regards,\n\nJane';
  assert.equal(letterInAnswer(`${one}\n\nOr shorter:\n\n${one}`), null);
});

test('an answer about a letter is no letter', () => {
  assert.equal(letterInAnswer('The letter starts with "Dear Sir or Madam," and ends with "Kind regards".'), null);
});

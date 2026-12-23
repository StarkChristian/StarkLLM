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
  pt: ['Prezados senhores,', 'Atenciosamente,', 'Ana Souza'],
  ru: ['\u0423\u0432\u0430\u0436\u0430\u0435\u043c\u044b\u0435 \u0433\u043e\u0441\u043f\u043e\u0434\u0430,', '\u0421 \u0443\u0432\u0430\u0436\u0435\u043d\u0438\u0435\u043c,', '\u0418\u0432\u0430\u043d \u041f\u0435\u0442\u0440\u043e\u0432'],
  hi: ['\u0906\u0926\u0930\u0923\u0940\u092f \u092e\u0939\u094b\u0926\u092f,', '\u092d\u0935\u0926\u0940\u092f,', '\u0930\u093e\u092e \u0936\u0930\u094d\u092e\u093e'],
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

test('a Hindi letter starts at its addressee ("\u0938\u0947\u0935\u093e \u092e\u0947\u0902") and keeps its subject', () => {
  const letter = '\u0938\u0947\u0935\u093e \u092e\u0947\u0902,\n\u0936\u093e\u0916\u093e \u092a\u094d\u0930\u092c\u0902\u0927\u0915,\n\u092d\u093e\u0930\u0924\u0940\u092f \u092c\u0948\u0902\u0915, \u0926\u093f\u0932\u094d\u0932\u0940\n\n\u0935\u093f\u0937\u092f: \u0916\u093e\u0924\u093e \u092c\u0902\u0926 \u0915\u0930\u0928\u0947 \u0915\u0947 \u0932\u093f\u090f \u0906\u0935\u0947\u0926\u0928\n\n\u092e\u0939\u094b\u0926\u092f,\n\n\u092e\u0948\u0902 \u0905\u092a\u0928\u093e \u092c\u091a\u0924 \u0916\u093e\u0924\u093e \u092c\u0902\u0926 \u0915\u0930\u0928\u093e \u091a\u093e\u0939\u0924\u093e \u0939\u0942\u0901\u0964\n\n\u092d\u0935\u0926\u0940\u092f,\n\u0930\u093e\u092e \u0936\u0930\u094d\u092e\u093e';
  const found = letterInAnswer(`\u091c\u093c\u0930\u0942\u0930, \u092f\u0939 \u0930\u0939\u093e \u092a\u0924\u094d\u0930:\n\n${letter}\n\n\u0905\u0917\u0930 \u0915\u0941\u091b \u092c\u0926\u0932\u0928\u093e \u0939\u094b \u0924\u094b \u092c\u0924\u093e\u0907\u090f\u0964`);
  assert.ok(found, 'letter found');
  assert.equal(found.text, letter);
  assert.equal(found.lang, 'hi');
  assert.equal(found.subject, '\u0916\u093e\u0924\u093e \u092c\u0902\u0926 \u0915\u0930\u0928\u0947 \u0915\u0947 \u0932\u093f\u090f \u0906\u0935\u0947\u0926\u0928');
});

test('a Hindi body line that begins with "\u0938\u093e\u0926\u0930" is no closing', () => {
  const letter = '\u0906\u0926\u0930\u0923\u0940\u092f \u092e\u0939\u094b\u0926\u092f,\n\n\u0938\u093e\u0926\u0930 \u0928\u093f\u0935\u0947\u0926\u0928 \u0939\u0948 \u0915\u093f \u092e\u0947\u0930\u093e \u0916\u093e\u0924\u093e \u092c\u0902\u0926 \u0915\u0930 \u0926\u0947\u0902\u0964\n\n\u0927\u0928\u094d\u092f\u0935\u093e\u0926\n\n\u0930\u093e\u092e \u0936\u0930\u094d\u092e\u093e';
  const found = letterInAnswer(letter);
  assert.equal(found.text, letter);
});

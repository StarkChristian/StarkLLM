// 2.8.3: find in this chat (Ctrl+F), in every script (utils/chatFind.js, components/ChatFind.jsx)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BREAK, firstHit, fold, isFindKey, matches } from '../src/utils/chatFind.js';

const words = (source, query) => matches(source, query).map(([a, b]) => source.slice(a, b));

test('small and capital letters, accents, sharp s, the Turkish i', () => {
  assert.deepEqual(words('Der Betrag: 240 Euro. betrag', 'BETRAG'), ['Betrag', 'betrag']);
  assert.deepEqual(words('Réponse à l’élève', "l'eleve"), ['l’élève']);
  assert.deepEqual(words('Straße, STRASSE', 'strasse'), ['Straße', 'STRASSE']);
  assert.deepEqual(words('İstanbul ve ısı', 'istanbul'), ['İstanbul']);
  assert.deepEqual(words('İstanbul ve ısı', 'ısı'), ['ısı']);
});

test('Persian and Arabic: either keyboard, vowel signs, joiners, either digits', () => {
  // "book" with the Arabic kaf, searched with the Persian one, and "Persian" with either yeh
  assert.equal(matches('\u0643\u062a\u0627\u0628', '\u06a9\u062a\u0627\u0628').length, 1);
  assert.equal(matches('\u0641\u0627\u0631\u0633\u064a', '\u0641\u0627\u0631\u0633\u06cc').length, 1);
  // "I go" with the joiner, typed without it
  assert.equal(matches('\u0645\u06cc\u200c\u0631\u0648\u0645', '\u0645\u06cc\u0631\u0648\u0645').length, 1);
  // "book" with vowel signs
  assert.equal(matches('\u0643\u0650\u062a\u064e\u0627\u0628', '\u0643\u062a\u0627\u0628').length, 1);
  assert.deepEqual(words('\u0645\u0628\u0644\u063a \u06f2\u06f4\u06f0 \u06cc\u0648\u0631\u0648', '240'), ['\u06f2\u06f4\u06f0']);
  assert.deepEqual(words('\u0662\u0664\u0660', '\u06f2\u06f4\u06f0'), ['\u0662\u0664\u0660']);
  // an amount between direction marks
  assert.deepEqual(words('\u2066240\u2069 Euro', '240 euro'), ['240\u2069 Euro']);
});

test('Chinese and Japanese: found inside a sentence, wide letters too, a voiced sound stays its own letter', () => {
  assert.deepEqual(words('\u8acb\u6c42\u66f8\u306e\u91d1\u984d\u306f\uff12\uff14\uff10\u5186\u3067\u3059', '240\u5186'), ['\uff12\uff14\uff10\u5186']);
  assert.deepEqual(words('\u5408\u540c\u5728\u5341\u4e8c\u6708\u5230\u671f\u3002', '\u5341\u4e8c\u6708'), ['\u5341\u4e8c\u6708']);
  assert.equal(matches('\u304c', '\u304b').length, 0);
});

test('spaces and line ends count as one space; nothing is found across two paragraphs; an emoji does not shift it', () => {
  assert.deepEqual(words('zwei\n  Wörter', 'zwei wörter'), ['zwei\n  Wörter']);
  assert.equal(matches(`zwei${BREAK}Wörter`, 'zwei Wörter').length, 0);
  assert.deepEqual(words('\u{1F600}\u{1F600} Frist', 'frist'), ['Frist']);
  assert.deepEqual(words('a \u{1F600}', '\u{1F600}'), ['\u{1F600}']);
  assert.deepEqual(matches('abc', '  '), []);
  assert.deepEqual(matches('a.c abc', 'a.c').length, 1); // no pattern language
  assert.equal(fold('  x').text, 'x');
});

test('hits do not lie over each other; it begins at the view', () => {
  assert.deepEqual(matches('aaaa', 'aa'), [[0, 2], [2, 4]]);
  assert.equal(firstHit([-900, -20, 40, 500], 0), 2);
  assert.equal(firstHit([-900, -20], 0), 1);
  assert.equal(firstHit([], 0), -1);
});

test('Ctrl+F by the key, also while the keyboard writes another script', () => {
  const key = (k, code, extra = {}) => isFindKey({ key: k, code, ctrlKey: true, metaKey: false, altKey: false, shiftKey: false, ...extra });
  assert.equal(key('f', 'KeyF'), true);
  assert.equal(key('\u0628', 'KeyF'), true);                 // Persian layout
  assert.equal(key('u', 'KeyF'), false);                     // Dvorak: another letter on that key
  assert.equal(key('f', 'KeyF', { ctrlKey: false }), false);
  assert.equal(key('f', 'KeyF', { ctrlKey: false, metaKey: true }), true);
  assert.equal(key('F', 'KeyF', { shiftKey: true }), false);
});

test('the chat has the bar and its button; moving goes through the shared scrolling', () => {
  const read = (f) => readFileSync(new URL(`../src/components/${f}`, import.meta.url), 'utf8');
  assert.match(read('ChatArea.jsx'), /<ChatFind follow=\{follow\}/);
  assert.match(read('ChatArea.jsx'), /onClick=\{openFind\}/);
  assert.match(read('ChatFind.jsx'), /scrollToElement\(box, range, \{ center: true \}\)/);
});

test('a new chat closes the bar: it does not come back with the first question and take the keyboard', () => {
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /useEffect\(\(\) => \{ if \(isWelcomeState\) setFinding\(false\); \}, \[isWelcomeState\]\);/);
});

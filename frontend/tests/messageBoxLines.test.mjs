// The message box in the Persian and Arabic UI (owner, 7 Dec 2026: "the RTL/LTR order of the message box is wrong").
// A textarea has one direction for all its lines and unicode-bidi: plaintext looks only at each line's first letter:
// a Persian or Arabic line that starts with "StarkLLM" and an English line below it could not both read right
// ("?How do I install it on Windows" in the Persian UI). The box now shows such a line with an invisible direction
// mark in front; the text that is kept and sent has no marks. Persian and Arabic are written as \u escapes: only the
// translation files hold Arabic script (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { LRM, RLM, lineMark, withLineMarks, withoutLineMarks, plainIndex, shownIndex, textDirection } from '../src/utils/bidi.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (rel) => fs.readFileSync(path.join(SRC, rel), 'utf8');

const QM = '\u061f';
// Persian: "how do I install StarkLLM?"
const FA = `StarkLLM \u0631\u0627 \u0686\u0637\u0648\u0631 \u0646\u0635\u0628 \u06a9\u0646\u0645${QM}`;
// Arabic: "how do I install it?"
const AR = `StarkLLM \u0643\u064a\u0641 \u0623\u062b\u0628\u062a\u0647${QM}`;
const EN = 'How do I install it on Windows?';
const FA_PLAIN = `\u0646\u0627\u0645\u0647 \u0631\u0627 \u062e\u0644\u0627\u0635\u0647 \u06a9\u0646.`;

// the direction the browser gives a line under unicode-bidi: plaintext: its first strong character (a mark counts)
const browserLine = (line) => {
  for (const ch of line) {
    if (ch === RLM || /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]/.test(ch)) return 'rtl';
    if (ch === LRM || /\p{L}/u.test(ch)) return 'ltr';
  }
  return '';
};

test('every line of the box reads in the direction of its own words, also when the lines differ', () => {
  for (const ui of ['rtl', 'ltr']) {
    for (const text of [`${FA}\n${EN}`, `${AR}\n${EN}`, `${EN}\n${FA}`, `${FA_PLAIN}\n${EN}`, FA, AR, EN, `${FA}\n\n${AR}\n12`]) {
      for (const line of withLineMarks(text, ui).split('\n')) {
        const own = textDirection(withoutLineMarks(line), ui);
        if (own) assert.equal(browserLine(line), own, `${ui}: ${JSON.stringify(line)}`);
      }
    }
  }
});

test('only a line whose first word has the other direction gets a mark', () => {
  assert.equal(lineMark(FA, 'rtl'), RLM);
  assert.equal(lineMark(AR, 'rtl'), RLM);
  assert.equal(lineMark(EN, 'rtl'), '');
  assert.equal(lineMark(FA_PLAIN, 'rtl'), '');
  assert.equal(lineMark('StarkLLM', 'rtl'), '');
  assert.equal(lineMark(`\u0686\u0637\u0648\u0631 is the Persian word for how.`, 'rtl'), LRM);
  assert.equal(lineMark('', 'rtl'), '');
  assert.equal(withLineMarks(`${FA}\n${EN}`, 'rtl'), `${RLM}${FA}\n${EN}`);
  assert.equal(withLineMarks('', 'rtl'), '');
});

test('the text that is kept and sent has no marks; the caret keeps its place', () => {
  const text = `${FA}\n${EN}\n${AR}`;
  const shown = withLineMarks(text, 'rtl');
  assert.equal(withoutLineMarks(shown), text);
  assert.equal(shown.length, text.length + 2);
  // every place in the text and back
  for (let i = 0; i <= text.length; i += 1) assert.equal(plainIndex(shown, shownIndex(text, 'rtl', i)), i);
  // a caret at the start of a marked line stands after its mark
  assert.equal(shownIndex(text, 'rtl', 0), 1);
  const third = text.lastIndexOf('\n') + 1;
  assert.equal(shown[shownIndex(text, 'rtl', third) - 1], RLM);
  assert.equal(withoutLineMarks(`a${RLM}b`), `a${RLM}b`); // a mark inside a line is the user's own
});

test('the message box shows the marked text and keeps only the plain one', () => {
  const bar = read('components/InputBar.jsx');
  assert.match(bar, /const shown = withLineMarks\(text, uiDir\)/);
  assert.match(bar, /if \(el\.value !== shown\) el\.value = shown;/);
  assert.match(bar, /onChange=\{typeText\}/);
  assert.match(bar, /let next = withoutLineMarks\(raw\)/);
  assert.doesNotMatch(bar, /value=\{(text|shown)\}/, 'the box keeps its own value: keys without a pause do not wait for React');
  // with text every line keeps its own direction; the placeholder takes the direction of its first letter, one line
  assert.match(bar, /\$\{typed\.dir \? styles\.perLine : ''\}/);
  const css = read('components/InputBar.module.css');
  assert.match(css, /\.textarea\.perLine \{\s*unicode-bidi: plaintext;/);
  assert.match(css, /\.textarea::placeholder \{[^}]*unicode-bidi: plaintext;[^}]*white-space: nowrap;/);
});

test('search fields take the direction of what is typed: an English search in the Persian UI reads left to right', async () => {
  const { inputDirection } = await import('../src/utils/bidi.js');
  const saved = globalThis.document;
  globalThis.document = { documentElement: { dir: 'rtl' } };
  try {
    assert.equal(inputDirection('How does StarkLLM work?'), 'ltr');
    assert.equal(inputDirection(FA), 'rtl');
    assert.equal(inputDirection(AR), 'rtl');
    assert.equal(inputDirection(''), undefined); // empty: the page's direction, for the placeholder
    assert.equal(inputDirection('2026'), undefined);
  } finally {
    if (saved === undefined) delete globalThis.document; else globalThis.document = saved;
  }
  const fields = [
    ['components/Sidebar.jsx', 'chatSearchQuery'],
    ['components/GlobalSearch.jsx', 'query'],
    ['components/DocumentManager.jsx', 'searchQuery'],
    ['components/DocumentViewerModal.jsx', 'searchQuery'],
    ['components/KnowledgeBase.jsx', 'docSearch'],
    ['components/KnowledgeBase.jsx', 'search'],
    ['components/PromptTemplateModal.jsx', 'searchQuery'],
  ];
  for (const [file, value] of fields) {
    assert.match(read(file), new RegExp(String.raw`value=\{${value}\}\s*dir=\{inputDirection\(${value}\)\}`), file);
  }
  // the search icon and the clear button of the document list keep their room in both directions
  assert.match(read('components/DocumentManager.jsx'), /paddingInline: '30px'/);
});

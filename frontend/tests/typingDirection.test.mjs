// Mixed directions while typing (owner, 2.7.0 rc6: "RTL and LTR get mixed up while writing prompts") and the
// buttons of the model comparison (the second one was an empty white box). Persian and Arabic are written as \u
// escapes: only the translation files hold Arabic script (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import MarkdownIt from 'markdown-it';
import { firstStrong, wordDirections, textDirection, boxDirection, paragraphDirections, splitAround } from '../src/utils/bidi.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (rel) => fs.readFileSync(path.join(SRC, rel), 'utf8');

// Persian words
const CHETOR = '\u0686\u0637\u0648\u0631'; // how
const KAR = '\u06a9\u0627\u0631'; // work
const MIKONAD = '\u0645\u06cc\u200c\u06a9\u0646\u062f'; // does (with a zero-width non-joiner)
const QM = '\u061f'; // Arabic question mark
const FAKTOR = '\u0641\u0627\u06a9\u062a\u0648\u0631'; // invoice
const RA = '\u0631\u0627';
const TA = '\u062a\u0627';
const DECEMBER = '\u062f\u0633\u0627\u0645\u0628\u0631';
const BEPARDAZ = '\u0628\u067e\u0631\u062f\u0627\u0632'; // pay
const AYA = '\u0622\u06cc\u0627';
const FILE = '\u0641\u0627\u06cc\u0644';
const KAMEL = '\u06a9\u0627\u0645\u0644';
const AST = '\u0627\u0633\u062a';
const NAME = '\u0646\u0627\u0645\u0647'; // letter
const KHOLASE = '\u062e\u0644\u0627\u0635\u0647';
const KON = '\u06a9\u0646';
// Arabic
const KAYFA = '\u0643\u064a\u0641';
const YAMAL = '\u064a\u0639\u0645\u0644';

const caseA = `${FAKTOR} Sampleton Water ${RA} ${TA} 12 ${DECEMBER} ${BEPARDAZ}${QM}`;
const caseB = `StarkLLM ${CHETOR} ${KAR} ${MIKONAD}${QM}`;
const caseC = `${AYA} ${FILE} report_final-2026.pdf ${KAMEL} ${AST}${QM}`;
const caseD = `${NAME} ${RA} ${KHOLASE} ${KON}.\nPlease answer in English.`;
const caseE = `StarkLLM ${KAYFA} ${YAMAL}${QM}`;
const caseF = 'What does the letter say?';

test('firstStrong looks at letters only: digits, Persian digits and punctuation do not decide', () => {
  assert.equal(firstStrong(caseB), 'ltr');
  assert.equal(firstStrong(`12 ${DECEMBER}`), 'rtl');
  assert.equal(firstStrong('\u06f1\u06f2 ' + 'abc'), 'ltr'); // Persian digits are no letters
  assert.equal(firstStrong('12 ?!'), '');
  assert.equal(firstStrong(''), '');
  assert.equal(firstStrong(null), '');
});

test('words count by their first letter; a file name is one word', () => {
  assert.deepEqual(wordDirections(caseC), { rtl: 4, ltr: 1 });
  assert.deepEqual(wordDirections(caseB), { rtl: 3, ltr: 1 });
});

test('a Persian prompt with a Latin name in front reads right to left (plain dir="auto" made it left to right)', () => {
  assert.equal(textDirection(caseB, 'rtl'), 'rtl');
  assert.equal(textDirection(caseE, 'rtl'), 'rtl');
  // also in the English UI: most of its words are Persian
  assert.equal(textDirection(caseB, 'ltr'), 'rtl');
});

test('test cases of the owner: Persian with an English name, a number, a file name; English in the Persian UI', () => {
  assert.equal(textDirection(caseA, 'rtl'), 'rtl');
  assert.equal(textDirection(caseC, 'rtl'), 'rtl');
  assert.equal(textDirection(caseD, 'rtl'), 'rtl');
  assert.equal(textDirection(caseF, 'rtl'), 'ltr');
  assert.equal(textDirection(`Translate ${CHETOR} into English please`, 'rtl'), 'ltr'); // mainly Latin
});

test('Arabic and Persian UI: right to left unless mainly Latin; other UIs: most words, a tie by the first letter', () => {
  assert.equal(textDirection(`StarkLLM ${CHETOR}`, 'rtl'), 'rtl');
  // while typing case (a): one Persian word and two English ones stay right to left, no flicker
  assert.equal(textDirection(`${FAKTOR} Sampleton Water`, 'rtl'), 'rtl');
  assert.equal(textDirection(`${FAKTOR} Sampleton Water bill`, 'rtl'), 'ltr'); // three to one: mainly Latin
  assert.equal(textDirection('StarkLLM', 'rtl'), 'ltr');
  assert.equal(textDirection(`StarkLLM ${CHETOR}`, 'ltr'), 'ltr');
  assert.equal(textDirection(`${FAKTOR} Sampleton Water`, 'ltr'), 'ltr');
  assert.equal(textDirection(`${CHETOR} StarkLLM`, 'ltr'), 'rtl');
  assert.equal(textDirection('12 + 3 = ?', 'rtl'), '');
  assert.equal(textDirection('', 'rtl'), '');
});

test('the direction follows the typing, word by word', () => {
  const steps = ['StarkLLM', `StarkLLM ${CHETOR}`, `StarkLLM ${CHETOR} ${KAR}`, caseB].map((s) => textDirection(s, 'rtl'));
  assert.deepEqual(steps, ['ltr', 'rtl', 'rtl', 'rtl']);
  const words = caseA.split(' ');
  const typingA = words.map((_, k) => textDirection(words.slice(0, k + 1).join(' '), 'rtl'));
  assert.deepEqual([...new Set(typingA)], ['rtl']);
});

test('the message box: each line keeps its own direction only when its first letter agrees with its words', () => {
  // a Persian line and an English line: each its own (unicode-bidi: plaintext), the box right to left
  assert.deepEqual(boxDirection(caseD, 'rtl'), { dir: 'rtl', perLine: true });
  // a Persian line that starts with "StarkLLM": the whole box right to left, not line by line
  assert.deepEqual(boxDirection(caseB, 'rtl'), { dir: 'rtl', perLine: false });
  assert.deepEqual(boxDirection(`${caseB}\n${NAME} ${RA} ${KHOLASE} ${KON}.`, 'rtl'), { dir: 'rtl', perLine: false });
  // this mix is right to left as a whole (not mainly Latin); the box shows each line in its own direction, the
  // Persian line with a mark in front (messageBoxLines.test.mjs)
  assert.deepEqual(boxDirection(`${caseB}\nPlease answer in English.`, 'rtl'), { dir: 'rtl', perLine: false });
  assert.deepEqual(boxDirection(caseF, 'rtl'), { dir: 'ltr', perLine: true });
  assert.deepEqual(boxDirection('', 'rtl'), { dir: '', perLine: false });
  assert.deepEqual(boxDirection('123', 'rtl'), { dir: '', perLine: false });
});

test('markdown: a paragraph with a word of the other direction in front gets dir, the others keep plaintext', () => {
  const md = paragraphDirections(new MarkdownIt(), 'rtl');
  assert.equal(md.render(caseB).trim(), `<p dir="rtl">${caseB}</p>`);
  assert.equal(md.render(caseA).trim(), `<p>${caseA}</p>`); // its first letter is already right
  assert.equal(md.render(caseF).trim(), `<p>${caseF}</p>`);
  // tight list: the list item takes it; heading and table cell too
  const list = md.render(`- ${caseB}\n- ${caseF}`);
  assert.ok(list.includes(`<li dir="rtl">${caseB}</li>`), list);
  assert.ok(list.includes(`<li>${caseF}</li>`), list);
  assert.match(md.render(`# ${caseB}`), /<h1 dir="rtl">/);
  // an English paragraph with a Persian word in front, in the Persian UI
  assert.match(md.render(`${CHETOR} is the Persian word for how.`), /<p dir="ltr">/);
});

test('the bubbles, the chat titles and the message box use the same rule', () => {
  const chat = read('components/ChatArea.jsx');
  assert.match(chat, /answerDirections\(md\)/);
  assert.match(chat, /const bubbleDir = textDirection\(msg\.content, pageDirection\(\)\)/);
  assert.match(read('index.css'), /\.bidi-text :is\(p, li, h1, h2, h3, h4, h5, h6, blockquote, td, th, ul, ol, table\)\[dir\] \{ unicode-bidi: isolate; \}/);
  assert.match(read('components/Sidebar.jsx'), /className=\{styles\.chatName\} dir=\{chat\.title && chat\.title !== 'New Chat' \? \(textDirection\(chat\.title, pageDirection\(\)\)/);
  const bar = read('components/InputBar.jsx');
  assert.match(bar, /const uiDir = pageDirection\(\);\s*const typed = boxDirection\(text, uiDir\)/);
  assert.match(bar, /styles\.perLine/);
});

test('splitAround puts a value between the two halves of a translation', () => {
  assert.deepEqual(splitAround('Keep the first answer ({model})', 'model'), ['Keep the first answer (', ')']);
  assert.deepEqual(splitAround('\u4fdd\u7559\u7b2c\u4e8c\u4e2a\u56de\u7b54\uff08{model}\uff09', 'model'), ['\u4fdd\u7559\u7b2c\u4e8c\u4e2a\u56de\u7b54\uff08', '\uff09']);
  assert.deepEqual(splitAround('No value', 'model'), ['No value', '']);
});

test('model comparison: both buttons have a text in every UI language, the model name in <bdi>', () => {
  const chat = read('components/ChatArea.jsx');
  assert.match(chat, /withModel\(t\('Keep the first answer \(\{model\}\)'\), msg\.compare\.primaryModel\)/);
  assert.match(chat, /withModel\(t\('Keep the second answer \(\{model\}\)'\), msg\.compare\.model\)/);
  assert.match(chat, /<bdi>\{model\}<\/bdi>/);
  assert.doesNotMatch(chat, /t\('Keep this answer'\)/);
  const codes = fs.readdirSync(path.join(SRC, 'i18n')).filter((f) => /^[a-z]{2}\.json$/.test(f));
  assert.ok(codes.length >= 9);
  for (const f of codes) {
    const dict = JSON.parse(read(`i18n/${f}`));
    for (const key of ['Keep the first answer ({model})', 'Keep the second answer ({model})', 'Keep the second answer']) {
      assert.ok(dict[key] && dict[key].trim(), `${f}: ${key}`);
      if (key.includes('{model}')) assert.ok(dict[key].includes('{model}'), `${f}: ${key} without {model}`);
    }
    assert.notEqual(dict['Keep the second answer ({model})'], dict['Keep the first answer ({model})'], f);
  }
});

// WCAG contrast of the second button: text --on-accent (a11y.css) on --accent (index.css), in every theme
const hex = (h) => h.replace('#', '').match(/../g).map((x) => parseInt(x, 16) / 255);
const lum = (h) => {
  const [r, g, b] = hex(h).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('model comparison: the second button uses the accent ink of each theme, 4.5:1 or more everywhere', () => {
  const css = read('components/ChatArea.module.css');
  assert.match(css, /\.compareButtons button\.comparePrimary \{[^}]*background: var\(--accent[^}]*color: var\(--on-accent, #fff\)/);
  assert.doesNotMatch(css, /comparePrimary \{[^}]*color: #fff;/);
  assert.match(css, /\.compareButtons button \{[^}]*color: var\(--text-primary/);

  const index = read('index.css');
  const accents = {};
  const rootAccent = index.match(/:root \{[^}]*?--accent:\s*(#[0-9a-f]{6})/i)[1];
  accents.dark = rootAccent;
  for (const m of index.matchAll(/\[data-theme="([\w-]+)"\] \{([^}]*)\}/g)) {
    const a = m[2].match(/--accent:\s*(#[0-9a-f]{6})/i);
    if (a) accents[m[1]] = a[1];
  }
  // the themes of index.css (Liquid Glass removed in 2.8); the ones of themes-extra.css: tests/themeRules.test.mjs
  assert.ok(Object.keys(accents).length >= 12, Object.keys(accents).join(','));
  const a11y = read('a11y.css');
  const dark = a11y.match(/((?:\[data-theme="[\w-]+"\],?\s*)+)\{ --on-accent: (#[0-9a-f]{6}); \}/i);
  const darkThemes = new Set([...dark[1].matchAll(/"([\w-]+)"/g)].map((m) => m[1]));
  for (const [theme, accent] of Object.entries(accents)) {
    const ink = darkThemes.has(theme) ? dark[2] : '#ffffff';
    assert.ok(contrast(ink, accent) >= 4.5, `${theme}: ${ink} on ${accent} is ${contrast(ink, accent).toFixed(2)}:1`);
  }
});

test('the counter under the message box is in the UI language, singular and plural, each part isolated', () => {
  const bar = read('components/InputBar.jsx');
  assert.doesNotMatch(bar, /\} chars|\} tokens</);
  assert.match(bar, /isSingular\(text\.length, language\(\)\) \? t\('\{count\} character', \{ count: text\.length \}\) : t\('\{count\} characters', \{ count: text\.length \}\)/);
  assert.match(bar, /<bdi>\{isSingular\(estimatedTokens, language\(\)\) \? t\('~\{count\} token'/);
  const codes = fs.readdirSync(path.join(SRC, 'i18n')).filter((f) => /^[a-z]{2}\.json$/.test(f));
  for (const f of codes) {
    const dict = JSON.parse(read(`i18n/${f}`));
    for (const key of ['{count} character', '{count} characters', '~{count} token', '~{count} tokens']) {
      assert.ok(dict[key] && dict[key].includes('{count}'), `${f}: ${key}`);
    }
  }
});

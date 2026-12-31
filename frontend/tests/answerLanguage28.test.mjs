// 2.8, owner on Topol (final 2.8.0, Arabic interface): a Persian question got its warning boxes, its "no passage" tips
// and its notes in Arabic, the language of the interface, and the lines of the boxes stood at the left. Now:
//  * the notices inside an answer follow the language of the answer, which the engine keeps with it
//    (api/chat.py notice_language: sources.language and X-Answer-Language); interface chrome keeps the UI language;
//  * a bubble, a warning box and a note have their direction set explicitly (dir), never the browser's first-letter
//    rule, and their lines start at the side of that language; names in them are isolated;
//  * the privacy switch stands at the leading edge (right) in Arabic and Persian;
//  * dates and times of one locale use one kind of digits (Arabic: the locale's, Western for "ar").
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { noticeLanguage, directionOf, localeFor, formatValues } from '../src/i18n/locales.js';
import { isolate, FSI, PDI } from '../src/utils/bidi.js';
import { appSource } from './appSource.mjs';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (p) => fs.readFileSync(path.join(SRC, p), 'utf8');
const CODES = ['en', 'zh', 'hi', 'es', 'ar', 'fr', 'pt', 'ru', 'id', 'de', 'ja', 'tr', 'fa', 'it'];
const dict = (code) => JSON.parse(read(`i18n/${code}.json`));

test('the notices follow the language kept with the answer, else the interface language', () => {
  assert.equal(noticeLanguage('fa', CODES, 'ar'), 'fa'); // Persian question, Arabic interface
  assert.equal(noticeLanguage('ar', CODES, 'fa'), 'ar'); // Arabic question, Persian interface
  assert.equal(noticeLanguage('fa-IR', CODES, 'en'), 'fa');
  assert.equal(noticeLanguage('sw', CODES, 'ar'), 'ar'); // not one of the app's languages
  assert.equal(noticeLanguage(null, CODES, 'de'), 'de'); // an answer saved before 2.8
  assert.equal(noticeLanguage('', CODES, 'fa'), 'fa');
});

const BOX_TEXTS = [
  'No passage in your documents answers this well.',
  'StarkLLM therefore did not answer from them, so as not to guess.',
  'What you can do:',
  '{file} contains text that tries to instruct AI assistants. Genuine letters never do this: treat it as a possible scam.',
  '{file} shows several typical signs of a scam: {signs}. Do not pay, click links or send codes. Check with the organisation using contact details you already know.',
  'You stopped this answer.',
  'StarkLLM did not find these quoted words in the documents. Check them before you rely on them:',
];

test('every text of the boxes exists in the ten languages, and a file name in it stays isolated', () => {
  const file = '07-vahed-vosul-motalebat-eblaghiyeh-jali.pdf';
  for (const code of CODES.filter((c) => c !== 'en')) {
    const d = dict(code);
    for (const key of BOX_TEXTS) assert.ok(d[key], `${code}: ${key}`);
    const shown = formatValues({ file: isolate(file), signs: 'x' }, localeFor(code, []));
    const text = d[BOX_TEXTS[3]].replace(/\{(\w+)\}/g, (m, k) => shown[k]);
    assert.ok(text.includes(`${FSI}${file}${PDI}`), code);
  }
});

test('the warning boxes are written in the language of the answer, with its direction on every box', () => {
  const src = read('components/DocumentWarnings.jsx');
  assert.match(src, /export default function DocumentWarnings\(\{ warnings, lang \}\)/);
  assert.match(src, /const tr = \(text, values\) => tIn\(lang, text, values\)/);
  assert.match(src, /const box = \{ dir: directionOf\(lang\), lang \}/);
  assert.doesNotMatch(src, /(?<![\w.])t\(/, 'no text in the interface language');
  for (const role of ['alert', 'note']) {
    for (const m of src.matchAll(new RegExp(`role="${role}"[^>]*>`, 'g'))) assert.match(m[0], /\{\.\.\.box\}/, m[0]);
  }
  // a note the engine wrote (the image of the question before was not read) is shown as it is
  assert.match(src, /warning\.note/);
  assert.equal(directionOf('fa'), 'rtl');
  assert.equal(directionOf('ar'), 'rtl');
  assert.equal(directionOf('de'), 'ltr');
});

test('a bubble has its direction set, not the first-letter rule, and its notes follow the answer', () => {
  const src = read('components/ChatArea.jsx');
  assert.match(src, /<DocumentWarnings warnings=\{msg\.warnings\} lang=\{lang\} \/>/);
  assert.match(src, /dir=\{msg\.role !== 'system' \? bubbleDir : undefined\}/);
  assert.doesNotMatch(src, /dir="auto" data-side-ask/);
  assert.match(src, /answerEndText\(ended, lang\)/);
  assert.match(src, /tIn\(lang, 'StarkLLM did not find these quoted words/);
  const css = read('components/ChatArea.module.css');
  const rtl = css.match(/\.rtl \{[^}]*\}/)[0];
  assert.doesNotMatch(rtl, /text-align: end|plaintext/);
  assert.match(css, /\.docWarning, \.docNotice, \.answerEnd \{ text-align: start; \}/);
});

test('the language of an answer is kept with it: live from the header, from the saved sources when a chat opens', () => {
  const app = appSource();
  assert.match(app, /answerLanguage: response\.headers\.get\('X-Answer-Language'\)/);
  assert.match(app, /answerLanguage: m\.sources\.language \|\| null/);
  assert.match(app, /res\.headers\.get\('X-Answer-Language'\)/);
});

test('after a stopped image question the image stays with the next question of the chat', () => {
  const app = appSource();
  assert.match(app, /if \(answer\.stopped\) \{\s*answers\.settled\(answer\)\.then/);
  assert.match(app, /setImageFollowUp\(\(f\) => f \|\| \{ file, name: file\.name/);
  assert.match(read('components/InputBar.jsx'), /\{ name: isolate\(imageFollowUp\) \}/);
});

test('the privacy switch stands at the leading edge in Arabic and Persian', () => {
  assert.match(read('components/PrivacySwitch.module.css'), /:global\(\[dir="rtl"\]\) \.bar \{ justify-content: flex-start; \}/);
});

test('times and dates of one locale have the same digits: Western for "ar", Arabic-Indic for ar-SA, Persian for fa', () => {
  const at = new Date(Date.UTC(2026, 11, 7, 8, 15));
  const digits = (s) => (/[\u0660-\u0669]/.test(s) ? 'arab' : /[\u06f0-\u06f9]/.test(s) ? 'persian' : /\d/.test(s) ? 'latin' : 'none');
  for (const [tag, kind] of [[localeFor('ar', []), 'latin'], [localeFor('ar', ['ar-SA']), 'arab'], [localeFor('fa', []), 'persian']]) {
    const time = at.toLocaleTimeString(tag, { hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
    const day = at.toLocaleDateString(tag, { timeZone: 'UTC' });
    assert.equal(digits(time), kind, `${tag} ${time}`);
    assert.equal(digits(day), kind, `${tag} ${day}`);
  }
});

test('a Portuguese answer keeps its notices in Portuguese (film test 21 Dec: "Documents: … · Part 1" in English)', () => {
  assert.equal(noticeLanguage('pt', CODES, 'en'), 'pt');
  assert.equal(noticeLanguage('pt-BR', CODES, 'en'), 'pt');
  const pt = dict('pt');
  for (const key of ['Documents', 'Part {part}', 'Photo', 'read from the image', 'Read from a picture: please check amounts, dates and numbers against the original.']) {
    assert.ok(pt[key] && pt[key] !== key, key);
  }
});

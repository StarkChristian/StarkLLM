// A document translated side by side (2.10): the engine's lines, the rows in their places, what to check in the
// original, the text for copy and export, right to left for Persian and Arabic, the button in the document viewer.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { readLines, addRows, toCheck, translationText, refusalCode, directionOf, limitText, wasCut, MAX_TEXT } from '../src/utils/translateDoc.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (rel) => fs.readFileSync(path.join(SRC, rel), 'utf8');

const bodyOf = (chunks) => ({
  body: new ReadableStream({
    start(c) { for (const x of chunks) c.enqueue(new TextEncoder().encode(x)); c.close(); },
  }),
});

test('the engine lines are read even when a line arrives in two parts', async () => {
  const got = [];
  await readLines(bodyOf(['{"total":2,"pie', 'ces":1}\n\n{"done":2,"paragraphs":[]}\n{"fini', 'shed":true}']), (l) => got.push(l));
  assert.deepEqual(got, [{ total: 2, pieces: 1 }, { done: 2, paragraphs: [] }, { finished: true }]);
});

test('paragraphs go to their own places, so original and translation stay side by side', () => {
  let rows = addRows([], [{ index: 0, original: 'A', translation: 'a' }, { index: 1, original: 'B', translation: 'b' }]);
  rows = addRows(rows, [{ index: 2, original: 'C', translation: 'c' }]);
  assert.deepEqual(rows.map((r) => r.index), [0, 1, 2]);
});

test('values the translation lost or changed are shown once', () => {
  assert.deepEqual(toCheck({ missing: ['14.03.2027', 'KD-1'], added: ['15.03.2027', 'KD-1'] }), ['14.03.2027', 'KD-1', '15.03.2027']);
  assert.deepEqual(toCheck({}), []);
});

test('the copied and exported text: note first, a part not translated stays as in the original', () => {
  const rows = [{ original: 'Eins', translation: 'One' }, { original: 'Zwei', translation: '', failed: true }];
  assert.equal(translationText(rows, 'NOTE'), 'NOTE\n\nOne\n\nZwei');
  assert.equal(translationText(rows), 'One\n\nZwei');
});

test('refusals of the engine and the direction of the translation', () => {
  assert.equal(refusalCode({ detail: { code: 'no-local-model' } }), 'no-local-model');
  assert.equal(refusalCode({ detail: 'x' }), 'error');
  assert.equal(refusalCode(null), 'error');
  assert.equal(directionOf('fa'), 'rtl');
  assert.equal(directionOf('ar'), 'rtl');
  assert.equal(directionOf('de'), 'ltr');
});

test('the document viewer has a Translate button and shows the side-by-side view', () => {
  const viewer = read('components/DocumentViewerModal.jsx');
  assert.match(viewer, /t\('Translate'\)/);
  assert.match(viewer, /<TranslateView text=\{docData\.full_text\}/);
  const view = read('components/TranslateView.jsx');
  // the original keeps its own direction, the translation takes the direction of the user's language
  assert.match(view, /className=\{`\$\{styles\.cell\} doc-text`\} dir="auto"/);
  assert.match(view, /dir=\{dir\} lang=\{lang\}/);
  // closing the view stops the model; the note that the original counts is shown and exported
  assert.match(view, /return \(\) => abortRef\.current\?\.abort\(\)/);
  assert.match(view, /t\('Machine translation in simple words\. The original counts\.'\)/);
});

test('a document longer than the engine takes is cut, never inside a sign pair, and the view sends the cut text', () => {
  assert.equal(limitText('abc'), 'abc');
  assert.equal(limitText('x'.repeat(MAX_TEXT + 5)).length, MAX_TEXT);
  const pair = 'a'.repeat(MAX_TEXT - 1) + '\u{1F600}';
  assert.equal(limitText(pair), 'a'.repeat(MAX_TEXT - 1));
  assert.match(read('components/TranslateView.jsx'), /text: limitText\(text\)/);
});

test('when only the first part is translated the view says so, in every language of the app', () => {
  assert.equal(wasCut('abc'), false);
  assert.equal(wasCut('x'.repeat(MAX_TEXT)), false);
  assert.equal(wasCut('x'.repeat(MAX_TEXT + 1)), true);
  assert.equal(wasCut('a'.repeat(MAX_TEXT - 1) + '\u{1F600}'), true);   // cut in front of the sign pair
  const key = 'Only the first part was translated. The text is very long.';
  const view = read('components/TranslateView.jsx');
  assert.ok(view.includes(`wasCut(text) ? t('${key}')`));
  assert.match(view, /\{cutNote && <p className=\{styles\.note\} role="note">\{cutNote\}<\/p>\}/);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa', 'pt']) {
    const text = JSON.parse(read(`i18n/${lang}.json`))[key];
    assert.ok(text && text !== key, lang);
  }
});

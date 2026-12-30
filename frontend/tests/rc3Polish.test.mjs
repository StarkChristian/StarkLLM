// 2.8 rc3 test findings: the source chip under a Persian answer read "file" after "place" (one isolate around both took
// the direction of the Latin file name), and the chat titles in the sidebar had half the row and were cut mid-word.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createElement as h } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import SourceChipText from '../src/components/SourceChipText.js';
import { fitWords } from '../src/utils/fitTitle.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

// sources.js with stand-ins for the i18n module (as in rc2Polish.test.mjs): Persian words for the places
async function loadSources() {
  const fa = JSON.parse(read('../src/i18n/fa.json'));
  const fill = (x, v = {}) => x.replace(/\{(\w+)\}/g, (m, k) => v[k]);
  globalThis.__rc3 = { t: (x, v) => fill(x, v), tIn: (l, x, v) => fill(l === 'fa' ? (fa[x] || x) : x, v) };
  const src = read('../src/utils/sources.js')
    .replace("import { t, tIn } from '../i18n';", 'const { t, tIn } = globalThis.__rc3;')
    .replace("import { list } from './locale';", 'const list = (a) => a.join(", ");')
    .replace("export { citedSources } from './citedSources.js';", '');
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
}

const chip = (props) => renderToStaticMarkup(h(SourceChipText, props));

test('a source label in two parts: the file name and the place', async () => {
  const { sourceParts, readableSource } = await loadSources();
  const fa = JSON.parse(read('../src/i18n/fa.json'));
  const part1 = fa['Part {part}'].replace('{part}', 1);
  assert.deepEqual(sourceParts('rc2-test-anbar.txt (Chunk 1)', 'fa'), { file: 'rc2-test-anbar.txt', place: part1 });
  assert.deepEqual(sourceParts('notes.md (Chunk 3)', 'en'), { file: 'notes.md', place: 'Part 3' });
  assert.deepEqual(sourceParts('a label without a place', 'en'), { file: 'a label without a place', place: '' });
  // the export of a chat keeps its one-line form
  assert.equal(readableSource('notes.md (Chunk 3)', 'en'), 'notes.md · Part 3');
  assert.equal(readableSource('plain', 'en'), 'plain');
});

test('an answer from the summary of a whole document names it in the language of the answer', async () => {
  const { sourceParts } = await loadSources();
  const words = 'summary of the whole document'; // the label services/summaries.py writes
  assert.ok(read('../../backend/app/services/summaries.py').includes(`(${words})`));
  const fa = JSON.parse(read('../src/i18n/fa.json'))['Summary of the whole document'];
  assert.ok(fa);
  assert.deepEqual(sourceParts(`moby-dick.pdf (${words})`, 'fa'), { file: 'moby-dick.pdf', place: fa });
  assert.equal(sourceParts(`moby-dick.pdf (${words})`, 'en').place, 'Summary of the whole document');
});

test('Persian answer: label, file name and place are three isolates, the file name in its own direction', () => {
  const html = chip({ label: '\u0627\u0633\u0646\u0627\u062f', sources: [{ file: 'rc2-test-anbar.txt', place: '\u0628\u062e\u0634 \u06f1' }], lang: 'fa', dir: 'rtl' });
  assert.equal(html,
    '<span lang="fa" dir="rtl">'
    + '<bdi dir="rtl">\u0627\u0633\u0646\u0627\u062f:</bdi> '
    + '<bdi dir="auto">rc2-test-anbar.txt</bdi> · '
    + '<bdi dir="rtl">\u0628\u062e\u0634 \u06f1</bdi>'
    + '</span>');
  // the rc3 fault: one isolate around file and place, which took the direction of the Latin file name
  assert.ok(!/<bdi[^>]*>[^<]*rc2-test-anbar\.txt[^<]*·/.test(html));
  // logical order (right to left on screen in an rtl chip): label, file, place
  const label = html.indexOf('\u0627\u0633\u0646\u0627\u062f'); const file = html.indexOf('rc2-test-anbar'); const place = html.indexOf('\u0628\u062e\u0634');
  assert.ok(label < file && file < place);
});

test('several sources, a source without a place, and an English answer', () => {
  const two = chip({ label: 'Documents', sources: [{ file: 'letter-en.png', place: 'Page 1' }, { file: 'notes', place: '' }], lang: 'en', dir: 'ltr' });
  assert.equal(two,
    '<span lang="en" dir="ltr"><bdi dir="ltr">Documents:</bdi> '
    + '<bdi dir="auto">letter-en.png</bdi> · <bdi dir="ltr">Page 1</bdi> | <bdi dir="auto">notes</bdi></span>');
  // every isolate holds one part only: no separator inside a bdi
  for (const m of two.matchAll(/<bdi[^>]*>([^<]*)<\/bdi>/g)) assert.ok(!/[·|]/.test(m[1]), m[1]);
});

test('the chat area builds the chip from the parts, in the direction of the answer', () => {
  const area = read('../src/components/ChatArea.jsx');
  assert.ok(area.includes('<SourceChipText label={label} sources={labels.map((l) => sourceParts(l, lang))} lang={lang} dir={directionOf(lang)} />'));
  assert.ok(!area.includes('readableSource'), 'no single string of file and place in the chip');
});

// a stand-in for the font: every character is 1 wide
const chars = (s) => [...s].length;
const TITLES = [
  '\u0642\u06cc\u0645\u062a \u062f\u0644\u0627\u0631 \u0627\u0645\u0631\u0648\u0632 \u0686\u06cc\u0633\u062a \u0648 \u0641\u0631\u062f\u0627 \u0686\u0647 \u062e\u0648\u0627\u0647\u062f \u0634\u062f\u061f',
  '\u067e\u0627\u06cc\u062a\u062e\u062a \u0641\u0631\u0627\u0646\u0633\u0647 \u06a9\u062c\u0627\u0633\u062a \u0648 \u0686\u0646\u062f \u0646\u0641\u0631 \u062c\u0645\u0639\u06cc\u062a \u062f\u0627\u0631\u062f\u061f',
  '\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0686\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f \u0627\u06af\u0631 \u062f\u06cc\u0631 \u0628\u0631\u0633\u062f', // (a word with a zero-width non-joiner)
  'Please compare the rent in the contract with the rent…',
  'Berlin, Paris and Rome',
];

test('a chat title too long for its row ends after a whole word, never inside one', () => {
  for (const title of TITLES) {
    const words = title.replace(/…$/, '').split(' ');
    for (let width = 1; width <= chars(title) + 2; width++) {
      const shown = fitWords(title, width, chars);
      if (chars(title) <= width) { assert.equal(shown, title); continue; }
      if (shown === title) { assert.ok(chars(words[0]) + 1 > width, `${title} @${width}`); continue; } // one word longer than the row
      assert.ok(shown.endsWith('…'), shown);
      assert.ok(chars(shown) <= width, `${shown} @${width}`);
      const body = shown.slice(0, -1);
      const n = body.split(' ').length;
      // the words shown are the first n words of the title (the last one perhaps without a comma after it)
      assert.equal(words.slice(0, n).join(' ').replace(/[\s,.;:\-\u060c\u061b]+$/, ''), body, `${title} @${width}`);
    }
  }
  assert.equal(fitWords(TITLES[0], 20, chars), '\u0642\u06cc\u0645\u062a \u062f\u0644\u0627\u0631 \u0627\u0645\u0631\u0648\u0632…');
  assert.equal(fitWords('Berlin, Paris and Rome', 9, chars), 'Berlin…', 'no comma before the ellipsis');
  assert.ok(!fitWords(TITLES[2], 17, chars).startsWith('\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0686\u0647 \u0645\u06cc…'), 'the half-spaced word stays whole');
  assert.equal(fitWords('short', 100, chars), 'short');
  assert.equal(fitWords('x'.repeat(30), 10, chars), 'x'.repeat(30), 'one long word: left to the CSS ellipsis');
  assert.equal(fitWords('anything', 0, chars), 'anything', 'not laid out yet');
});

test('the chat title takes the free width of its row and keeps the full title for the tooltip and screen readers', () => {
  const bar = read('../src/components/Sidebar.jsx');
  assert.ok(bar.includes("<ChatTitle text={shownChatTitle(chat.title, t)} />"));
  assert.ok(bar.includes('<span ref={ref} className={styles.chatTitleText} title={text}>'));
  assert.ok(bar.includes('<span aria-hidden="true">{shown}</span>'));
  assert.ok(bar.includes('<span className="sr-only">{text}</span>'));
  assert.ok(bar.includes('fitWords(text, el.clientWidth - 1, textMeasure(el))') && bar.includes('new ResizeObserver(fit)'));
  const css = read('../src/components/Sidebar.module.css');
  // a rule of its own (its selector at the start of a line), not a selector that ends with the same class
  const rule = (sel) => { const at = css.indexOf(`\n${sel} {`); assert.ok(at >= 0, sel); return css.slice(at, css.indexOf('}', at)); };
  const title = rule('.chatTitleText');
  assert.match(title, /flex: 1 1 0%;/);
  assert.match(title, /min-width: 0;/);
  assert.match(title, /word-break: normal;/);
  // the row's buttons do not take a part of the row while they are hidden
  assert.match(rule('.chatActions'), /display: none;/);
  assert.match(rule('.chatItem:hover .chatActions,\n.chatItem:focus-within .chatActions'), /display: flex;/);
});

// 2.8 rc3 test findings: the source chip under a Persian answer read "file" after "place" (one isolate around both took
// the direction of the Latin file name), and the chat titles in the sidebar had half the row and were cut mid-word.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createElement as h } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import SourceChipText from '../src/components/SourceChipText.js';
import { fitWords } from '../src/utils/fitTitle.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');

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

test('Persian answer: label, file name and place are three isolates, the file name in its own direction', () => {
  const html = chip({ label: 'اسناد', sources: [{ file: 'rc2-test-anbar.txt', place: 'بخش ۱' }], lang: 'fa', dir: 'rtl' });
  assert.equal(html,
    '<span lang="fa" dir="rtl">'
    + '<bdi dir="rtl">اسناد:</bdi> '
    + '<bdi dir="auto">rc2-test-anbar.txt</bdi> · '
    + '<bdi dir="rtl">بخش ۱</bdi>'
    + '</span>');
  // the rc3 fault: one isolate around file and place, which took the direction of the Latin file name
  assert.ok(!/<bdi[^>]*>[^<]*rc2-test-anbar\.txt[^<]*·/.test(html));
  // logical order (right to left on screen in an rtl chip): label, file, place
  const label = html.indexOf('اسناد'); const file = html.indexOf('rc2-test-anbar'); const place = html.indexOf('بخش');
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
  'قیمت دلار امروز چیست و فردا چه خواهد شد؟', // قیمت دلار امروز چیست و فردا چه خواهد شد؟
  'پایتخت فرانسه کجاست و چند نفر جمعیت دارد؟', // پایتخت فرانسه کجاست و چند نفر جمعیت دارد؟
  'این نامه چه می‌شود اگر دیر برسد', // این نامه چه می‌شود اگر دیر برسد (a word with a zero-width non-joiner)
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
      assert.equal(words.slice(0, n).join(' ').replace(/[\s,.;:\-،؛]+$/, ''), body, `${title} @${width}`);
    }
  }
  assert.equal(fitWords(TITLES[0], 20, chars), 'قیمت دلار امروز…');
  assert.equal(fitWords('Berlin, Paris and Rome', 9, chars), 'Berlin…', 'no comma before the ellipsis');
  assert.ok(!fitWords(TITLES[2], 17, chars).startsWith('این نامه چه می…'), 'the half-spaced word stays whole');
  assert.equal(fitWords('short', 100, chars), 'short');
  assert.equal(fitWords('x'.repeat(30), 10, chars), 'x'.repeat(30), 'one long word: left to the CSS ellipsis');
  assert.equal(fitWords('anything', 0, chars), 'anything', 'not laid out yet');
});

test('the chat title takes the free width of its row and keeps the full title for the tooltip and screen readers', () => {
  const bar = read('../src/components/Sidebar.jsx');
  assert.ok(bar.includes("<ChatTitle text={!chat.title ? t('Untitled') : chat.title === 'New Chat' ? t('New Chat') : chat.title} />"));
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

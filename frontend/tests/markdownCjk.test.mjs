// 2.7.0 rc6 test (§54, ja-01): "**月額75ポンド（£75.00）**は…" was shown with its stars. CommonMark does not close **
// after punctuation when a CJK letter follows (no space between words); utils/markdownCjk.js lets CJK count like a space.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import MarkdownIt from 'markdown-it';
import { cjkEmphasis, isCjk } from '../src/utils/markdownCjk.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8');
const md = cjkEmphasis(new MarkdownIt({ html: false, linkify: true, typographer: true }));
const plain = new MarkdownIt({ html: false, linkify: true, typographer: true });
const inline = (m, s) => m.renderInline(s);

test('ja-01: bold next to full-width brackets and before kana', () => {
  const s = '保険料は**月額75ポンド（£75.00）**になります。';
  assert.ok(inline(plain, s).includes('**'), 'markdown-it alone keeps the stars (the bug)');
  assert.equal(inline(md, s), '保険料は<strong>月額75ポンド（£75.00）</strong>になります。');
});

test('ja and zh: bold next to 「」、。 and other CJK punctuation', () => {
  const cases = [
    ['これは**「重要」**です。', 'これは<strong>「重要」</strong>です。'],
    ['期限は、**2027年2月1日**から。', '期限は、<strong>2027年2月1日</strong>から。'],
    ['**注意：**この手紙は偽物です。', '<strong>注意：</strong>この手紙は偽物です。'],
    ['账单金额为**306.00 英镑（含税）**，最晚付款日期是**2026年12月24日**。',
      '账单金额为<strong>306.00 英镑（含税）</strong>，最晚付款日期是<strong>2026年12月24日</strong>。'],
    ['请注意**“截止日期”**很重要。', '请注意<strong>“截止日期”</strong>很重要。'],
    ['*斜体（注）*です', '<em>斜体（注）</em>です'],
  ];
  for (const [input, html] of cases) assert.equal(inline(md, input), html, input);
});

test('Latin text renders as before', () => {
  for (const s of [
    'The **amount** is due.', 'snake_case_word and 2*3*4', '**bold**text', 'a ** b ** c', '**"quoted"**x',
    'Price: **£75.00**.', '__under__ and _em_', 'mid**word**bold', '**(note)**next',
  ]) {
    assert.equal(inline(md, s), inline(plain, s), s);
  }
});

test('the other instances of markdown-it are not changed, and the app uses the rule for answers', () => {
  const other = new MarkdownIt();
  assert.ok(other.renderInline('**月額（£75.00）**は').includes('**'));
  assert.equal(isCjk('は'.charCodeAt(0)), true);
  assert.equal(isCjk('）'.charCodeAt(0)), true);
  assert.equal(isCjk('a'.charCodeAt(0)), false);
  assert.match(read('components', 'ChatArea.jsx'), /\ncjkEmphasis\(md\);/);
  assert.match(read('components', 'SummaryModal.jsx'), /cjkEmphasis\(blockRemoteImages\(new MarkdownIt/);
  assert.match(read('components', 'StudioModal.jsx'), /cjkEmphasis\(blockRemoteImages\(new MarkdownIt/);
});

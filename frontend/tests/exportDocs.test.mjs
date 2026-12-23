// Chats as Word and PDF (docs/roadmap-2026-12.md, R1): the printable page is safe and keeps the formatting.
import test from 'node:test';
import assert from 'node:assert/strict';
import { markdownToHtml, printableHtml, exportItems, fileBase } from '../src/utils/exportDocs.js';
import { exportTitle as _exportTitle } from '../src/utils/exportDocs.js';

test('Markdown becomes HTML: headings, lists, tables, code, quotes, links', () => {
  const html = markdownToHtml('## Bill\n\nThe bill is **84 EUR**, due *15 Dec*. Ref `INV-1`.\n\n1. Check\n2. Pay\n   - by transfer\n\n| A | B |\n| --- | --- |\n| x | y |\n\n> quoted\n\n```\nlet a = 1 < 2;\n```\n\n[site](https://example.com)');
  assert.match(html, /<h3 dir="ltr">Bill<\/h3>/);
  assert.match(html, /<strong>84 EUR<\/strong>/);
  assert.match(html, /<em>15 Dec<\/em>/);
  assert.match(html, /<code>INV-1<\/code>/);
  assert.match(html.replace(/\n/g, ''), /<ol start="1" dir="ltr"><li dir="ltr">Check<\/li><li dir="ltr">Pay<\/li><ul dir="ltr"><li dir="ltr">by transfer<\/li><\/ul><\/ol>/);
  assert.match(html, /<th>A<\/th><th>B<\/th>/);
  assert.match(html, /<td>x<\/td><td>y<\/td>/);
  assert.match(html, /<blockquote dir="ltr">quoted<\/blockquote>/);
  assert.match(html, /let a = 1 &lt; 2;/);
  assert.match(html, /<a href="https:\/\/example.com">site<\/a>/);
});

test('nothing of the text becomes a tag or a script', () => {
  const html = markdownToHtml('<img src=x onerror=alert(1)> **<script>alert(1)</script>** [x](javascript:alert(1)) [y](https://a.example/" onclick="x)');
  assert.doesNotMatch(html, /<img|<script|href="javascript/i);
  assert.doesNotMatch(html, /" onclick="/);
  const page = printableHtml('<b>Title</b>', [{ role: 'user', content: '<i>q</i>' }], { user: 'You', assistant: 'StarkLLM', sources: 'Sources', exported: 'Exported' }, '');
  assert.doesNotMatch(page, /<b>Title|<i>q/);
  assert.match(page, /Content-Security-Policy" content="default-src 'none'/);
});

test('the export has the chat messages with their sources, not the system notes', () => {
  const items = exportItems([
    { role: 'system', content: 'Uploading…' },
    { role: 'user', content: 'What is due?' },
    { role: 'assistant', content: 'The bill.', wsSources: ['bill.pdf'], webSources: [{ title: 'Supplier', url: 'https://s.example' }] },
    { role: 'assistant', content: '' },
  ], 'en');
  assert.equal(items.length, 2);
  assert.deepEqual(items[1].sources, ['bill.pdf', 'Supplier (https://s.example)']);
  assert.equal(fileBase('Bills: Q4/2026?'), 'Bills Q42026');
});

test('times of messages from the engine (UTC without a zone) are shown in local time', () => {
  const utc = (v) => new Date(String(v) + 'Z');
  const [item] = exportItems([{ role: 'user', content: 'x', timestamp: '2026-11-22T10:24:00' }], 'en-GB', utc);
  const local = new Date(Date.UTC(2026, 10, 22, 10, 24)).toLocaleString('en-GB', { dateStyle: 'short', timeStyle: 'short' });
  assert.equal(item.time, local);
});

test('a file name does not end in a dot', () => {
  assert.equal(fileBase('How many people live in Bologna.'), 'How many people live in Bologna');
  assert.equal(fileBase('...'), 'StarkLLM');
});

test('the export: readable source places and no picture icon', () => {
  const [q, a] = exportItems([
    { role: 'user', content: 'What is due?\n\n\u{1F5BC} letter-de.png' },
    { role: 'assistant', content: 'x', wsSources: ['meeting-de.wav (Time 00:00:09)'] },
  ], 'en', undefined, (s) => s.replace(/ \(Time (.*)\)$/, ' · at $1'));
  assert.equal(q.content, 'What is due?\n\n(letter-de.png)');
  assert.deepEqual(a.sources, ['meeting-de.wav · at 00:00:09']);
});

test('the export title: no picture icon, no comma at the end of a file name', () => {
  assert.equal(_exportTitle('\u{1F5BC}\uFE0F letter-es.png'), 'letter-es.png');
  assert.equal(fileBase('What is the population of Aachen, and when'.slice(0, 33)),'What is the population of Aachen');
  assert.equal(fileBase('\u{1F5BC} letter-es.png'), 'letter-es.png');
});

test('the export title ends without a comma', () => {
  assert.equal(_exportTitle('What is the population of Aachen,'), 'What is the population of Aachen');
  assert.equal(_exportTitle('Wie geht es? '), 'Wie geht es?');
});

// S06 (MSI, 2.7.1-t1): a Persian or Arabic answer was left aligned in the PDF, its full stop on the wrong side
const FA = '\u0628\u0627\u063a StarkLLM \u0633\u0631\u0633\u0628\u0632 \u0627\u0633\u062a \u0648 \u06af\u0644\u200c\u0647\u0627 \u062f\u0631 \u0622\u0646 \u0634\u06a9\u0648\u0641\u0647 \u062f\u0627\u062f\u0647\u200c\u0627\u0646\u062f.';
const AR = '\u0627\u0644\u062d\u062f\u064a\u0642\u0629 \u062e\u0636\u0631\u0627\u0621 \u0648\u0627\u0644\u0623\u0632\u0647\u0627\u0631 \u0645\u062a\u0641\u062a\u062d\u0629.';
test('every part of an answer has the direction of most of its words', () => {
  const html = markdownToHtml(`## ${FA}\n\n${FA}\n\n- ${AR}\n\n1. ${FA}\n\n> ${AR}\n\n| ${FA} | ${AR} |\n| --- | --- |\n| ${AR} | 120 EUR |\n\nThe garden is green.\n\n\`\`\`\nlet a = 1;\n\`\`\``);
  for (const tag of ['h3', 'p', 'ul', 'li', 'ol start="1"', 'blockquote', 'table']) assert.ok(html.includes(`<${tag} dir="rtl">`), tag);
  assert.match(html, /<td><bdi dir="ltr">120 EUR<\/bdi><\/td>/);
  assert.match(html, /<p dir="ltr">The garden/);
  assert.match(html, /<pre><code>let a/);
});

test('a Persian answer in an English page: right to left, the page itself left to right', () => {
  const page = printableHtml('Garden', [{ role: 'user', content: FA }, { role: 'assistant', content: `${FA}\n\n120 EUR` }], { user: 'You', assistant: 'StarkLLM', sources: 'Sources', exported: 'Exported' }, '1 December', 'en', 'ltr');
  assert.equal((page.match(/<p dir="rtl">/g) || []).length, 2);
  assert.match(page, /<html lang="en" dir="ltr">/);
  assert.match(page, /<h1 dir="ltr">Garden/);
  assert.match(page, /<p dir="ltr">120 EUR|<p>120 EUR/);
  assert.match(page, /\[dir="rtl"\] \{ text-align: right; \}/);
  assert.match(printableHtml('x', [{ role: 'assistant', content: AR }], {}, '', 'ar', 'rtl', true), /class="letter"><p dir="rtl">/);
});

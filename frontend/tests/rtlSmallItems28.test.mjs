// 2.8, website and app review in Arabic and Persian: six small right-to-left items of the app.
// Persian and Arabic are written as \u escapes (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { formatSize } from '../src/i18n/locales.js';
import { isolateLatinNames, isolateUrlParts, FSI, PDI } from '../src/utils/bidi.js';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');
const FA_WEB = '\u06a9\u0627\u0631 \u0648\u0628'; // Persian "web task"
const FA_WORD = '\u062a\u0647\u0631\u0627\u0646'; // Persian "Tehran"
const iso = (s) => `${FSI}${s}${PDI}`;

test('1. a size in Arabic and Persian is one left-to-right island ("8 GB", not "GB 8")', () => {
  assert.equal(formatSize(8, 'GB', 'fa'), `\u2066\u06f8 GB\u2069`);
  assert.equal(formatSize(8, 'GB', 'ar'), '\u20668 GB\u2069');
  assert.equal(formatSize(8, 'GB', 'de'), '8 GB');
});

test('2. Latin names in a right-to-left label are isolated, brackets stay with them', () => {
  assert.equal(isolateLatinNames(`${FA_WEB} (Lucy by StarkLLM)`, 'rtl'), `${FA_WEB} (${iso('Lucy by StarkLLM')})`);
  assert.equal(isolateLatinNames(`${FA_WEB} (UPnP / NAT-PMP)`, 'rtl'), `${FA_WEB} (${iso('UPnP / NAT-PMP')})`);
  assert.equal(isolateLatinNames('Web task (Lucy by StarkLLM)', 'rtl'), 'Web task (Lucy by StarkLLM)');
  assert.equal(isolateLatinNames(`${FA_WEB} (Lucy)`, 'ltr'), `${FA_WEB} (Lucy)`);
  const panel = read('src/components/PrivacyPanel.jsx');
  assert.match(panel, /isolateLatinNames\(blockLabel\(row\.id\)\)/);
  assert.match(panel, /isolateLatinNames\(featureLabel\(e\.feature\)\)/);
  assert.match(panel, /isolateLatinNames\(t\('Lucy by StarkLLM/);
});

test('3. a web address with Persian words keeps the order of its parts', () => {
  const url = `fa.wikipedia.org/wiki/${FA_WORD}/${FA_WEB}?q=${FA_WORD}`;
  assert.equal(isolateUrlParts(url), `fa.wikipedia.org/wiki/${iso(FA_WORD)}/${iso(FA_WEB)}?q=${iso(FA_WORD)}`);
  assert.equal(isolateUrlParts('example.org/a/b?x=1'), 'example.org/a/b?x=1');
  assert.match(read('src/components/AgentConfirmCard.jsx'), /isolateUrlParts\(shown\(ask\.url\)\)/);
});

test('4. a numbered list in Persian counts in Persian digits', () => {
  assert.match(read('src/components/ChatArea.module.css'), /\.content ol:lang\(fa\) \{ list-style-type: persian; \}/);
  assert.match(read('src/components/ChatArea.jsx'), /lang=\{msg\.role === 'assistant' \? lang : undefined\}/);
});

test('5. the side answer uses the same Chinese/Japanese bold rule and directions as the chat', () => {
  assert.match(read('src/components/SideQuestion.jsx'), /answerDirections\(cjkEmphasis\(new MarkdownIt\(/);
});

test('6. the image file name in the hint of the message box is isolated', () => {
  assert.match(read('src/components/InputBar.jsx'), /\{ name: isolate\(imageFollowUp\) \}/);
});

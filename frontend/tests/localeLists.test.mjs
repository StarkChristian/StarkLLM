// §54: lists the app joins itself use the locale's comma (the Arabic scam warning showed Latin commas), and sizes the
// app writes itself use the locale's digits (the reranker's "358 MB" stayed Latin in the Persian UI). Persian and
// Arabic are written as \u escapes: only the translation files hold Arabic script (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { formatSize, formatBytes, joinList, listSeparator } from '../src/i18n/locales.js';
import { megabytes, pageList } from '../src/utils/documentHealth.js';
import { memoryText, sizeText } from '../src/utils/modelFit.js';
import { formatBytes as connectionBytes } from '../src/utils/connections.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (rel) => fs.readFileSync(path.join(SRC, rel), 'utf8');

const AR_COMMA = '\u060c';
const FA_358 = '\u06f3\u06f5\u06f8';
const FA_1_6 = '\u06f1\u066b\u06f6';

test('lists: Arabic and Persian take the Arabic comma, Chinese and Japanese the ideographic one', () => {
  assert.equal(listSeparator('ar'), `${AR_COMMA} `);
  assert.equal(listSeparator('fa-IR'), `${AR_COMMA} `);
  assert.equal(listSeparator('zh'), '\u3001');
  assert.equal(listSeparator('ja-JP'), '\u3001');
  assert.equal(listSeparator('de-DE'), ', ');
  assert.equal(listSeparator(''), ', ');
  assert.equal(joinList(['a', '', null, 'b', 'c'], 'ar'), `a${AR_COMMA} b${AR_COMMA} c`);
  assert.equal(joinList(['a', 'b'], 'en-GB'), 'a, b');
  assert.equal(joinList([], 'fa'), '');
});

// Arabic and Persian: number and unit are one left-to-right island, so "8 GB" is not drawn as "GB 8" (2.8)
const lri = (s) => `\u2066${s}\u2069`;

test('sizes the app writes itself use the locale digits; the unit stays', () => {
  assert.equal(formatSize(358, 'MB', 'fa'), lri(`${FA_358} MB`));
  assert.equal(formatSize(1.6, 'GB', 'fa', { decimals: 1 }), lri(`${FA_1_6} GB`));
  assert.equal(formatSize(5, 'GB', 'en', { decimals: 1, fixed: true }), '5.0 GB');
  assert.equal(formatSize(5, 'GB', 'en', { decimals: 1 }), '5 GB');
  assert.equal(formatSize(1.5, 'GB', 'de', { decimals: 1 }), '1,5 GB');
  assert.equal(megabytes(357941199, 'fa'), `${FA_358} \u0645\u06af\u0627\u0628\u0627\u06cc\u062a`); // the word, as in the translations
  assert.equal(megabytes(357941199, 'ar'), lri('358 MB'));
  assert.equal(megabytes(357941199), '358 MB');
  assert.equal(memoryText(1.6 * 1024 ** 3, 'fa'), lri(`${FA_1_6} GB`));
  assert.equal(sizeText(5.2e9, 'de'), '5,2 GB');
  assert.equal(formatBytes(1536, 'en'), '2 KB');
  assert.equal(formatBytes(1.5 * 1024 * 1024, 'en'), '1.5 MB');
  assert.equal(formatBytes(0, 'en'), '0 B');
  assert.equal(formatBytes(1.5 * 1024 * 1024, 'fa'), lri(`\u06f1\u066b\u06f5 MB`));
  assert.equal(formatSize(8, 'GB', 'ar'), lri('8 GB'));
  assert.equal(connectionBytes(5 * 1024 * 1024, 'fa'), lri(`\u06f5\u066b\u06f0 MB`));
});

test('page lists: locale digits and commas, years not grouped', () => {
  assert.equal(pageList([2, 3, 4], 12, 'fa'), `\u06f2${AR_COMMA} \u06f3${AR_COMMA} \u06f4`);
  assert.equal(pageList([1, 2, 3, 4], 2, 'ar'), `1${AR_COMMA} 2 … (+2)`);
  assert.equal(pageList([12345], 12, 'en'), '12345');
});

test('the scam warning and the source locator join with the locale comma, not ", "', () => {
  const warnings = read('components/DocumentWarnings.jsx');
  // the comma of the answer's language (2.8: the boxes follow the language of the answer, DocumentWarnings.jsx)
  assert.ok(warnings.includes('signs: list((w.signs || []).map((sign) => signText(sign, tr)))'));
  assert.ok(warnings.includes('const list = (items) => joinList(items, localeIn(lang));'));
  assert.ok(!/\.join\(', '\)/.test(warnings), 'DocumentWarnings.jsx still joins with ", "');
  const sources = read('utils/sources.js');
  assert.ok(sources.includes('list([where, how])'));
  for (const rel of ['components/McpServers.jsx', 'components/OcrSettings.jsx', 'components/WebTaskCard.jsx', 'components/ToolCallCard.jsx', 'components/DocumentHealthModal.jsx']) {
    assert.ok(!/\.join\(', '\)/.test(read(rel)), `${rel} still joins a visible list with ", "`);
  }
});

test('the byte formatters of the components are the shared one (locale digits)', () => {
  for (const rel of ['components/ModelHubModal.jsx', 'components/DocumentManager.jsx', 'components/KnowledgeBase.jsx']) {
    const src = read(rel);
    assert.ok(!/formatBytes\s*[=(]/.test(src.replace(/bytes\(/g, '')), `${rel} has its own byte formatter`);
    assert.ok(/\bbytes\(/.test(src), `${rel} does not use bytes()`);
  }
});

test('Persian translations: sizes and ranges in Persian digits, versions and product names as written', () => {
  const fa = JSON.parse(read('i18n/fa.json'));
  const latinBefore = (text, unit) => new RegExp(`\\d[\\d.,]* ${unit}`).test(text);
  for (const [key, value] of Object.entries(fa)) {
    if (/\d[\d.,]* (MB|GB)/.test(key)) {
      assert.ok(!latinBefore(value, 'MB') && !latinBefore(value, 'GB'), `Latin size digits in fa: ${key}`);
    }
  }
  // a version or a product name stays as it is written (the digit rule, i18n/locales.js)
  assert.ok(fa['Enter a port between 1 and 65535.'].includes('\u06f6\u06f5\u06f5\u06f3\u06f5'));
});

// Tests for scripts/release/check_site.mjs (no network): node --test scripts/release/test_check_site.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkDownload, checkChangelog, installerOf, langsFor, normalize, siteDate } from './check_site.mjs';

const SHA = 'c456aacbacc923f615c6bcbfd4ee5eb5' + '0123456789abcdef0123456789abcdef';
const URL = 'https://github.com/StarkChristian/StarkLLM/releases/download/v2.8.2/StarkLLM-v2.8.2-Setup.exe';
const RELEASE = {
  tag_name: 'v2.8.2', draft: false, prerelease: false, published_at: '2026-12-20T10:00:00Z',
  assets: [{ name: 'StarkLLM-v2.8.2-Setup.exe', browser_download_url: URL, size: 592581448, digest: `sha256:${SHA}` }],
};
const inst = installerOf(RELEASE);

function downloadPage({ sha = SHA, size = '592,581,448', date = siteDate('2026-12-20', 'en-US'), href = URL } = {}) {
  return `<p>StarkLLM v2.8.2 is out. Published ${date}.</p><li><span>Installer size</span><span>592.6 MB (${size} bytes)</span></li>
    <a class="btn primary" href="${href}">Download</a><div class="sha"><span>StarkLLM-v2.8.2-Setup.exe</span><code data-astro-cid-x>${sha}</code></div>`;
}

test('a correct English download page passes', () => {
  assert.deepEqual(checkDownload(downloadPage(), inst, 'en-US'), []);
});

test('a SHA-256 of zeros fails', () => {
  const found = checkDownload(downloadPage({ sha: '0'.repeat(64) }), inst, 'en-US');
  assert.ok(found.some((p) => p.includes('zeros')));
  assert.ok(found.some((p) => p.includes('not shown')));
});

test('a wrong size, date or link fails', () => {
  assert.ok(checkDownload(downloadPage({ size: '592,581,447' }), inst, 'en-US').some((p) => p.startsWith('size')));
  assert.ok(checkDownload(downloadPage({ date: 'December 19, 2026' }), inst, 'en-US').some((p) => p.startsWith('date')));
  const old = URL.replaceAll('2.8.2', '2.8.1');
  assert.ok(checkDownload(downloadPage({ href: old }), inst, 'en-US').some((p) => p.includes('another installer')));
});

test('Persian digits, separators and bidi marks are read', () => {
  const fa = (s) => s.replace(/\d/g, (d) => String.fromCharCode(0x06f0 + Number(d)));
  const page = downloadPage({ size: fa('592\u066c581\u066c448'), date: '\u2068' + siteDate('2026-12-20', 'fa-IR') + '\u2069' });
  assert.deepEqual(checkDownload(page, inst, 'fa-IR'), []);
  assert.equal(normalize('&#x6f2;&#1777;'), '21');
});

test('German and French number groups are read', () => {
  assert.deepEqual(checkDownload(downloadPage({ size: '592.581.448', date: siteDate('2026-12-20', 'de-DE') }), inst, 'de-DE'), []);
  assert.deepEqual(checkDownload(downloadPage({ size: '592\u202f581\u202f448', date: siteDate('2026-12-20', 'fr-FR') }), inst, 'fr-FR'), []);
});

const entry = (lang) => `<article class="log-entry" id="v2-8-2" aria-labelledby="v2-8-2-h"><div class="log-ver"><a href="#v2-8-2">2.8.2</a>
  <span class="badge">Latest</span></div><div class="log-body"${lang ? ` lang="${lang}"` : ''}><h2 id="v2-8-2-h">Title</h2><p>x</p></div></article>`;

test('the changelog needs a translated entry marked as the latest', () => {
  assert.deepEqual(checkChangelog(entry(), '2.8.2', 'de'), []);
  assert.deepEqual(checkChangelog(entry(), '2.8.2', 'en'), []);
  assert.ok(checkChangelog(entry('en'), '2.8.2', 'de')[0].includes('not translated'));
  assert.ok(checkChangelog(entry().replace('<span class="badge">Latest</span>', ''), '2.8.2', 'de')[0].includes('latest'));
  assert.ok(checkChangelog(entry(), '2.8.3', 'de')[0].includes('no changelog entry'));
});

test('a pre-release or a missing digest is refused', () => {
  assert.throws(() => installerOf({ ...RELEASE, prerelease: true }));
  assert.throws(() => installerOf({ ...RELEASE, assets: [{ ...RELEASE.assets[0], digest: undefined }] }));
  assert.throws(() => installerOf({ ...RELEASE, assets: [{ ...RELEASE.assets[0], digest: 'sha256:' + '0'.repeat(64) }] }));
});

test('Portuguese is checked from 2.9.0 on, not for older releases', () => {
  const langs = (v) => langsFor(v).map(([l]) => l);
  assert.equal(langs('2.8.5').length, 10);
  assert.ok(!langs('2.8.5').includes('pt'));
  assert.equal(langs('2.9.0').length, 11);
  assert.deepEqual(langsFor('2.10.0').find(([l]) => l === 'pt'), ['pt', 'pt-PT']);
});

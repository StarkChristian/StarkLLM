// The Scan window (components/ScanDialog.jsx, docs/design/eyes.md 2.2): error codes of the engine, the starting
// choices for a scanner, moving pages, and a text for every error code the engine can give.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { errorCode, startChoices, moved, parseAddress, POLL_MS } from '../src/utils/scanWindow.js';

const root = new URL('../..', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root), 'utf8');

test('the error code comes from the engine, else from the HTTP status', () => {
  assert.equal(errorCode(502, { detail: { code: 'jam' } }), 'jam');
  assert.equal(errorCode(400, { detail: { code: 'not_home_network' } }), 'not_home_network');
  assert.equal(errorCode(403, { detail: 'Only the administrator ...' }), 'admin');
  assert.equal(errorCode(404, { detail: 'This scan has ended.' }), 'ended');
  assert.equal(errorCode(500, null), 'bad_answer');
});

test('a scanner with a feeder starts with the feeder, in grey, one-sided', () => {
  assert.deepEqual(startChoices({ flatbed: true, feeder: true, two_sided: true }), { source: 'Feeder', color: 'Grayscale8', duplex: false });
  assert.deepEqual(startChoices({ flatbed: true, feeder: false }), { source: 'Platen', color: 'Grayscale8', duplex: false });
  assert.equal(startChoices(null).source, 'Platen');
});

test('a page moves one place, and not past the ends', () => {
  assert.deepEqual(moved(['a', 'b', 'c'], 'b', -1), ['b', 'a', 'c']);
  assert.deepEqual(moved(['a', 'b', 'c'], 'b', 1), ['a', 'c', 'b']);
  assert.deepEqual(moved(['a', 'b', 'c'], 'a', -1), ['a', 'b', 'c']);
  assert.deepEqual(moved(['a', 'b', 'c'], 'c', 1), ['a', 'b', 'c']);
  assert.deepEqual(moved(['a', 'b'], 'x', 1), ['a', 'b']);
  assert.ok(POLL_MS >= 500);
});

test('every error code of the engine has its own sentence', () => {
  const client = read('backend/app/services/escl_client.py');
  const doc = client.match(/class ScannerError[\s\S]*?"""([\s\S]*?)"""/)[1];
  const codes = doc.split(/code:/)[1].split('.')[0].split(',').map((c) => c.trim()).filter(Boolean);
  const texts = read('frontend/src/utils/scanTexts.js');
  assert.ok(codes.length >= 10, codes.join(' '));
  for (const code of codes.filter((c) => c !== 'bad_answer')) assert.match(texts, new RegExp(`\\b${code}: \\(\\) => t\\(`), code);
  for (const code of ['too_many_pages', 'admin', 'ended']) assert.match(texts, new RegExp(`\\b${code}: \\(\\) => t\\(`), code);
});

test('the Inbox opens the Scan window', () => {
  const inbox = read('frontend/src/components/Inbox.jsx');
  assert.match(inbox, /<ScanDialog token=\{token\}/);
  assert.match(inbox, /t\('Scan a letter'\)/);
});

test('a typed address may carry a port, brackets or a whole link', () => {
  assert.deepEqual(parseAddress(' 192.168.1.40 '), { host: '192.168.1.40' });
  assert.deepEqual(parseAddress('scanner.local:8080'), { host: 'scanner.local', port: 8080 });
  assert.deepEqual(parseAddress('127.0.0.1:8765'), { host: '127.0.0.1', port: 8765 });
  assert.deepEqual(parseAddress('[fe80::1]:443'), { host: 'fe80::1', port: 443 });
  assert.deepEqual(parseAddress('[fd00::5]'), { host: 'fd00::5' });
  assert.deepEqual(parseAddress('http://192.168.1.40:8080/eSCL/'), { host: '192.168.1.40', port: 8080, https: false, rs: 'eSCL' });
  assert.deepEqual(parseAddress('https://printer.local'), { host: 'printer.local', port: 443, https: true });
  assert.deepEqual(parseAddress('fe80::1'), { host: 'fe80::1' });   // a bare IPv6 address is not host:port
});

test('a saved scanner can be removed from the list, with the route the engine has', () => {
  const dialog = read('frontend/src/components/ScanDialog.jsx');
  const api = read('backend/app/api/scanner.py');
  assert.match(api, /@router\.delete\("\/devices\/\{scanner_id\}"\)/);
  assert.match(dialog, /call\(`\/devices\/\$\{device\.id\}`, \{ method: 'DELETE' \}\)/);
  assert.match(dialog, /onClick=\{\(\) => forget\(d\)\}/);
  assert.match(dialog, /aria-label=\{`\$\{t\('Remove scanner'\)\}: /);   // says which scanner it removes
});

test('the Scan window opens its help article, and the article is there in every help language', () => {
  const dialog = read('frontend/src/components/ScanDialog.jsx');
  assert.match(dialog, /<HelpButton topic="scanning#scan"/);
  const features = JSON.parse(read('frontend/help/features.json'));
  assert.ok(features.order.includes('scanning'));
  for (const lang of features.languages) {
    const page = read(`frontend/help/${lang}/scanning.md`);
    for (const anchor of ['{#scan}', '{#find}', '{#messages}', '{#folder}', '{#phone}', '{#tips}']) assert.ok(page.includes(anchor), `${lang} ${anchor}`);
  }
});

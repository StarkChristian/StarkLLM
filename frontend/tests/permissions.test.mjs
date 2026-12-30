// Who may do what (PermissionsPage.jsx, utils/permissions.js): which cells offer a choice, which are fixed and why, the
// site a user types, the rows of the page, and every text of the page in every language.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { choicesFor, fixedWhy, hostFromText, rowsOf } from '../src/utils/permissions.js';

const dict = (code) => JSON.parse(readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
const src = readFileSync(new URL('../src/components/PermissionsPage.jsx', import.meta.url), 'utf8');
const CODES = ['de', 'es', 'fr', 'it', 'pt', 'tr', 'ar', 'fa', 'zh', 'ja'];

test('sending, paying and deleting never offer "allow"; a connection\'s changes ask at least', () => {
  for (const kind of ['site', 'connection']) assert.deepEqual(choicesFor(kind, 'outward'), ['ask', 'never']);
  assert.deepEqual(choicesFor('site', 'read'), ['allow', 'ask', 'never']);
  assert.deepEqual(choicesFor('connection', 'read'), ['allow', 'ask', 'never']);
  assert.deepEqual(choicesFor('connection', 'prepare'), ['ask', 'never']);
  assert.deepEqual(choicesFor('site', 'prepare'), [], 'fixed in this version');
  assert.deepEqual(choicesFor('local', 'read'), []);
  assert.deepEqual(choicesFor('site', 'user'), []);
  assert.equal(fixedWhy('site', 'prepare', { read: 'allow' }), 'fields');
  assert.equal(fixedWhy('connection', 'outward', { read: 'never' }), 'closed');
  assert.equal(fixedWhy('connection', 'read', { read: 'never' }), '');
});

test('a typed site becomes its host; other things are refused', () => {
  assert.equal(hostFromText('example.org'), 'example.org');
  assert.equal(hostFromText(' https://WWW.Example.ORG/path?x=1 '), 'example.org');
  assert.equal(hostFromText('shop.example.co.uk.'), 'shop.example.co.uk');
  for (const bad of ['', 'example', 'exa mple.org', 'ftp://example.org', 'javascript:alert(1)', 'http://user:pw@example.org', '127.0.0.1', 'localhost', 'app.localhost', 'x'.repeat(300)]) {
    assert.equal(hostFromText(bad), '', bad);
  }
});

test('rows: sites set by the user and just typed, sorted; connections with their levels', () => {
  const list = { rows: [
    { key: 'site:z.example', subject: { kind: 'site', host: 'z.example' }, levels: { read: 'never', prepare: 'allow', outward: 'ask' } },
    { key: 'connection:files', subject: { kind: 'connection', id: 'files' }, levels: { read: 'allow', prepare: 'ask', outward: 'ask' } },
  ] };
  const typed = [{ key: 'site:a.example', subject: { kind: 'site', host: 'a.example' }, name: 'a.example', levels: { read: 'allow', prepare: 'allow', outward: 'ask' } },
    { key: 'site:z.example', subject: { kind: 'site', host: 'z.example' }, name: 'z.example', levels: {} }];
  const conns = [{ key: 'connection:files', subject: { kind: 'connection', id: 'files' }, name: 'Files', levels: { read: 'allow', prepare: 'ask', outward: 'ask' } },
    { key: '', subject: {}, name: 'broken', levels: null }];
  const r = rowsOf(list, typed, conns);
  assert.deepEqual(r.sites.map((s) => [s.name, s.set]), [['a.example', false], ['z.example', true]]);
  assert.deepEqual(r.connections.map((c) => [c.name, c.set]), [['Files', true]]);
  assert.deepEqual(rowsOf(null, null, null), { sites: [], connections: [] });
});

test('every text of the page is in every language', () => {
  const keys = [...src.matchAll(/\bt\('((?:[^'\\]|\\.)*)'\)/g)].map((m) => m[1]);
  assert.ok(keys.length > 15);
  for (const code of CODES) {
    const d = dict(code);
    for (const k of keys) assert.ok(d[k], `${code}: ${k}`);
  }
  // the Persian word for "computer" in its plain form only
  const fa = JSON.stringify(dict('fa'));
  assert.ok(!fa.includes('\u0631\u0627\u06cc\u0627\u0646\u0647\u0654'));
});

test('a choice is passed to the desktop app, which asks once more for a widening; the page has no way around it', () => {
  assert.ok(src.includes('bridge.set(subject, cls, level)'));
  assert.ok(!/ipcRenderer|confirmed:\s*true/.test(src));
});

test('the two rows of the web: reading only, all three levels, shown on the page', async () => {
  const { WEB_SUBJECTS } = await import('../src/utils/permissions.js');
  assert.deepEqual(WEB_SUBJECTS, [{ kind: 'web', what: 'search' }, { kind: 'web', what: 'read' }]);
  assert.deepEqual(choicesFor('web', 'read'), ['allow', 'ask', 'never']);
  assert.deepEqual(choicesFor('web', 'prepare'), []);
  assert.deepEqual(choicesFor('web', 'outward'), []);
  const page = readFileSync(new URL('../src/components/PermissionsPage.jsx', import.meta.url), 'utf8');
  assert.match(page, /<WebTable rows=\{web\} onChange=\{change\} \/>/);
  assert.match(page, /t\('Search the web'\)/);
  assert.match(page, /t\('Read web pages'\)/);
});

test('the routines rows: fixed, read only, never outward', async () => {
  const { readFileSync: rf } = await import('node:fs');
  const page = rf(new URL('../src/components/PermissionsRoutines.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(page, /<select|method: 'PUT'|method: 'POST'/);   // the page cannot change these rows
  assert.match(rf(new URL('../src/components/PermissionsPage.jsx', import.meta.url), 'utf8'), /<PermissionsRoutines token=\{token\} \/>/);
});

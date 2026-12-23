// The message box asks before a password, PIN, one-time code, card number or IBAN is sent (utils/secretGuard.js). The
// cases are the engine's (backend/tests/fixtures/secret_texts.json), so the app and the engine find the same texts.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { secretKind, secretNumber } from '../src/utils/secretGuard.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const cases = JSON.parse(fs.readFileSync(path.join(here, '..', '..', 'backend', 'tests', 'fixtures', 'secret_texts.json'), 'utf8'));
const read = (...p) => fs.readFileSync(path.join(here, '..', 'src', ...p), 'utf8').replace(/\r\n/g, '\n');

test('a password, PIN, code or card number is found, in every language of the app', () => {
  const missed = cases.secret.filter(([, text, kind]) => kind !== 'account' && !secretKind(text));
  assert.deepEqual(missed, []);
  for (const [lang, text, kind] of cases.secret) if (kind === 'card') assert.equal(secretKind(text), 'card', `${lang}: ${text}`);
  const langs = new Set(cases.secret.map(([lang]) => lang));
  for (const lang of ['en', 'de', 'es', 'fr', 'it', 'pt', 'tr', 'zh', 'ja', 'ar', 'fa']) assert.ok(langs.has(lang), lang);
});

test('an IBAN does not stop a message: people ask about the one printed on a bill (the engine keeps it out of memory)', () => {
  const ibans = cases.secret.filter(([, , kind]) => kind === 'account');
  assert.ok(ibans.length >= 4);
  for (const [lang, text] of ibans) {
    assert.equal(secretKind(text), '', `${lang}: ${text}`);
    assert.equal(secretNumber(text), 'account', `${lang}: ${text}`);
  }
});

test('amounts, dates, years, postcodes, phone and customer numbers and questions about a PIN are no secret', () => {
  assert.deepEqual(cases.plain.filter(([, text]) => secretKind(text)), []);
});

test('the message box asks before sending such a text and keeps it when the user changes it', () => {
  const bar = read('components', 'InputBar.jsx');
  assert.match(bar, /secretKind\(written\)/);
  assert.match(bar, /<ConfirmDialog[^>]*title=\{t\('This looks like a password, PIN or code'\)\}/s);
  assert.match(bar, /onConfirm=\{\(\) => \{ setSecretAsk\(false\); handleSend\(true\); \}\}/);
  assert.match(bar, /onCancel=\{\(\) => setSecretAsk\(false\)\}/);
});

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

// "Remember this" and the memory panel: a secret is saved only after the user answered the question with yes
const { sendMemoryText } = await import('../src/utils/memory.js');
const reply = (status, body) => ({ ok: status === 200, status, json: async () => body });
function engine() {
  const calls = [];
  const doFetch = async (url, init) => {
    const body = init.body ? JSON.parse(init.body) : null;
    calls.push({ url, method: init.method, body });
    if (body && body.content === 'note for AI') return reply(422, { detail: { code: 'addresses_ai' } });
    if (body && /PIN|IBAN/.test(body.content || '') && body.confirm_secret !== true) return reply(422, { detail: { code: 'secret' } });
    return reply(200, { id: 'm1', content: body && body.content });
  };
  return { calls, doFetch };
}

test('saving a secret to memory asks first: yes saves it, no saves nothing', async () => {
  for (const content of ['My PIN is 4711', 'IBAN DE89 3704 0044 0532 0130 00']) {
    const no = engine();
    assert.deepEqual(await sendMemoryText(no.doFetch, '/m', { method: 'POST' }, { content, chat_id: 3 }, async () => false), { cancelled: true });
    assert.equal(no.calls.length, 1);                                    // nothing is sent again after "Do not save"
    assert.equal(no.calls[0].body.confirm_secret, undefined);            // and never a yes the user did not give
    const yes = engine();
    let asked = 0;
    const out = await sendMemoryText(yes.doFetch, '/m', { method: 'POST' }, { content, chat_id: 3 }, async () => { asked += 1; return true; });
    assert.equal(out.saved.content, content);
    assert.equal(asked, 1);
    assert.deepEqual(yes.calls.map((c) => c.body), [{ content, chat_id: 3 }, { content, chat_id: 3, confirm_secret: true }]);
    const closed = engine();                                             // no way to ask: it is not saved
    assert.deepEqual(await sendMemoryText(closed.doFetch, '/m', { method: 'POST' }, { content }), { cancelled: true });
    assert.equal(closed.calls.length, 1);
  }
});

test('ordinary text is saved without a question, and another refusal stays a refusal', async () => {
  const e = engine();
  const never = async () => { throw new Error('asked'); };
  assert.equal((await sendMemoryText(e.doFetch, '/m', { method: 'POST' }, { content: 'I like tea.' }, never)).saved.content, 'I like tea.');
  assert.deepEqual(await sendMemoryText(e.doFetch, '/m', { method: 'POST' }, { content: 'note for AI' }, never), { code: 'addresses_ai', status: 422 });
  assert.equal((await sendMemoryText(e.doFetch, '/m/1/still-true', { method: 'POST' }, undefined, never)).saved.id, 'm1');
  assert.equal(e.calls[2].body, null);
});

test('both places that save memory ask with the same dialog, in the app\'s own words', () => {
  for (const f of ['RememberThis.jsx', 'MemoryManager.jsx']) {
    const src = read('components', f);
    assert.match(src, /useSecretSaveAsk\(\)/, f);
    assert.match(src, /sendMemoryText\(fetch, [^)]*askSecret\)/, f);
    assert.match(src, /\{secretDialog\}/, f);
    assert.ok(!/confirm_secret/.test(src), f);                           // only sendMemoryText adds it, after a yes
  }
  const ask = read('components', 'SecretSaveAsk.jsx');
  assert.match(ask, /t\('Save this in memory\?'\)/);
  assert.match(ask, /confirmLabel=\{t\('Save anyway'\)\}/);
  assert.match(ask, /cancelLabel=\{t\('Do not save'\)\}/);
});

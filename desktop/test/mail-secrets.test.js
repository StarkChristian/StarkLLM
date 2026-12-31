// Letters from e-mail (docs/mail-import.md): the passwords of the mail accounts are kept only wrapped by the key store.
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const { fakeEngine } = require('../testdata/fake-engine');
const os = require('os');
const path = require('path');
const { createMemoryKeyStore } = require('../data-key');
const { MailSecrets, deliverPasswords, forgetPasswords } = require('../mail-secrets');

const PASSWORD = 'test-app-password-' + crypto.randomBytes(6).toString('hex');   // made up for the test

function tmpDir() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'mail-secrets-'));
}

test('a password is stored wrapped by the key store, never in plain text', async () => {
  const dir = tmpDir();
  const secrets = new MailSecrets({ dir, keyStore: createMemoryKeyStore() });
  await secrets.set(7, PASSWORD);
  const raw = fs.readFileSync(path.join(dir, 'mail-secrets.json'), 'utf8');
  assert.ok(!raw.includes(PASSWORD));
  assert.ok(!raw.includes(Buffer.from(PASSWORD).toString('base64')));
  assert.deepEqual(secrets.ids(), [7]);
  assert.deepEqual(await secrets.passwords(), { 7: PASSWORD });
  assert.deepEqual(await secrets.passwords([8]), {});
  assert.equal(secrets.remove(7), true);
  assert.deepEqual(await secrets.passwords(), {});
});

test('without a key store nothing is written', async () => {
  const dir = tmpDir();
  const secrets = new MailSecrets({ dir, keyStore: createMemoryKeyStore({ available: false }) });
  await assert.rejects(secrets.set(1, PASSWORD), (e) => e.code === 'no-key-store');
  assert.equal(fs.existsSync(path.join(dir, 'mail-secrets.json')), false);
  await assert.rejects(new MailSecrets({ dir, keyStore: createMemoryKeyStore() }).set('x', PASSWORD), (e) => e.code === 'bad-account');
  await assert.rejects(new MailSecrets({ dir, keyStore: createMemoryKeyStore() }).set(1, ''), (e) => e.code === 'bad-password');
});

test('a password of another Windows account (another key) is left out, not shown', async () => {
  const dir = tmpDir();
  await new MailSecrets({ dir, keyStore: createMemoryKeyStore() }).set(3, PASSWORD);
  assert.deepEqual(await new MailSecrets({ dir, keyStore: createMemoryKeyStore() }).passwords(), {});
});

test('our engine gets the passwords encrypted, and forgets them on request', async () => {
  const e = fakeEngine({ secret: 's3cret', answer: () => ({ status: 200, body: { known: [7], unknown: [9] } }) });
  const r = await deliverPasswords({ apiUrl: 'http://127.0.0.1:8000', secret: 's3cret', passwords: { 7: PASSWORD, 9: 'x' }, fetchImpl: e.fetchImpl });
  assert.deepEqual(r, { ok: true, known: [7], unknown: [9] });
  assert.equal(e.urls[1], 'http://127.0.0.1:8000/api/v1/mail/internal/passwords');
  assert.deepEqual(e.seen[0].value, { passwords: { 7: PASSWORD, 9: 'x' } });
  assert.ok(!e.seen[0].body.includes(PASSWORD));
  assert.deepEqual(await deliverPasswords({ apiUrl: 'http://127.0.0.1:8000', secret: 's', passwords: {}, fetchImpl: e.fetchImpl }), { ok: true, known: [], unknown: [] });
  assert.equal(e.urls.length, 2);   // nothing to hand over: no request
  await forgetPasswords({ apiUrl: 'http://127.0.0.1:8000', secret: 's3cret', fetchImpl: e.fetchImpl });
  assert.equal(e.urls[3], 'http://127.0.0.1:8000/api/v1/mail/internal/forget');
  assert.deepEqual(e.seen[1].value, { ids: null });
});

test('only the app page may store a password, and the page has no way to read one back', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  const handlers = main.slice(main.indexOf('function registerMailHandlers'), main.indexOf('function registerMailHandlers') + 2500);
  assert.match(handlers, /fromAppPage\(event\)/);
  assert.match(handlers, /'mail:set-password'/);
  const start = preload.indexOf('mail: {');
  const bridge = preload.slice(start, preload.indexOf('\n  },', start));
  assert.match(bridge, /setPassword/);
  assert.doesNotMatch(bridge, /\bgetPassword|\bpasswords\(|\bread\(/);
});

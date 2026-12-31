// A Mac reads its Keychain only through the calls of safeStorage that return a promise (keychain-gate.js): they run on
// a worker thread, so a question of macOS never holds the main thread. They use the same sealed format as the plain
// calls ("v10": AES-128-CBC under a key made from the Keychain password), so what earlier versions sealed with the
// plain calls still opens. This fake safeStorage seals in that format and counts every plain call.
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createKeychainGate } = require('../keychain-gate');
const { DataKeyManager, createSafeStorageKeyStore } = require('../data-key');
const { MailSecrets } = require('../mail-secrets');
const { CloudKeys } = require('../cloud-key');
const { BackupScheduler } = require('../backup-schedule');
const { loadCertificate } = require('../phone-keep');
const browser = require('../browser-core');

function v10(password = 'keychain password') {
  const key = crypto.pbkdf2Sync(password, 'saltysalt', 1003, 16, 'sha1');
  const iv = Buffer.alloc(16, 0x20);
  const seal = (text) => { const c = crypto.createCipheriv('aes-128-cbc', key, iv); return Buffer.concat([Buffer.from('v10'), c.update(String(text), 'utf8'), c.final()]); };
  const open = (buf) => {
    if (buf.subarray(0, 3).toString() !== 'v10') throw new Error('not sealed here');
    const d = crypto.createDecipheriv('aes-128-cbc', key, iv);
    return Buffer.concat([d.update(buf.subarray(3)), d.final()]).toString('utf8');
  };
  const s = { plain: 0 };
  // how the versions before sealed: the plain calls (on a Mac right after the yes of macOS)
  s.before = { isEncryptionAvailable: () => true, encryptString: seal, decryptString: open };
  const plain = (fn) => (...a) => { s.plain += 1; return fn(...a); };
  s.api = {
    isEncryptionAvailable: plain(() => true), encryptString: plain(seal), decryptString: plain(open),
    isAsyncEncryptionAvailable: async () => true,
    encryptStringAsync: async (text) => seal(text),
    decryptStringAsync: async (buf) => ({ shouldReEncrypt: false, result: open(buf) }),
  };
  return s;
}
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'keychain-format-'));
async function openGate(s) {
  const gate = createKeychainGate({ safeStorage: s.api, platform: 'darwin' });
  assert.equal(await gate.ask(), true);
  return gate;
}

test('a Mac: sealing and opening never use the plain calls, before or after the yes', async () => {
  const s = v10();
  const gate = createKeychainGate({ safeStorage: s.api, platform: 'darwin' });
  assert.equal(gate.available(), false);
  await assert.rejects(gate.sealText('x'), (e) => e.code === 'keychain-asking');
  await gate.ask();
  const sealed = await gate.sealText('secret');
  assert.equal(sealed.subarray(0, 3).toString(), 'v10');
  assert.equal(await gate.openText(sealed), 'secret');
  const store = gate.keyStore();
  assert.equal(store.isAvailable(), true);
  assert.deepEqual(await store.unwrap(await store.wrap(Buffer.from([1, 2, 3]))), Buffer.from([1, 2, 3]));
  assert.equal(s.plain, 0, 'no plain call: the main thread never reads the Keychain');
});

test('a Mac: what earlier versions sealed opens as before (data key, mail, online keys, backup, phone link, web lists)', async () => {
  const s = v10();
  const dir = tmp();
  const before = createSafeStorageKeyStore(s.before);
  // written the way the versions before wrote them
  const { recoveryKey } = await new DataKeyManager({ dir, keyStore: before }).create();
  const key = await new DataKeyManager({ dir, keyStore: before }).load();
  await new MailSecrets({ dir, keyStore: before }).set(7, 'mail password');
  assert.equal(await new CloudKeys({ dir, keyStore: before }).set({ id: 3, name: 'anna' }, 'sk-' + 'a'.repeat(40), ''), 'store');
  fs.writeFileSync(path.join(dir, 'backup-passphrase.wrapped'), await before.wrap(Buffer.from('backup passphrase', 'utf8')));
  const cert = await loadCertificate({ dir, seal: (t) => s.before.encryptString(t).toString('base64'), unseal: (d) => s.before.decryptString(Buffer.from(d, 'base64')) });
  const lists = browser.createProfile({ dir: path.join(dir, 'browser'), account: 'anna', seal: s.before.encryptString, unseal: s.before.decryptString });
  lists.addFavourite('https://www.aachen.de/', 'Stadt Aachen');
  assert.equal(lists.save(), true);

  // opened by this version on a Mac
  const gate = await openGate(s);
  const ks = gate.keyStore();
  assert.ok((await new DataKeyManager({ dir, keyStore: ks }).load()).equals(key));
  assert.deepEqual(await new MailSecrets({ dir, keyStore: ks }).passwords(), { 7: 'mail password' });
  assert.equal((await new CloudKeys({ dir, keyStore: ks }).entry({ id: 3, name: 'anna' })).key, 'sk-' + 'a'.repeat(40));
  assert.equal(await new BackupScheduler({ dir, keyStore: ks, getApi: () => null }).passphrase(), 'backup passphrase');
  const again = await loadCertificate({ dir, seal: async (t) => (await gate.sealText(t)).toString('base64'), unseal: (d) => gate.openText(Buffer.from(d, 'base64')) });
  assert.equal(again.keyPem, cert.keyPem);
  assert.equal(again.created, undefined, 'the same certificate: the phones need not pair again');
  const sealer = gate.sealer();
  const reopened = browser.createProfile({ dir: path.join(dir, 'browser'), account: 'anna', seal: sealer.seal, unseal: sealer.unseal });
  await reopened.loaded();
  assert.equal(reopened.favourites()[0].title, 'Stadt Aachen');
  assert.ok(recoveryKey);
  assert.equal(s.plain, 0);
});

test('a Mac: what this version seals opens with the plain calls too (going back to an earlier version keeps the data)', async () => {
  const s = v10();
  const dir = tmp();
  const gate = await openGate(s);
  const { recoveryKey } = await new DataKeyManager({ dir, keyStore: gate.keyStore() }).create();
  const key = await new DataKeyManager({ dir, keyStore: gate.keyStore() }).load();
  await new MailSecrets({ dir, keyStore: gate.keyStore() }).set(1, 'pw');
  const before = createSafeStorageKeyStore(s.before);
  assert.ok((await new DataKeyManager({ dir, keyStore: before }).load()).equals(key));
  assert.deepEqual(await new MailSecrets({ dir, keyStore: before }).passwords(), { 1: 'pw' });
  assert.ok(recoveryKey);
  assert.equal(s.plain, 0);
});

test('web lists: a change made while the saved lists are still being opened is kept, and written after them', async () => {
  const s = v10();
  const dir = tmp();
  const first = browser.createProfile({ dir, account: 'anna', seal: s.before.encryptString, unseal: s.before.decryptString });
  first.addFavourite('https://saved.example/', 'saved');
  first.save();
  const gate = await openGate(s);
  const { seal, unseal } = gate.sealer();
  const p = browser.createProfile({ dir, account: 'anna', seal, unseal });
  p.addFavourite('https://new.example/', 'new');
  assert.equal(p.save(), true);
  await p.loaded();
  await p.written();
  assert.deepEqual(p.favourites().map((f) => f.title), ['new', 'saved']);
  const back = browser.createProfile({ dir, account: 'anna', seal: s.before.encryptString, unseal: s.before.decryptString });
  assert.deepEqual(back.favourites().map((f) => f.title), ['new', 'saved']);
  assert.equal(s.plain, 0);
});

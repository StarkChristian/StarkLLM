const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { fakeEngine } = require('../testdata/fake-engine');
const {
  DataKeyManager, DataKeyError, createMemoryKeyStore, createSafeStorageKeyStore,
  formatRecoveryKey, parseRecoveryKey, deliverKey
} = require('../data-key');

const FAST = { N: 2 ** 10, r: 8, p: 1 };           // scrypt settings that are cheap enough for tests

function manager(keyStore = createMemoryKeyStore()) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'datakey-'));
  return { dir, keyStore, m: new DataKeyManager({ dir, keyStore, scrypt: FAST }) };
}

function allFilesContain(dir, needle) {
  return fs.readdirSync(dir).some((f) => {
    const raw = fs.readFileSync(path.join(dir, f));
    return raw.includes(needle) || raw.includes(Buffer.from(needle.toString('base64')));
  });
}

test('a new key is created, wrapped and can be loaded again; the key itself is never written', async () => {
  const { dir, m } = manager();
  const { recoveryKey } = await m.create();
  const key = await m.load();
  assert.strictEqual(key.length, 32);
  assert.match(recoveryKey, /^([A-Z2-7]{5}-){10}[A-Z2-7]{5}$/);
  assert.ok(!allFilesContain(dir, key), 'plain key found on disk');
  assert.deepStrictEqual(m.status(), { keyStoreAvailable: true, hasKey: true, passphrase: false, hasRecovery: true });
  await assert.rejects(m.create(), (e) => e.code === 'exists');
});

test('the recovery key is not stored and opens the key on a new PC', async () => {
  const a = manager();
  const { recoveryKey } = await a.m.create();
  const key = await a.m.load();
  assert.ok(!allFilesContain(a.dir, Buffer.from(recoveryKey)));
  // new PC: the data folder (with the recovery envelope) is there, but the Windows key store is a different one
  const b = manager(createMemoryKeyStore());
  fs.copyFileSync(path.join(a.dir, 'data-key.recovery.json'), path.join(b.dir, 'data-key.recovery.json'));
  await assert.rejects(b.m.load(), (e) => e.code === 'no-key');
  const again = await b.m.recover(recoveryKey.toLowerCase().replace(/-/g, ' '));   // typed in lower case with spaces
  assert.ok(again.equals(key));
  assert.ok((await b.m.load()).equals(key));                                          // now wrapped for this PC
});

test('a key store that cannot open the wrapped key gives a clear error', async () => {
  const a = manager();
  await a.m.create();
  const other = new DataKeyManager({ dir: a.dir, keyStore: createMemoryKeyStore(), scrypt: FAST });   // other Windows user
  await assert.rejects(other.load(), (e) => e instanceof DataKeyError && e.code === 'key-store-failed' && /recovery key/.test(e.message));
});

test('typos and foreign recovery keys are refused', async () => {
  const a = manager();
  const { recoveryKey } = await a.m.create();
  const chars = recoveryKey.split('');
  const i = chars.findIndex((c) => c !== '-');
  chars[i] = chars[i] === 'A' ? 'B' : 'A';
  assert.strictEqual(parseRecoveryKey(chars.join('')), null);                 // checksum catches one wrong character
  assert.strictEqual(parseRecoveryKey('too short'), null);
  await assert.rejects(a.m.recover(chars.join('')), (e) => e.code === 'bad-recovery-key');
  const other = manager();
  const foreign = (await other.m.create()).recoveryKey;
  await assert.rejects(a.m.recover(foreign), (e) => e.code === 'wrong-recovery-key');
});

test('recovery key text round trip', () => {
  for (let i = 0; i < 50; i++) {
    const raw = crypto.randomBytes(32);
    assert.ok(parseRecoveryKey(formatRecoveryKey(raw)).equals(raw));
  }
});

test('without a key store nothing is created', async () => {
  const { m } = manager(createMemoryKeyStore({ available: false }));
  await assert.rejects(m.create(), (e) => e.code === 'no-key-store');
});

test('passphrase mode: the key store copy is removed and the passphrase is needed', async () => {
  const { dir, m } = manager();
  await m.create();
  const key = await m.load();
  await m.enablePassphrase('a long passphrase 12', key);
  assert.ok(!fs.existsSync(path.join(dir, 'data-key.wrapped')));
  assert.ok(!allFilesContain(dir, key));
  await assert.rejects(m.load(), (e) => e.code === 'passphrase-needed');
  await assert.rejects(m.load('wrong passphrase'), (e) => e.code === 'wrong-passphrase');
  assert.ok((await m.load('a long passphrase 12')).equals(key));
  await assert.rejects(m.enablePassphrase('too short', key), (e) => e.code === 'weak-passphrase');
  await m.disablePassphrase('a long passphrase 12');
  assert.ok((await m.load()).equals(key));
  assert.strictEqual(m.status().passphrase, false);
});

test('the same key installed again makes no second copy of it', async () => {
  const { dir, m } = manager();
  await m.create();
  const key = await m.load();
  await m.install(Buffer.from(key));
  assert.ok(!fs.existsSync(path.join(dir, 'data-key.previous')));
  assert.ok((await m.load()).equals(key));
});

test('with a passphrase nothing that opens without it stays on the PC', async () => {
  const ks = createMemoryKeyStore();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-key-'));
  const m = new DataKeyManager({ dir, keyStore: ks, scrypt: FAST });
  const opened = async () => {
    const found = [];
    for (const f of fs.readdirSync(dir)) { try { if ((await ks.unwrap(fs.readFileSync(path.join(dir, f)))).length === 32) found.push(f); } catch { /* not a key */ } }
    return found;
  };
  await m.create();
  const key = await m.load();
  // a copy of the current key, as versions up to 2.7.0 left it
  fs.copyFileSync(path.join(dir, 'data-key.wrapped'), path.join(dir, 'data-key.previous'));
  await m.enablePassphrase('a long passphrase 12', key);
  assert.deepEqual(await opened(), []);
  assert.ok(!fs.existsSync(path.join(dir, 'data-key.previous-passphrase.json')), 'it was the current key: no copy kept');
  // a really older key is kept, locked with the passphrase
  await m.disablePassphrase('a long passphrase 12');
  const newer = crypto.randomBytes(32);
  await m.install(newer);
  assert.ok(fs.existsSync(path.join(dir, 'data-key.previous')));
  await m.enablePassphrase('another passphrase 34', newer);
  assert.deepEqual(await opened(), []);
  const env = JSON.parse(fs.readFileSync(path.join(dir, 'data-key.previous-passphrase.json'), 'utf8'));
  fs.writeFileSync(path.join(dir, 'data-key.passphrase.json'), JSON.stringify(env));
  assert.ok((await m.load('another passphrase 34')).equals(key), 'the passphrase opens the older key');
});

test('a copy left by an older version is locked when the passphrase is entered', async () => {
  const ks = createMemoryKeyStore();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-key-'));
  const m = new DataKeyManager({ dir, keyStore: ks, scrypt: FAST });
  await m.create();
  const key = await m.load();
  await m.enablePassphrase('a long passphrase 12', key);
  const older = crypto.randomBytes(32);
  fs.writeFileSync(path.join(dir, 'data-key.previous'), await ks.wrap(older));
  await assert.rejects(m.load('wrong passphrase'));
  assert.ok(fs.existsSync(path.join(dir, 'data-key.previous')));
  assert.ok((await m.load('a long passphrase 12')).equals(key));
  assert.ok(!fs.existsSync(path.join(dir, 'data-key.previous')));
  assert.ok(fs.existsSync(path.join(dir, 'data-key.previous-passphrase.json')));
  m.forget();
  assert.deepEqual(fs.readdirSync(dir), []);
});

test('no locked previous key is written over, and forget removes all of them', async () => {
  const ks = createMemoryKeyStore();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-key-'));
  const m = new DataKeyManager({ dir, keyStore: ks, scrypt: FAST });
  await m.create();
  await m.enablePassphrase('a long passphrase 12', await m.load());
  const older = [1, 2, 3, 4].map(() => crypto.randomBytes(32));
  for (const key of older) {
    fs.writeFileSync(path.join(dir, 'data-key.previous'), await ks.wrap(key));
    await m.load('a long passphrase 12');
  }
  const locked = fs.readdirSync(dir).filter((f) => f.startsWith('data-key.previous-passphrase'));
  assert.deepEqual(locked.sort(), ['data-key.previous-passphrase-2.json', 'data-key.previous-passphrase-3.json', 'data-key.previous-passphrase-4.json', 'data-key.previous-passphrase.json']);
  const current = fs.readFileSync(path.join(dir, 'data-key.passphrase.json'));
  const opened = [];
  for (const f of locked) { fs.copyFileSync(path.join(dir, f), path.join(dir, 'data-key.passphrase.json')); opened.push((await m.load('a long passphrase 12')).toString('hex')); }
  assert.deepEqual(opened.sort(), older.map((k) => k.toString('hex')).sort(), 'the passphrase opens each of them');
  fs.writeFileSync(path.join(dir, 'data-key.passphrase.json'), current);
  fs.writeFileSync(path.join(dir, 'data-key.previous-passphrase-x.json'), 'not ours');
  m.forget();
  assert.deepEqual(fs.readdirSync(dir), ['data-key.previous-passphrase-x.json']);
});

test('installing a key from a restored backup keeps the previous one', async () => {
  const { dir, m } = manager();
  await m.create();
  const old = await m.load();
  const restored = crypto.randomBytes(32);
  const { recoveryKey } = await m.install(restored);
  assert.ok((await m.load()).equals(restored));
  assert.ok(fs.existsSync(path.join(dir, 'data-key.previous')));
  assert.ok((await m.recover(recoveryKey)).equals(restored));                         // the new recovery key matches the new key
  assert.ok(!(await m.load()).equals(old));
  await assert.rejects(m.install(Buffer.alloc(5)), (e) => e.code === 'bad-key');
});

test('forget removes every copy of the key', async () => {
  const { dir, m } = manager();
  await m.create();
  m.forget();
  assert.deepStrictEqual(fs.readdirSync(dir), []);
});

test('a damaged wrapped key is not mistaken for a key', async () => {
  const { dir, m } = manager();
  await m.create();
  const f = path.join(dir, 'data-key.wrapped');
  const bytes = fs.readFileSync(f);
  bytes[20] ^= 1;
  fs.writeFileSync(f, bytes);
  await assert.rejects(m.load(), (e) => e.code === 'key-store-failed');
});

test('safeStorage key store: refuses the Linux plain-text fallback and wraps through Electron', async () => {
  const fake = (backend, avail = true) => ({
    isEncryptionAvailable: () => avail,
    getSelectedStorageBackend: () => backend,
    encryptString: (s) => Buffer.from('enc:' + s),
    decryptString: (b) => b.toString().slice(4)
  });
  assert.strictEqual(createSafeStorageKeyStore(fake('basic_text')).isAvailable(), false);
  assert.strictEqual(createSafeStorageKeyStore(fake('gnome_libsecret', false)).isAvailable(), false);
  const ks = createSafeStorageKeyStore(fake('gnome_libsecret'));
  assert.strictEqual(ks.isAvailable(), true);
  const k = crypto.randomBytes(32);
  assert.ok((await ks.unwrap(await ks.wrap(k))).equals(k));
});

test('deliverKey sends the key encrypted to our engine and reports a refusal', async () => {
  const key = crypto.randomBytes(32);
  const eng = fakeEngine({ secret: 's' });
  assert.deepStrictEqual(await deliverKey({ apiUrl: 'http://127.0.0.1:8000', secret: 's', key, fetchImpl: eng.fetchImpl }), { ok: true });
  assert.strictEqual(eng.urls[1], 'http://127.0.0.1:8000/api/v1/system/protection/unlock');
  assert.strictEqual(eng.seen[0].value.key, key.toString('base64'));
  assert.ok(!eng.seen[0].body.includes(key.toString('base64')));
  const no = fakeEngine({ secret: 's', answer: () => ({ status: 403, body: { detail: 'not the key' } }) });
  assert.deepStrictEqual(await deliverKey({ apiUrl: 'http://127.0.0.1:8000', secret: 's', key, fetchImpl: no.fetchImpl }), { ok: false, status: 403, detail: 'not the key' });
});

test('several keys stored one after the other: each earlier one is still there, also with a passphrase, and forget removes all', async () => {
  const ks = createMemoryKeyStore();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-key-'));
  const m = new DataKeyManager({ dir, keyStore: ks, scrypt: FAST });
  await m.create();
  const all = [(await m.load()).toString('hex')];
  for (let i = 0; i < 3; i++) { const k = crypto.randomBytes(32); await m.install(k); all.push(k.toString('hex')); }
  const kept = () => fs.readdirSync(dir).filter((f) => f.startsWith('data-key.previous'));
  assert.deepEqual((await Promise.all(kept().map(async (f) => (await ks.unwrap(fs.readFileSync(path.join(dir, f)))).toString('hex')))).sort(), all.slice(0, 3).sort());
  assert.equal((await ks.unwrap(fs.readFileSync(path.join(dir, 'data-key.previous')))).toString('hex'), all[2], 'the newest one');
  await m.enablePassphrase('a long passphrase 12', await m.load());
  assert.ok(kept().length === 3 && kept().every((f) => f.endsWith('.json')), 'locked as well');
  await m.install(crypto.randomBytes(32)); // again in passphrase mode: the envelope is kept under a name of its own
  assert.equal(kept().length, 4);
  m.forget();
  assert.deepEqual(fs.readdirSync(dir), []);
});

test('a missing key file: a new key is refused, and after "I do not have the recovery key" the old envelope is kept', async () => {
  const { dir, m } = manager();
  const { recoveryKey } = await m.create();
  const key = await m.load();
  fs.unlinkSync(path.join(dir, 'data-key.wrapped'));
  const before = fs.readFileSync(path.join(dir, 'data-key.recovery.json'));
  await assert.rejects(m.create(), (e) => e.code === 'recovery-exists');
  assert.deepStrictEqual(fs.readdirSync(dir), ['data-key.recovery.json']);
  assert.ok(fs.readFileSync(path.join(dir, 'data-key.recovery.json')).equals(before));

  const made = await m.create({ keepOld: true });
  const now = await m.load();
  assert.ok(!now.equals(key));
  const [old] = m.kept('data-key.recovery');
  assert.match(old, /^data-key\.recovery\.old-\d{8}T\d{6}Z\.json$/);
  assert.ok(fs.readFileSync(path.join(dir, old)).equals(before));
  // the old recovery key still opens the old data's key, and says that it is the older one
  const f = m.find(recoveryKey);
  assert.ok(f.key.equals(key));
  assert.strictEqual(f.source, 'older');
  assert.match(f.keptAt, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);
  await assert.rejects(m.recover(recoveryKey), (e) => e.code === 'older-data');
  assert.ok((await m.load()).equals(now), 'the key in use stays');
  assert.strictEqual(m.find(made.recoveryKey).source, 'current');
  // "forget" (protection off for good) ends the recovery too: the kept envelope goes with the key
  m.forget();
  assert.deepStrictEqual(fs.readdirSync(dir), []);
  assert.throws(() => m.find(recoveryKey), (e) => e.code === 'wrong-recovery-key');
  assert.ok((await m.create()).recoveryKey);
});

test('two new keys in a row, in the same second: every recovery key still opens its own', async () => {
  const { dir, m } = manager();
  const all = [];
  const at = new Date('2026-11-30T22:45:01.500Z');
  const keep = m.keep.bind(m);
  m.keep = (name) => keep(name, at);
  for (let i = 0; i < 3; i++) {
    const { recoveryKey } = await m.create({ keepOld: i > 0 });
    all.push({ recoveryKey, key: await m.load() });
    fs.unlinkSync(path.join(dir, 'data-key.wrapped'));
  }
  assert.deepStrictEqual(m.kept('data-key.recovery').sort(), ['data-key.recovery.old-20261130T224501Z-2.json', 'data-key.recovery.old-20261130T224501Z.json']);
  for (const { recoveryKey, key } of all) assert.ok(m.find(recoveryKey).key.equals(key));
  assert.strictEqual(m.find(all[2].recoveryKey).source, 'current');
  // the same envelope is not kept twice
  assert.ok(m.keep('data-key.recovery.json'));
  assert.strictEqual(m.keep('data-key.recovery.json'), null);
});

test('a copy or a key store that fails leaves everything as it was', async (t) => {
  const { dir, m, keyStore } = manager();
  const { recoveryKey } = await m.create();
  const key = await m.load();
  fs.unlinkSync(path.join(dir, 'data-key.wrapped'));
  const before = fs.readFileSync(path.join(dir, 'data-key.recovery.json'));
  const same = () => {
    assert.deepStrictEqual(fs.readdirSync(dir), ['data-key.recovery.json']);
    assert.ok(fs.readFileSync(path.join(dir, 'data-key.recovery.json')).equals(before));
    assert.ok(m.find(recoveryKey).key.equals(key));
  };
  const write = fs.writeFileSync;
  t.mock.method(fs, 'writeFileSync', (f, ...rest) => {
    if (/\.old-/.test(String(f))) { write(f, 'half'); throw Object.assign(new Error('no space'), { code: 'ENOSPC' }); }
    return write(f, ...rest);
  });
  await assert.rejects(m.create({ keepOld: true }), /no space/);
  t.mock.restoreAll();
  same();
  t.mock.method(keyStore, 'wrap', () => { throw new Error('key store closed'); });
  await assert.rejects(m.create({ keepOld: true }), /key store closed/);
  t.mock.restoreAll();
  same();
  // the rename that puts the new envelope in place fails: the old one is still the current one (and kept)
  t.mock.method(fs, 'renameSync', () => { throw new Error('rename failed'); });
  await assert.rejects(m.create({ keepOld: true }), /rename failed/);
  t.mock.restoreAll();
  assert.ok(fs.readFileSync(path.join(dir, 'data-key.recovery.json')).equals(before));
  assert.strictEqual(m.find(recoveryKey).source, 'current');
  assert.ok(m.find(recoveryKey).key.equals(key));
});

test('a restored backup keeps the recovery envelope it replaces', async () => {
  const { m } = manager();
  const { recoveryKey } = await m.create();
  const old = await m.load();
  await m.install(crypto.randomBytes(32));
  assert.ok(m.find(recoveryKey).key.equals(old));
  assert.strictEqual(m.find(recoveryKey).source, 'older');
});

test('after forget no recovery file is left, also none of earlier keys', async () => {
  const { dir, m } = manager();
  const texts = [];
  for (let i = 0; i < 3; i++) {
    texts.push((await m.create({ keepOld: i > 0 })).recoveryKey);
    fs.unlinkSync(path.join(dir, 'data-key.wrapped'));
  }
  await m.install(crypto.randomBytes(32));                 // a restored backup keeps the envelope it replaces as well
  assert.ok(m.kept('data-key.recovery').length >= 3);
  m.forget();
  assert.deepStrictEqual(fs.readdirSync(dir).filter((f) => f.startsWith('data-key.recovery')), []);
  assert.deepStrictEqual(fs.readdirSync(dir), []);
  for (const text of texts) assert.throws(() => m.find(text), (e) => e.code === 'wrong-recovery-key');
});

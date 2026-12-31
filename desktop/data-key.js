// The data key of protection at rest (docs/encryption-design.md): a random 32-byte key that the engine uses to protect
// documents and text. This file creates it, keeps it wrapped, and hands it to the engine. The engine never stores it.
//
// Wrapping goes through a KeyStore, so the same code runs with the real Windows key store and with a fake in tests:
//   { name, isAvailable(), wrap(Buffer) -> promise of a Buffer, unwrap(Buffer) -> promise of a Buffer }
// (a promise: on a Mac the Keychain is read on a worker thread, never on the main thread, keychain-gate.js)
// The real one (createSafeStorageKeyStore) uses Electron's safeStorage, which on Windows is protected by DPAPI: only
// the same Windows user on the same PC can unwrap. Wrapped copies of the key in this folder:
//   data-key.wrapped          key store (DPAPI) wrapped: the normal way to start without typing anything
//   data-key.recovery.json    wrapped with the recovery key shown once: for a new PC or a new Windows account
//   data-key.passphrase.json  optional: wrapped with a passphrase (scrypt); then data-key.wrapped is removed
//   data-key.recovery.old-<time>.json  recovery envelopes that a newer key replaced: never overwritten, so a recovery key
//                             that was written down opens the data it was made for; forget() removes them with the key
// Everything uses AES-256-GCM and scrypt/HKDF from Node's own crypto module; nothing is home-made.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { appRequest, EngineTrustError } = require('./engine-trust');

const KEY_BYTES = 32;
const MIN_PASSPHRASE = 12;
const AAD = Buffer.from('starkllm-data-key-v1');
const SCRYPT = { N: 2 ** 15, r: 8, p: 1 };

class DataKeyError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

// --- key stores --------------------------------------------------------------------------------------------------

function createSafeStorageKeyStore(safeStorage) {
  return {
    name: 'electron-safe-storage',
    isAvailable() {
      if (!safeStorage || !safeStorage.isEncryptionAvailable()) return false;
      // Linux without a keyring falls back to a fixed password ("basic_text"): that is not protection.
      if (typeof safeStorage.getSelectedStorageBackend === 'function' && safeStorage.getSelectedStorageBackend() === 'basic_text') return false;
      return true;
    },
    async wrap(buf) {
      return safeStorage.encryptString(buf.toString('base64'));
    },
    async unwrap(buf) {
      return Buffer.from(safeStorage.decryptString(buf), 'base64');
    }
  };
}

// For tests: the same interface, AES-GCM under a secret that lives only in memory.
function createMemoryKeyStore({ secret = crypto.randomBytes(32), available = true } = {}) {
  return {
    name: 'memory (test)',
    isAvailable: () => available,
    async wrap(buf) {
      const iv = crypto.randomBytes(12);
      const c = crypto.createCipheriv('aes-256-gcm', secret, iv);
      return Buffer.concat([iv, c.update(buf), c.final(), c.getAuthTag()]);
    },
    async unwrap(buf) {
      const d = crypto.createDecipheriv('aes-256-gcm', secret, buf.subarray(0, 12));
      d.setAuthTag(buf.subarray(buf.length - 16));
      return Buffer.concat([d.update(buf.subarray(12, buf.length - 16)), d.final()]);
    }
  };
}

// --- envelopes ---------------------------------------------------------------------------------------------------

const b64 = (buf) => buf.toString('base64');

function seal(kek, key, extra = {}) {
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', kek, iv);
  c.setAAD(AAD);
  const ct = Buffer.concat([c.update(key), c.final()]);
  return { v: 1, alg: 'aes-256-gcm', iv: b64(iv), ct: b64(ct), tag: b64(c.getAuthTag()), ...extra };
}

function open(kek, env) {
  try {
    const d = crypto.createDecipheriv('aes-256-gcm', kek, Buffer.from(env.iv, 'base64'));
    d.setAAD(AAD);
    d.setAuthTag(Buffer.from(env.tag, 'base64'));
    return Buffer.concat([d.update(Buffer.from(env.ct, 'base64')), d.final()]);
  } catch {
    return null;
  }
}

// --- recovery key: 256 random bits + 16 checksum bits as 55 base32 characters in groups of 5 ---------------------

const B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

function base32(buf) {
  let bits = 0;
  let value = 0;
  let out = '';
  for (const byte of buf) {
    value = (value << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      out += B32[(value >>> (bits - 5)) & 31];
      bits -= 5;
    }
  }
  if (bits > 0) out += B32[(value << (5 - bits)) & 31];
  return out;
}

function unbase32(text) {
  let bits = 0;
  let value = 0;
  const out = [];
  for (const ch of text) {
    const i = B32.indexOf(ch);
    if (i < 0) return null;
    value = ((value << 5) | i) & 0xffff;
    bits += 5;
    if (bits >= 8) {
      out.push((value >>> (bits - 8)) & 255);
      bits -= 8;
    }
  }
  return Buffer.from(out);
}

const checksum = (buf) => crypto.createHash('sha256').update(buf).digest().subarray(0, 2);

function formatRecoveryKey(raw) {
  return base32(Buffer.concat([raw, checksum(raw)])).match(/.{1,5}/g).join('-');
}

// Returns the 32 bytes, or null if the text is not a recovery key (typo, wrong length, failed checksum).
function parseRecoveryKey(text) {
  const clean = String(text || '').toUpperCase().replace(/[\s-]/g, '').replace(/0/g, 'O').replace(/1/g, 'I').replace(/8/g, 'B');
  if (clean.length !== 55) return null;
  const bytes = unbase32(clean);
  if (!bytes || bytes.length < KEY_BYTES + 2) return null;
  const raw = bytes.subarray(0, KEY_BYTES);
  return checksum(raw).equals(bytes.subarray(KEY_BYTES, KEY_BYTES + 2)) ? Buffer.from(raw) : null;
}

const recoveryKek = (raw, salt) => Buffer.from(crypto.hkdfSync('sha256', raw, salt, 'starkllm/recovery/v1', KEY_BYTES));

function passphraseKek(passphrase, kdf) {
  return crypto.scryptSync(String(passphrase), Buffer.from(kdf.salt, 'base64'), KEY_BYTES, { N: kdf.N, r: kdf.r, p: kdf.p, maxmem: 256 * 1024 * 1024 });
}

// --- the manager -------------------------------------------------------------------------------------------------

class DataKeyManager {
  constructor({ dir, keyStore, scrypt = SCRYPT }) {
    this.dir = dir;
    this.keyStore = keyStore;
    this.scrypt = scrypt;
  }

  file(name) {
    return path.join(this.dir, name);
  }

  write(name, data) {
    fs.mkdirSync(this.dir, { recursive: true });
    const tmp = this.file(name) + '.tmp';
    fs.writeFileSync(tmp, data, { mode: 0o600 });
    fs.renameSync(tmp, this.file(name));          // a crash leaves the old file or the new one, never half of one
  }

  readJson(name) {
    try {
      return JSON.parse(fs.readFileSync(this.file(name), 'utf8'));
    } catch {
      return null;
    }
  }

  remove(name) {
    try {
      fs.unlinkSync(this.file(name));
    } catch {
      // not there
    }
  }

  status() {
    return {
      keyStoreAvailable: this.keyStore.isAvailable(),
      hasKey: fs.existsSync(this.file('data-key.wrapped')) || fs.existsSync(this.file('data-key.passphrase.json')),
      passphrase: fs.existsSync(this.file('data-key.passphrase.json')),
      hasRecovery: fs.existsSync(this.file('data-key.recovery.json'))
    };
  }

  requireKeyStore() {
    if (!this.keyStore.isAvailable()) {
      throw new DataKeyError('no-key-store', 'This computer has no safe place for the key (the Windows key store is not available).');
    }
  }

  // New key: wrapped in the key store, plus a recovery key. The recovery key is returned once and never stored.
  async create({ keepOld = false } = {}) {
    this.requireKeyStore();
    if (this.status().hasKey) throw new DataKeyError('exists', 'There is already a key.');
    // The key file is gone but its recovery envelope is here: the data of this PC may still be locked with that key. A new
    // key only after the user said that the recovery key is lost (keepOld); the envelope is kept all the same (install).
    if (this.status().hasRecovery && !keepOld) throw new DataKeyError('recovery-exists', 'The key of this computer is missing. Use your recovery key.');
    return this.install(crypto.randomBytes(KEY_BYTES));
  }

  // Use this key (new, or from a restored backup): wrap it, make a new recovery key. A key that was there is kept
  // as data-key.previous so an undone restore can still open the older data.
  async install(key) {
    this.requireKeyStore();
    if (!Buffer.isBuffer(key) || key.length !== KEY_BYTES) throw new DataKeyError('bad-key', 'The key must be 32 bytes.');
    const wrapped = await this.keyStore.wrap(key); // what can fail comes before anything is written
    this.keep('data-key.recovery.json');
    // the same key again (a restore on the same PC) is not a previous key: no second copy of it is made
    if (fs.existsSync(this.file('data-key.wrapped')) && !(await this.wraps('data-key.wrapped', key))) this.keepPrevious();
    // in passphrase mode the older key is only wrapped with the passphrase: keep that envelope (still locked) for an undone restore
    if (fs.existsSync(this.file('data-key.passphrase.json'))) fs.copyFileSync(this.file('data-key.passphrase.json'), this.file(this.freeName('data-key.previous-passphrase', '.json')));
    const recovery = crypto.randomBytes(KEY_BYTES);
    const salt = crypto.randomBytes(16);
    this.write('data-key.recovery.json', JSON.stringify(seal(recoveryKek(recovery, salt), key, { salt: b64(salt) })));
    this.write('data-key.wrapped', wrapped);
    this.remove('data-key.passphrase.json');
    return { recoveryKey: formatRecoveryKey(recovery) };
  }

  // a name that is not taken: no key that was kept is written over
  freeName(base, ext = '') {
    let name = `${base}${ext}`;
    for (let n = 2; fs.existsSync(this.file(name)); n++) name = `${base}-${n}${ext}`;
    return name;
  }

  // the newest previous key is data-key.previous; the ones before it keep their own files
  keepPrevious() {
    if (fs.existsSync(this.file('data-key.previous'))) fs.renameSync(this.file('data-key.previous'), this.file(this.freeName('data-key.previous', '.wrapped')));
    fs.copyFileSync(this.file('data-key.wrapped'), this.file('data-key.previous'));
  }

  // the file holds this key, opened with the key store (false when it cannot be opened)
  async wraps(name, key) {
    let k = null;
    try {
      k = await this.keyStore.unwrap(fs.readFileSync(this.file(name)));
      return k.length === key.length && crypto.timingSafeEqual(k, key);
    } catch {
      return false;
    } finally {
      if (k) k.fill(0);
    }
  }

  // With a passphrase nothing that opens without it stays here: a previous key is wrapped with the passphrase too (the
  // undone restore it is kept for then needs the passphrase), a copy of the current key is removed.
  async lockPrevious(passphrase, currentKey) {
    for (const name of this.previousFiles()) await this.lockOne(name, passphrase, currentKey);
  }

  async lockOne(name, passphrase, currentKey) {
    if (!(await this.wraps(name, currentKey))) {
      let old;
      try {
        old = await this.keyStore.unwrap(fs.readFileSync(this.file(name)));
      } catch {
        return; // the key store does not open it now (another Windows account): nobody else here can either
      }
      const target = this.freeName('data-key.previous-passphrase', '.json'); // none is written over
      const kdf = { name: 'scrypt', ...this.scrypt, salt: b64(crypto.randomBytes(16)) };
      this.write(target, JSON.stringify(seal(passphraseKek(passphrase, kdf), old, { kdf })));
      old.fill(0);
    }
    this.remove(name);
  }

  // The key, for handing to the engine. Throws DataKeyError('passphrase-needed') in passphrase mode.
  async load(passphrase) {
    if (fs.existsSync(this.file('data-key.passphrase.json'))) {
      if (passphrase == null) throw new DataKeyError('passphrase-needed', 'Enter your passphrase to unlock StarkLLM.');
      const env = this.readJson('data-key.passphrase.json');
      const key = env && open(passphraseKek(passphrase, env.kdf), env);
      if (!key) throw new DataKeyError('wrong-passphrase', 'The passphrase is not right.');
      // left by versions up to 2.7.0: locked as well, as soon as the passphrase is known
      try { await this.lockPrevious(passphrase, key); } catch { /* tried again next time */ }
      return key;
    }
    let wrapped;
    try {
      wrapped = fs.readFileSync(this.file('data-key.wrapped'));
    } catch {
      throw new DataKeyError('no-key', 'There is no key on this computer.');
    }
    try {
      const key = await this.keyStore.unwrap(wrapped);
      if (key.length !== KEY_BYTES) throw new Error('length');
      return key;
    } catch {
      throw new DataKeyError('key-store-failed', 'The key cannot be opened with this Windows account. Use your recovery key.');
    }
  }

  // Keeps a copy of a file under a name with the time that is never used again: data-key.recovery.old-<time>.json. The
  // file itself stays where it is, so a copy that fails leaves everything as it was. A file kept already is not kept twice.
  keep(name, now = new Date()) {
    const file = this.file(name);
    if (!fs.existsSync(file)) return null;
    const data = fs.readFileSync(file);
    const [, stem, ext] = name.match(/^(.*?)(\.json)?$/);
    if (this.kept(stem).some((f) => fs.readFileSync(this.file(f)).equals(data))) return null;
    const time = now.toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
    for (let n = 1; ; n++) {
      const target = `${stem}.old-${time}${n > 1 ? `-${n}` : ''}${ext || ''}`;
      try {
        fs.writeFileSync(this.file(target), data, { mode: 0o600, flag: 'wx' });   // never over another one
        return target;
      } catch (e) {
        if (e.code !== 'EEXIST' || n > 1000) {
          if (e.code !== 'EEXIST') this.remove(target);                            // half of a copy
          throw e;
        }
      }
    }
  }

  // the kept files of a stem, newest first
  kept(stem) {
    try {
      return fs.readdirSync(this.dir).filter((f) => f.startsWith(`${stem}.old-`) && !f.endsWith('.tmp')).sort().reverse();
    } catch {
      return [];
    }
  }

  // What a recovery key opens, without changing anything: { key, source: 'current' | 'older', file, keptAt }. keptAt: when a
  // newer key replaced the envelope (the data it belongs to was locked before that).
  find(recoveryText) {
    const raw = parseRecoveryKey(recoveryText);
    if (!raw) throw new DataKeyError('bad-recovery-key', 'The recovery key is not right. Check every character.');
    for (const file of ['data-key.recovery.json', ...this.kept('data-key.recovery')]) {
      const env = this.readJson(file);
      const key = env && env.salt && open(recoveryKek(raw, Buffer.from(env.salt, 'base64')), env);
      if (!key) continue;
      const t = file.match(/old-(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)Z/);
      return { key, source: t ? 'older' : 'current', file, keptAt: t ? `${t[1]}-${t[2]}-${t[3]}T${t[4]}:${t[5]}:${t[6]}Z` : null };
    }
    throw new DataKeyError('wrong-recovery-key', 'This recovery key does not belong to the data on this computer.');
  }

  // New PC or new Windows account: the recovery key opens the data key, which is then wrapped for this account. A key of
  // older data does not take the place of the one in use: 'older-data' (see adopt).
  async recover(recoveryText) {
    this.requireKeyStore();
    const found = this.find(recoveryText);
    if (found.source === 'older') throw new DataKeyError('older-data', 'This recovery key belongs to older data.');
    this.write('data-key.wrapped', await this.keyStore.wrap(found.key));
    this.remove('data-key.passphrase.json');
    return found.key;
  }

  // An older key becomes the key of this PC again (the data is locked with it, see protection:recover in main.js). What
  // was in use is kept: its recovery envelope under a name with the time, its key as a previous key (as install does).
  async adopt(found) {
    this.requireKeyStore();
    const wrapped = await this.keyStore.wrap(found.key);
    const env = fs.readFileSync(this.file(found.file));
    this.keep('data-key.recovery.json');
    if (fs.existsSync(this.file('data-key.wrapped')) && !(await this.wraps('data-key.wrapped', found.key))) this.keepPrevious();
    if (fs.existsSync(this.file('data-key.passphrase.json'))) fs.copyFileSync(this.file('data-key.passphrase.json'), this.file(this.freeName('data-key.previous-passphrase', '.json')));
    this.write('data-key.recovery.json', env);
    this.write('data-key.wrapped', wrapped);
    this.remove('data-key.passphrase.json');
    return found.key;
  }

  // Optional: also ask for a passphrase at every start. The key store copy is removed, so someone using the open
  // Windows session still cannot start StarkLLM's protected data without the passphrase.
  async enablePassphrase(passphrase, currentKey) {
    if (String(passphrase || '').length < MIN_PASSPHRASE) throw new DataKeyError('weak-passphrase', 'Use a passphrase of at least 12 characters.');
    const kdf = { name: 'scrypt', ...this.scrypt, salt: b64(crypto.randomBytes(16)) };
    this.write('data-key.passphrase.json', JSON.stringify(seal(passphraseKek(passphrase, kdf), currentKey, { kdf })));
    this.remove('data-key.wrapped');
    await this.lockPrevious(passphrase, currentKey);
  }

  async disablePassphrase(passphrase) {
    this.requireKeyStore();
    const key = await this.load(passphrase);
    this.write('data-key.wrapped', await this.keyStore.wrap(key));
    this.remove('data-key.passphrase.json');
  }

  lockedPrevious() {
    try {
      return fs.readdirSync(path.dirname(this.file('x'))).filter((f) => /^data-key\.previous-passphrase(-\d+)?\.json$/.test(f));
    } catch {
      return [];
    }
  }

  previousFiles() {
    try {
      return fs.readdirSync(path.dirname(this.file('x'))).filter((f) => /^data-key\.previous(\.wrapped|-\d+\.wrapped)?$/.test(f));
    } catch {
      return [];
    }
  }

  // Protection is off for good and the user wants the key gone (the recovery key stops working as well).
  forget() {
    // protection off for good: the key ends, and every recovery envelope of it and of earlier keys ends with it
    for (const f of ['data-key.wrapped', 'data-key.recovery.json', 'data-key.passphrase.json', ...this.previousFiles(), ...this.lockedPrevious(),
      ...this.kept('data-key.recovery')]) this.remove(f);
  }
}

// The key goes to the engine only after it proved that it is ours, encrypted for that one request (engine-trust.js).
async function deliverKey({ apiUrl, secret, key, fetchImpl }) {
  let res;
  try {
    res = await appRequest({ apiUrl, secret, path: '/api/v1/system/protection/unlock', sealed: { key: key.toString('base64') }, fetchImpl });
  } catch (e) {
    if (e instanceof EngineTrustError && e.code === 'engine-not-ours') return { ok: false, status: 0, error: e.code, detail: e.message };
    throw e;
  }
  if (res.ok) return { ok: true };
  let detail = '';
  try {
    detail = (await res.json()).detail || '';
  } catch {
    // no body
  }
  return { ok: false, status: res.status, detail };
}

async function lockEngine({ apiUrl, secret, fetchImpl, timeoutMs = 3000 }) {
  try {
    const res = await appRequest({ apiUrl, secret, path: '/api/v1/system/protection/lock', fetchImpl, timeoutMs });
    return { ok: res.ok };
  } catch (e) {
    return { ok: false, error: e.message };
  }
}

module.exports = {
  lockEngine,
  MIN_PASSPHRASE, DataKeyManager, DataKeyError, createSafeStorageKeyStore, createMemoryKeyStore,
  formatRecoveryKey, parseRecoveryKey, deliverKey, KEY_BYTES
};

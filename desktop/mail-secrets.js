// Passwords of the e-mail accounts of "Letters from e-mail" (docs/mail-import.md). They are kept only here, each one
// wrapped by the Windows key store (Electron safeStorage, DPAPI: only this Windows user on this PC can open it), in
// mail-secrets.json in the app's profile folder. The engine gets them in memory after it started and never writes
// them down; the page that typed one in never gets it back.
//
// The key store is the same interface as in data-key.js: { name, isAvailable(), wrap(Buffer), unwrap(Buffer) }.
const fs = require('fs');
const path = require('path');
const { appRequest, EngineTrustError } = require('./engine-trust');

const MAX_PASSWORD = 1024;

class MailSecretError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

function accountKey(id) {
  const n = Number(id);
  if (!Number.isInteger(n) || n <= 0) throw new MailSecretError('bad-account', 'Unknown e-mail account.');
  return String(n);
}

class MailSecrets {
  constructor({ dir, keyStore }) {
    this.dir = dir;
    this.file = path.join(dir, 'mail-secrets.json');
    this.keyStore = keyStore;
  }

  available() {
    return Boolean(this.keyStore && this.keyStore.isAvailable());
  }

  read() {
    try {
      const data = JSON.parse(fs.readFileSync(this.file, 'utf8'));
      return data && typeof data.accounts === 'object' && data.accounts ? data.accounts : {};
    } catch {
      return {};
    }
  }

  write(accounts) {
    fs.mkdirSync(this.dir, { recursive: true });
    const tmp = this.file + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify({ v: 1, store: this.keyStore.name, accounts }), { mode: 0o600 });
    fs.renameSync(tmp, this.file);
  }

  async set(id, password) {
    const key = accountKey(id);
    const text = String(password == null ? '' : password);
    if (!text || text.length > MAX_PASSWORD) throw new MailSecretError('bad-password', 'Enter the password of the e-mail account.');
    if (!this.available()) throw new MailSecretError('no-key-store', 'This computer has no safe place for the password (the Windows key store is not available).');
    const wrapped = (await this.keyStore.wrap(Buffer.from(text, 'utf8'))).toString('base64');
    const accounts = this.read(); // read after the wait, so a password saved meanwhile is kept
    accounts[key] = wrapped;
    this.write(accounts);
  }

  remove(id) {
    const accounts = this.read();
    const key = accountKey(id);
    if (!(key in accounts)) return false;
    delete accounts[key];
    this.write(accounts);
    return true;
  }

  ids() {
    return Object.keys(this.read()).map(Number);
  }

  // { "<id>": "<password>" } of the given accounts (all when ids is missing); one that cannot be opened is left out
  async passwords(ids) {
    const accounts = this.read();
    const wanted = ids ? new Set(ids.map((i) => String(i))) : null;
    const out = {};
    for (const [key, wrapped] of Object.entries(accounts)) {
      if (wanted && !wanted.has(key)) continue;
      try {
        out[key] = (await this.keyStore.unwrap(Buffer.from(wrapped, 'base64'))).toString('utf8');
      } catch {
        // another Windows account or PC: the user types the password again
      }
    }
    return out;
  }
}

// Hands passwords to the engine's memory, encrypted, after it proved that it is ours (engine-trust.js). Returns { ok,
// known, unknown } (unknown: accounts the engine does not have).
// fresh: the accounts whose password was typed in just now; the engine takes a saved one only for the server it was saved for.
async function deliverPasswords({ apiUrl, secret, passwords, fresh = [], fetchImpl }) {
  if (!Object.keys(passwords).length) return { ok: true, known: [], unknown: [] };
  let res;
  try {
    res = await appRequest({ apiUrl, secret, path: '/api/v1/mail/internal/passwords', sealed: { passwords, ...(fresh.length ? { fresh } : {}) }, fetchImpl });
  } catch (e) {
    if (e instanceof EngineTrustError && e.code === 'engine-not-ours') return { ok: false, status: e.code, known: [], unknown: [] };
    throw e;
  }
  if (!res.ok) return { ok: false, status: res.status, known: [], unknown: [] };
  const body = await res.json();
  return { ok: true, known: body.known || [], unknown: body.unknown || [] };
}

// The engine forgets the passwords (ids: those accounts; null: all, when the app quits).
async function forgetPasswords({ apiUrl, secret, ids = null, fetchImpl, timeoutMs = 3000 }) {
  try {
    const res = await appRequest({ apiUrl, secret, path: '/api/v1/mail/internal/forget', body: { ids }, fetchImpl, timeoutMs });
    return { ok: res.ok };
  } catch (e) {
    return { ok: false, error: e.message };
  }
}

module.exports = { MailSecrets, MailSecretError, deliverPasswords, forgetPasswords };

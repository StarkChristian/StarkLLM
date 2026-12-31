// The key of an online AI service (Settings > Model; docs/cloud-key.md). It is kept only here, one per StarkLLM account,
// wrapped by the key store of the computer (Electron safeStorage: DPAPI on Windows, the Keychain on macOS) in
// cloud-keys.json in the app's profile folder. The window hands a key over once and never gets it back: it learns that one
// is saved and for which address. The engine gets it in memory, encrypted for that one request (engine-trust.js), before
// a question that needs it, and puts it only on requests to the server it was saved for.
//
// Without a key store nothing is written: the key is kept in the memory of this app until it ends.
// The key store is the interface of data-key.js: { name, isAvailable(), wrap(Buffer), unwrap(Buffer) }.
//
// The user's own key of a search service (docs/search-key.md) is kept the same way, in a file of its own: there the
// address is the name of the service.
const fs = require('fs');
const path = require('path');
const { appRequest } = require('./engine-trust');

const KEY = /^[\x21-\x7e]{1,4096}$/; // what a request may carry
const MAX_ADDRESS = 2000;
const API = '/api/v1/cloud-key/internal';
const SUBJECT = 'the online AI service';

class CloudKeyError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

class CloudKeys {
  constructor({ dir, keyStore, file = 'cloud-keys.json' }) {
    this.dir = dir;
    this.file = path.join(dir, file);
    this.keyStore = keyStore;
    this.session = new Map(); // account -> entry: kept until the app ends (no key store)
  }

  available() {
    try {
      return Boolean(this.keyStore && this.keyStore.isAvailable());
    } catch {
      return false;
    }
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

  // { key, address, name } of the account, or null; one that cannot be opened (another user or PC) counts as none
  async entry({ id, name }) {
    const now = this.session.get(id);
    if (now && now.name === name) return now;
    const saved = this.read()[String(id)];
    if (!saved || saved.name !== name) return null;
    try {
      const open = JSON.parse((await this.keyStore.unwrap(Buffer.from(saved.sealed, 'base64'))).toString('utf8'));
      return open.name === name && KEY.test(open.key) ? open : null;
    } catch {
      return null;
    }
  }

  // -> 'store' (written and read back) or 'session' (no key store: until the app ends)
  async set({ id, name }, key, address) {
    const text = String(key == null ? '' : key).trim();
    if (!KEY.test(text)) throw new CloudKeyError('bad-key', 'This is not a key.');
    const entry = { key: text, address: String(address || '').trim(), name }; // no address: the engine's default one
    if (entry.address.length > MAX_ADDRESS) throw new CloudKeyError('bad-address', 'The address is too long.');
    if (!this.available()) {
      this.session.set(id, entry);
      return 'session';
    }
    const sealed = (await this.keyStore.wrap(Buffer.from(JSON.stringify(entry), 'utf8'))).toString('base64');
    const accounts = this.read(); // read after the wait, so a key saved meanwhile is kept
    accounts[String(id)] = { name, sealed };
    this.write(accounts);
    this.session.delete(id);
    const back = await this.entry({ id, name });
    if (!back || back.key !== entry.key || back.address !== entry.address) throw new CloudKeyError('not-saved', 'The key could not be saved.');
    return 'store';
  }

  remove(id) {
    const had = this.session.delete(id);
    const accounts = this.read();
    if (!(String(id) in accounts)) return had;
    delete accounts[String(id)];
    this.write(accounts);
    return true;
  }

  names() {
    return Object.fromEntries(Object.entries(this.read()).filter(([id, a]) => /^\d+$/.test(id) && a && typeof a.name === 'string').map(([id, a]) => [id, a.name]));
  }
}

// deps: { store (CloudKeys), accountOf(token, purpose), apiUrl, engineSecret, engineFetch(purpose), log }; api and subject:
// the endpoints of the engine, and what the key is for (it stands in the list of connections)
function createCloudKey({ store, accountOf, apiUrl, engineSecret, engineFetch, log = () => {}, api = API, subject = SUBJECT }) {
  const who = new Map(); // session of the window -> account: a session never changes its account
  let handedOver = false;

  const ask = async (what, purpose, content, timeoutMs) => {
    const res = await appRequest({ apiUrl: apiUrl(), secret: engineSecret(), path: `${api}/${what}`, ...content, fetchImpl: engineFetch(purpose), ...(timeoutMs ? { timeoutMs } : {}) });
    if (!res.ok) throw new Error(`the engine said ${res.status}`);
    return res.json();
  };
  const forget = (user, timeoutMs) => ask('forget', `The key of ${subject}: the engine forgets it`, { body: { user } }, timeoutMs).catch((e) => log(`cloud key: not forgotten (${e.message})`));

  async function account(session) {
    const token = String(session || '');
    if (!who.has(token)) {
      const a = await accountOf(token, `Which account is signed in, for the key of ${subject}`);
      if (!a || !Number.isInteger(a.id)) throw new CloudKeyError('signed-out', 'Sign in first.');
      who.set(token, a);
    }
    return who.get(token);
  }

  const view = async (a) => {
    const entry = await store.entry(a);
    return { available: store.available(), saved: entry ? (store.session.get(a.id) === entry ? 'session' : 'store') : '', address: entry ? entry.address : '' };
  };

  async function hand(a) {
    const entry = await store.entry(a);
    if (!entry) return false;
    const r = await ask('set', `The key of ${subject} for the engine on this computer`, { sealed: { user: a.id, name: a.name, address: entry.address, key: entry.key } });
    handedOver = handedOver || Boolean(r.taken);
    if (r.known === false) store.remove(a.id);
    return Boolean(r.taken);
  }

  return {
    async status(session) { return { ok: true, ...(await view(await account(session))) }; },
    // saved is what the store confirmed; the engine gets the key now or before the next question
    async save(session, key, address) {
      const a = await account(session);
      const saved = await store.set(a, key, address);
      await hand(a).catch((e) => log(`cloud key: not handed over yet (${e.message})`));
      return { ok: true, ...(await view(a)), saved };
    },
    async remove(session) {
      const a = await account(session);
      store.remove(a.id);
      await forget(a.id);
      return { ok: true, ...(await view(a)) };
    },
    // before a question to the online service: the engine may have been started again since
    async deliver(session) {
      const a = await account(session);
      return { ok: true, taken: await hand(a), ...(await view(a)) };
    },
    // the window signed out: a key kept for this session only is gone, a saved one waits for the next sign-in
    async signedOut(session) {
      const a = who.get(String(session || ''));
      who.delete(String(session || ''));
      if (!a) return { ok: true };
      store.session.delete(a.id);
      await forget(a.id);
      return { ok: true };
    },
    // the start of the app: the keys of accounts that do not exist any more are removed
    async tidy() {
      const accounts = store.names();
      if (!Object.keys(accounts).length) return;
      const { unknown } = await ask('accounts', `Which accounts still exist, for the keys of ${subject}`, { body: { accounts } });
      for (const id of unknown || []) store.remove(Number(id));
    },
    // the app ends
    async end() {
      if (handedOver) await forget(null, 3000);
    },
    pending: () => handedOver,
  };
}

// Only the app's own page may ask. An answer never holds the key, an error never its text.
// keyStore: the door to the key store (keychain-gate.js). A Mac may ask for its Keychain: a status waits a moment for
// the answer; saving asks again after a no, and without the key store the key stays in memory until the app ends.
function register(ipcMain, { fromApp, cloudKey, log = () => {}, channel = 'cloud-key', keyStore = null }) {
  const settled = async () => { if (keyStore) await keyStore.settle(1500); };
  const wanted = async () => { if (keyStore) await keyStore.need().catch(() => {}); };
  const handle = (name, fn) => ipcMain.handle(`${channel}:${name}`, async (event, ...args) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      return await fn(...args);
    } catch (e) {
      const error = e instanceof CloudKeyError ? e.code : 'failed';
      log(`cloud key: ${name} ${error}${error === 'failed' ? ` (${e.code || e.name})` : ''}`);
      return { error };
    }
  });
  handle('status', async (session) => { await settled(); return cloudKey().status(session); });
  handle('save', async (session, key, address) => { await wanted(); return cloudKey().save(session, key, address); });
  handle('remove', (session) => cloudKey().remove(session));
  handle('deliver', async (session) => { await settled(); return cloudKey().deliver(session); });
  handle('signed-out', (session) => cloudKey().signedOut(session));
}

// made when it is first asked for
function once(make) {
  let made = null;
  return () => made || (made = make());
}

module.exports = { once, CloudKeys, CloudKeyError, createCloudKey, register };

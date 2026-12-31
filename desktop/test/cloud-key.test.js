// The key of an online AI service (docs/cloud-key.md). Every key here is made up for the test.
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { fakeEngine } = require('../testdata/fake-engine');
const { createMemoryKeyStore } = require('../data-key');
const { CloudKeys, createCloudKey, register } = require('../cloud-key');
const { createAccountOf } = require('../account-of');

const KEY = 'made-up-' + crypto.randomBytes(8).toString('hex');
const OTHER = 'made-up-' + crypto.randomBytes(8).toString('hex');
const ADDRESS = 'https://api.example.org/v1';
const ANNA = { id: 1, name: 'anna' };
const BEN = { id: 2, name: 'ben' };
const tmpDir = () => fs.mkdtempSync(path.join(os.tmpdir(), 'cloud-keys-'));
const file = (dir) => path.join(dir, 'cloud-keys.json');

function setUp({ keyStore = createMemoryKeyStore(), dir = tmpDir(), answer } = {}) {
  const engine = fakeEngine({ secret: 's3cret', answer: answer || (() => ({ status: 200, body: { known: true, taken: true, unknown: [] } })) });
  const store = new CloudKeys({ dir, keyStore });
  const logs = [];
  const asked = [];
  const cloudKey = createCloudKey({ store, apiUrl: () => 'http://127.0.0.1:8000', engineSecret: () => 's3cret', engineFetch: () => engine.fetchImpl, log: (l) => logs.push(l),
    accountOf: async (token) => { asked.push(token); return { 'session-anna': ANNA, 'session-ben': BEN }[token] || null; } });
  return { cloudKey, store, engine, dir, logs, asked };
}

test('a key is written only wrapped, one per account, and read back', async () => {
  const dir = tmpDir();
  const store = new CloudKeys({ dir, keyStore: createMemoryKeyStore() });
  assert.equal(await store.set(ANNA, ` ${KEY} `, ADDRESS), 'store');
  assert.equal(await store.set(BEN, OTHER, ''), 'store');
  const raw = fs.readFileSync(file(dir), 'utf8');
  for (const k of [KEY, OTHER]) for (const form of [k, Buffer.from(k).toString('base64')]) assert.ok(!raw.includes(form));
  assert.deepEqual(await store.entry(ANNA), { key: KEY, address: ADDRESS, name: 'anna' });
  assert.equal((await store.entry(BEN)).address, '', 'none: the default one of the engine');
  assert.equal(await store.entry({ id: 1, name: 'carl' }), null, 'the number of an account that belongs to someone else now');
  assert.equal(await new CloudKeys({ dir, keyStore: createMemoryKeyStore() }).entry(ANNA), null, 'another Windows user or PC');
  assert.equal(store.remove(1), true);
  assert.equal(await store.entry(ANNA), null);
  assert.equal((await store.entry(BEN)).key, OTHER);
});

test('without a key store nothing is written: until the app ends', async () => {
  const dir = tmpDir();
  const store = new CloudKeys({ dir, keyStore: createMemoryKeyStore({ available: false }) });
  assert.equal(await store.set(ANNA, KEY, ADDRESS), 'session');
  assert.equal(fs.existsSync(file(dir)), false);
  assert.equal((await store.entry(ANNA)).key, KEY);
  assert.equal(await new CloudKeys({ dir, keyStore: createMemoryKeyStore({ available: false }) }).entry(ANNA), null);
});

test('a store that does not give back what it took is an error, never "saved"', async () => {
  const keyStore = { ...createMemoryKeyStore(), unwrap: () => { throw new Error('broken'); } };
  await assert.rejects(new CloudKeys({ dir: tmpDir(), keyStore }).set(ANNA, KEY, ADDRESS), (e) => e.code === 'not-saved' && !e.message.includes(KEY));
  for (const bad of ['', 'two words', 'line\nbreak', 'x'.repeat(4097)]) {
    await assert.rejects(new CloudKeys({ dir: tmpDir(), keyStore: createMemoryKeyStore() }).set(ANNA, bad, ADDRESS), (e) => e.code === 'bad-key');
  }
});

test('the engine gets the key sealed, with its account and address; no answer to the window holds it', async () => {
  const { cloudKey, engine } = setUp();
  const answers = [await cloudKey.save('session-anna', KEY, ADDRESS), await cloudKey.status('session-anna'), await cloudKey.deliver('session-anna')];
  assert.deepEqual(answers[0], { ok: true, available: true, saved: 'store', address: ADDRESS });
  assert.equal(answers[2].taken, true);
  const sent = engine.seen.filter((s) => s.path.endsWith('/set'));
  assert.equal(sent.length, 2);
  assert.deepEqual(sent[0].value, { user: 1, name: 'anna', address: ADDRESS, key: KEY });
  assert.ok(sent.every((s) => !s.body.includes(KEY)));
  answers.push(await cloudKey.remove('session-anna'));
  assert.ok(!JSON.stringify(answers).includes(KEY));
  assert.deepEqual(engine.seen.at(-1).value, { user: 1 });
  assert.equal(answers.at(-1).saved, '');
});

test('each account has its own key; nobody signed in has none', async () => {
  const { cloudKey, engine } = setUp();
  await cloudKey.save('session-anna', KEY, ADDRESS);
  assert.equal((await cloudKey.status('session-ben')).saved, '');
  const before = engine.seen.length;
  assert.equal((await cloudKey.deliver('session-ben')).taken, false);
  assert.equal(engine.seen.length, before, 'nothing is sent for an account without a key');
  await assert.rejects(cloudKey.status('nobody'), (e) => e.code === 'signed-out');
});

test('signing out: the engine forgets it, a saved key stays, one for this session is gone', async () => {
  const saved = setUp();
  await saved.cloudKey.save('session-anna', KEY, ADDRESS);
  await saved.cloudKey.signedOut('session-anna');
  assert.deepEqual(saved.engine.seen.at(-1).value, { user: 1 });
  assert.equal((await saved.cloudKey.status('session-anna')).saved, 'store');
  const session = setUp({ keyStore: createMemoryKeyStore({ available: false }) });
  assert.equal((await session.cloudKey.save('session-anna', KEY, ADDRESS)).saved, 'session');
  await session.cloudKey.signedOut('session-anna');
  assert.equal((await session.cloudKey.status('session-anna')).saved, '');
});

test('the key of an account that is gone is removed, at the start and when the engine says so', async () => {
  const dir = tmpDir();
  const s = setUp({ dir, answer: ({ path: p }) => ({ status: 200, body: p.endsWith('/accounts') ? { unknown: [2] } : { known: true, taken: true } }) });
  await s.store.set(ANNA, KEY, ADDRESS);
  await s.store.set(BEN, OTHER, ADDRESS);
  await s.cloudKey.tidy();
  assert.deepEqual(s.store.names(), { 1: 'anna' });
  const gone = setUp({ answer: () => ({ status: 200, body: { known: false, taken: false } }) });
  await gone.cloudKey.save('session-anna', KEY, ADDRESS);
  assert.equal((await gone.cloudKey.status('session-anna')).saved, '');
});

test('an engine that does not answer: the key is saved, the log holds no key; the end of the app asks only when needed', async () => {
  const s = setUp({ answer: () => ({ status: 500, body: {} }) });
  assert.equal((await s.cloudKey.save('session-anna', KEY, ADDRESS)).saved, 'store');
  assert.ok(s.logs.length && !s.logs.join('\n').includes(KEY));
  const before = s.engine.seen.length;
  assert.equal(s.cloudKey.pending(), false);
  await s.cloudKey.end();
  assert.equal(s.engine.seen.length, before);
  const t = setUp();
  await t.cloudKey.save('session-anna', KEY, ADDRESS);
  assert.equal(t.cloudKey.pending(), true);
  await t.cloudKey.end();
  assert.deepEqual(t.engine.seen.at(-1).value, { user: null });
});

test('only the app page may ask; errors have a code and no text', async () => {
  const handlers = {};
  const s = setUp();
  register({ handle: (n, fn) => { handlers[n] = fn; } }, { fromApp: (e) => e.ours, cloudKey: () => s.cloudKey, log: (l) => s.logs.push(l) });
  for (const name of Object.keys(handlers)) assert.deepEqual(await handlers[name]({ ours: false }, 'session-anna', KEY), { error: 'not-allowed' });
  assert.deepEqual(await handlers['cloud-key:save']({ ours: true }, 'session-anna', 'two words', ADDRESS), { error: 'bad-key' });
  assert.deepEqual(await handlers['cloud-key:status']({ ours: true }, 'nobody'), { error: 'signed-out' });
  assert.ok(!s.logs.join('\n').includes('two words'));
});

test('the bridge of the page has no way to read a key; the app uses the key store and forgets at the end', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const preload = read('preload.js');
  for (const name of ['cloudKey: {', 'searchKey: {']) {
    const start = preload.indexOf(name);
    const bridge = preload.slice(start, preload.indexOf('\n  },', start));
    assert.deepEqual([...bridge.matchAll(/^ {4}(\w+):/gm)].map((m) => m[1]), ['status', 'save', 'remove', 'deliver', 'signedOut']);
  }
  const main = read('main.js');
  assert.match(main, /registerCloudKey\(ipcMain, \{ fromApp: fromAppPage/);
  assert.match(main, /new CloudKeys\(\{ dir: path\.join\(app\.getPath\('userData'\), 'protection'\), keyStore: keychain\.keyStore\(\), file \}\)/);
  for (const key of ['cloudKey', 'searchKey']) for (const what of ['pending', 'end']) assert.ok(main.includes(`${key}().${what}()`), `${key} ${what}`);
  assert.match(main, /for \(const key of \[cloudKey, searchKey\]\) key\(\)\.tidy\(\)/);
});

test('the key of a search service has its own file, its own endpoints and its own channel (docs/search-key.md)', async () => {
  const dir = tmpDir();
  const keyStore = createMemoryKeyStore();
  const s = setUp({ dir, keyStore });
  await s.cloudKey.save('session-anna', OTHER, ADDRESS);
  const engine = fakeEngine({ secret: 's3cret', answer: () => ({ status: 200, body: { known: true, taken: true } }) });
  const purposes = [];
  const searchKey = createCloudKey({ store: new CloudKeys({ dir, keyStore, file: 'search-keys.json' }), apiUrl: () => 'http://127.0.0.1:8000', engineSecret: () => 's3cret',
    engineFetch: (p) => { purposes.push(p); return engine.fetchImpl; }, accountOf: async () => ANNA, api: '/api/v1/search-key/internal', subject: 'the search service' });
  const handlers = {};
  register({ handle: (n, fn) => { handlers[n] = fn; } }, { fromApp: () => true, cloudKey: () => searchKey, channel: 'search-key' });
  const answer = await handlers['search-key:save']({}, 'session-anna', KEY, 'brave');
  assert.deepEqual(answer, { ok: true, available: true, saved: 'store', address: 'brave' });
  const sent = engine.seen.find((r) => r.path.endsWith('/set'));
  assert.equal(sent.path, '/api/v1/search-key/internal/set');
  assert.deepEqual(sent.value, { user: 1, name: 'anna', address: 'brave', key: KEY });
  assert.ok(purposes.every((p) => /search service/.test(p)));
  // the purposes stand in the list of connections: they say "computer", never "PC"
  assert.ok(purposes.includes('The key of the search service for the engine on this computer'));
  assert.ok(purposes.every((p) => !/\bPC\b/.test(p)));
  const raw = fs.readFileSync(path.join(dir, 'search-keys.json'), 'utf8');
  for (const form of [KEY, Buffer.from(KEY).toString('base64')]) assert.ok(!raw.includes(form));
  await handlers['search-key:remove']({}, 'session-anna');
  assert.equal((await s.store.entry(ANNA)).key, OTHER, 'the other key stays');
});

test('whose session it is comes from the own engine only', async () => {
  const answer = (body, ok = true) => async () => ({ ok, json: async () => body });
  const make = (ours, fetchImpl) => createAccountOf({ trust: { current: async () => ours }, guard: { wrapFetch: (f) => f }, apiUrl: () => 'http://127.0.0.1:8000', fetchImpl });
  assert.deepEqual(await make(true, answer({ id: 1, username: 'anna' }))('t', 'x'), ANNA);
  assert.equal(await make(false, answer({ id: 1, username: 'anna' }))('t', 'x'), null);
  assert.equal(await make(true, answer({}, false))('t', 'x'), null);
  assert.equal(await make(true, async () => { throw new Error('no'); })('t', 'x'), null);
  assert.equal(await make(true, answer({ id: 1, username: 'anna' }))('', 'x'), null);
});

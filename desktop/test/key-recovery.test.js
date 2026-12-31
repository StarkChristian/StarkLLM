// "Unlock with recovery key" with the key of this PC and with an older one: which data it opens, and nothing in use is lost.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { DataKeyManager, createMemoryKeyStore } = require('../data-key');
const { recoverWith } = require('../key-recovery');

// an older key and the one in use; engine: locked with one of them, or protection off
async function setup({ lockedWith = null, wrappedGone = false } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'keyrec-'));
  const keys = new DataKeyManager({ dir, keyStore: createMemoryKeyStore() });
  const a = { text: (await keys.create()).recoveryKey, key: await keys.load() };
  fs.unlinkSync(path.join(dir, 'data-key.wrapped'));
  const b = { text: (await keys.create({ keepOld: true })).recoveryKey, key: await keys.load() };
  if (wrappedGone) fs.unlinkSync(path.join(dir, 'data-key.wrapped'));
  const real = lockedWith === 'older' ? a.key : lockedWith === 'current' ? b.key : null;
  const engine = { has: null, delivered: 0 };
  const deliver = async (key) => { engine.delivered++; if (real && !real.equals(key)) return { ok: false, status: 403 }; engine.has = key; return { ok: true }; };
  const unlockEngine = async () => { try { return await deliver(await keys.load()); } catch (e) { return { error: e.code }; } };
  const engineStatus = async () => ({ enabled: Boolean(real), key_available: Boolean(engine.has) });
  return { dir, keys, a, b, engine, run: (text, extra = {}) => recoverWith({ keys, text, unlockEngine, deliver, engineStatus, ...extra }) };
}

test('the key of this PC', async () => {
  const s = await setup({ lockedWith: 'current', wrappedGone: true });
  assert.deepStrictEqual(await s.run(s.b.text), { ok: true, opens: 'current' });
  assert.ok((await s.keys.load()).equals(s.b.key));
});

test('the data is locked with the older key: the engine takes it, and the newer key is kept too', async () => {
  const s = await setup({ lockedWith: 'older' });
  const r = await s.run(s.a.text);
  assert.strictEqual(r.ok, true);
  assert.strictEqual(r.opens, 'older');
  assert.match(r.keptAt, /^\d{4}-/);
  assert.ok(s.engine.has.equals(s.a.key));
  assert.ok((await s.keys.load()).equals(s.a.key), 'it is the key of this PC again');
  assert.strictEqual(s.keys.find(s.a.text).source, 'current');
  assert.ok(s.keys.find(s.b.text).key.equals(s.b.key), 'the newer recovery key still opens the newer key');
  assert.ok(s.keys.previousFiles().length === 1, 'the newer key is kept as a previous key');
});

test('the data in use is locked with the newer key: the older one changes nothing and says so', async () => {
  const s = await setup({ lockedWith: 'current' });
  const before = fs.readdirSync(s.dir).sort();
  const r = await s.run(s.a.text);
  assert.strictEqual(r.error, 'older-data');
  assert.ok(r.keptAt);
  assert.strictEqual(s.engine.has, null);
  assert.ok((await s.keys.load()).equals(s.b.key));
  assert.deepStrictEqual(fs.readdirSync(s.dir).sort(), before);
});

test('protection off with a key in use: the older key never reaches the engine (it would lock new data with it)', async () => {
  const s = await setup();
  assert.strictEqual((await s.run(s.a.text)).error, 'older-data');
  assert.strictEqual(s.engine.delivered, 0);
  assert.ok((await s.keys.load()).equals(s.b.key));
});

test('protection off and no key on this PC: the older key is its key again', async () => {
  const s = await setup({ wrappedGone: true });
  const r = await s.run(s.a.text);
  assert.strictEqual(r.opens, 'older');
  assert.ok((await s.keys.load()).equals(s.a.key));
  assert.ok(s.keys.find(s.b.text).key.equals(s.b.key));
});

test('an engine that does not answer: nothing is changed', async () => {
  const s = await setup({ lockedWith: 'older' });
  assert.strictEqual((await s.run(s.a.text, { engineStatus: async () => null })).error, 'older-data');
  assert.ok((await s.keys.load()).equals(s.b.key));
});

test('a recovery key of nothing here is an error as before', async () => {
  const s = await setup();
  const other = await setup();
  await assert.rejects(s.run(other.a.text), (e) => e.code === 'wrong-recovery-key');
});

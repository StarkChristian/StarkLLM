// The key of an online AI service in the window (docs/cloud-key.md). Every key here is made up.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { forgetSession, hostOf, keyForRequest, keyStatus, moveOldKey, removeKey, saveKey } from '../src/utils/cloudKey.js';

const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (...p) => fs.readFileSync(path.join(SRC, ...p), 'utf8');
const KEY = 'made-up-key-1';
const ADDRESS = 'https://api.example.org/v1';

function page(stored = {}, cloudKey) {
  const data = { llm_provider: 'openai_compatible', llm_base_url: ADDRESS, ...stored };
  globalThis.window = {
    localStorage: { getItem: (k) => data[k] ?? null, setItem: (k, v) => { data[k] = v; }, removeItem: (k) => { delete data[k]; } },
    ...(cloudKey ? { starkllmDesktop: { cloudKey } } : {}),
  };
  return data;
}
// the desktop app: keeps the key, says only that it has one
function desktop({ store = true, fails = false } = {}) {
  const calls = [];
  let kept = null;
  const view = () => ({ ok: true, available: store, saved: kept ? (store ? 'store' : 'session') : '', address: kept ? kept.address : '' });
  return { calls, kept: () => kept, status: async () => (calls.push('status'), view()),
    save: async (t, key, address) => { calls.push('save'); if (fails) return { error: 'not-saved' }; kept = { key, address }; return view(); },
    remove: async () => { kept = null; return view(); }, deliver: async () => (calls.push('deliver'), { ...view(), taken: Boolean(kept) }), signedOut: async () => { calls.push('signedOut'); } };
}

test('a key of an earlier version is handed over once and then leaves the window', async () => {
  const d = desktop();
  const data = page({ llm_api_key: KEY }, d);
  await Promise.all([moveOldKey('T'), moveOldKey('T')]);
  assert.deepEqual(d.kept(), { key: KEY, address: ADDRESS });
  assert.equal('llm_api_key' in data, false);
  assert.equal(d.calls.filter((c) => c === 'save').length, 1);
  assert.equal(await keyForRequest('T'), undefined, 'the request carries no key: the engine has it');
  assert.ok(d.calls.includes('deliver'));
  assert.deepEqual(await keyStatus('T'), { place: 'store', address: ADDRESS, safe: true });
});

test('it stays as long as the store did not confirm it, and is still used', async () => {
  for (const d of [desktop({ fails: true }), { ...desktop(), save: async () => { throw new Error('gone'); } }]) {
    const data = page({ llm_api_key: KEY }, d);
    assert.equal(await moveOldKey('T'), false);
    assert.equal(data.llm_api_key, KEY);
    assert.equal(await keyForRequest('T'), KEY);
    assert.equal((await keyStatus('T')).place, 'old');
  }
  const none = desktop({ store: false });
  const data = page({ llm_api_key: KEY }, none);
  assert.deepEqual(await keyStatus('T'), { place: 'old', address: ADDRESS, safe: false });
  assert.equal(data.llm_api_key, KEY, 'kept for this session only is not confirmed');
  assert.equal(await saveKey('T', 'made-up-key-2', ADDRESS), true);
  assert.equal('llm_api_key' in data, false, 'the user replaced it');
  assert.equal((await keyStatus('T')).place, 'app');
});

test('a key that is saved already is not replaced by an old one', async () => {
  const d = desktop();
  const data = page({}, d);
  await saveKey('T', 'made-up-key-2', ADDRESS);
  data.llm_api_key = KEY;
  await moveOldKey('T');
  assert.equal(d.kept().key, 'made-up-key-2');
  assert.equal('llm_api_key' in data, false);
});

test('a page without the desktop app keeps a key only in its memory, for its account and address', async () => {
  const data = page();
  assert.equal(await saveKey('T', KEY, ADDRESS), true);
  assert.ok(!JSON.stringify(data).includes(KEY));
  assert.equal(await keyForRequest('T'), KEY);
  assert.equal(await keyForRequest('another session'), undefined);
  assert.deepEqual(await keyStatus('T'), { place: 'page', address: ADDRESS, safe: false });
  data.llm_base_url = 'https://other.example.org/v1';
  assert.equal(await keyForRequest('T'), undefined);
  data.llm_base_url = ADDRESS;
  forgetSession('T');
  assert.equal(await keyForRequest('T'), undefined);
  assert.equal(await saveKey('T', 'two words', ADDRESS), false);
});

test('in a browser the key of an earlier version goes on working until it is removed', async () => {
  const data = page({ llm_api_key: KEY });
  assert.equal(await keyForRequest('T'), KEY);
  assert.equal((await keyStatus('T')).place, 'old');
  assert.equal(await removeKey('T'), true);
  assert.equal('llm_api_key' in data, false);
  assert.equal((await keyStatus('T')).place, '');
});

test('a model on this PC needs no key and asks for none', async () => {
  const d = desktop();
  page({ llm_provider: 'ollama', llm_base_url: '' }, d);
  assert.equal(await keyForRequest('T'), undefined);
  assert.deepEqual(d.calls, []);
  forgetSession('T');
  assert.deepEqual(d.calls, ['signedOut']);
  assert.equal(hostOf('https://api.example.org:8443/v1'), 'api.example.org:8443');
});

test('nothing in the window writes a key to its storage', () => {
  const files = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(path.join(dir, e.name)) : /\.jsx?$/.test(e.name) ? [path.join(dir, e.name)] : []));
  const naming = files(SRC).filter((f) => fs.readFileSync(f, 'utf8').includes('llm_api_key')).map((f) => path.basename(f));
  assert.deepEqual(naming, ['cloudKey.js']);
  assert.doesNotMatch(read('utils', 'cloudKey.js'), /setItem/);
  assert.match(read('App.jsx'), /const savedApiKey = await keyForRequest\(token\)/);
  assert.match(read('components', 'ChatMemory.jsx'), /api_key: await keyForRequest\(token\)/);
});

test('the texts of the key field exist in every language, with the host', () => {
  const keys = [...read('components', 'CloudKeyField.jsx').matchAll(/t\('([^']+)'/g)].map((m) => m[1]).filter((k) => k !== 'sk-...');
  assert.ok(keys.length >= 7);
  for (const l of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const texts = JSON.parse(read('i18n', `${l}.json`));
    for (const k of keys) {
      assert.ok(texts[k], `${l}: ${k}`);
      assert.equal(texts[k].includes('{host}'), k.includes('{host}'), `${l}: ${k}`);
    }
  }
});

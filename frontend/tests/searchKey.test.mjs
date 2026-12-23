// Web search with the user's own key in the window (docs/search-key.md). Every key here is made up.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { deliverSearchKey, forgetSearchSession, keptWebSources, removeSearchKey, saveSearchKey, searchKeyStatus, testSearchKey, webServiceOf } from '../src/utils/searchKey.js';
import { buildChatExport } from '../src/utils/chatExport.js';
import { sourcesOf } from '../src/utils/exportDocs.js';

const KEY = 'made-up-key-1';
const read = (f) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

function desktop({ fails = false } = {}) {
  let kept = null;
  const calls = [];
  const view = () => ({ ok: true, available: true, saved: kept ? 'store' : '', address: kept ? kept.service : '' });
  const searchKey = { status: async () => view(), save: async (t, key, service) => { if (fails) return { error: 'not-saved' }; kept = { key, service }; return view(); },
    remove: async () => { kept = null; return view(); }, deliver: async () => { calls.push('deliver'); return { ...view(), taken: Boolean(kept) }; }, signedOut: async () => { calls.push('signedOut'); } };
  globalThis.window = { starkllmDesktop: { searchKey } };
  return { calls, kept: () => kept };
}

test('a key goes to the desktop app once; the page learns only the service', async () => {
  const d = desktop();
  assert.deepEqual(await searchKeyStatus('T'), { here: true, service: '', safe: true });
  assert.equal(await deliverSearchKey('T'), false);
  assert.equal(await saveSearchKey('T', ` ${KEY} `, 'brave'), true);
  assert.deepEqual(d.kept(), { key: KEY, service: 'brave' });
  assert.ok(!JSON.stringify(await searchKeyStatus('T')).includes(KEY));
  assert.equal(await deliverSearchKey('T'), true);
  for (const [key, service] of [['two words', 'brave'], ['', 'brave'], [KEY, 'somebody']]) assert.equal(await saveSearchKey('T', key, service), false);
  assert.equal(await removeSearchKey('T'), true);
  assert.equal((await searchKeyStatus('T')).service, '');
  forgetSearchSession('T');
  assert.equal(d.calls.at(-1), 'signedOut');
  desktop({ fails: true });
  assert.equal(await saveSearchKey('T', KEY, 'mojeek'), false);
});

test('a page without the desktop app has no own key', async () => {
  globalThis.window = {};
  assert.deepEqual(await searchKeyStatus('T'), { here: false, service: '', safe: true });
  assert.equal(await saveSearchKey('T', KEY, 'brave'), false);
  assert.equal(await deliverSearchKey('T'), false);
  forgetSearchSession('T');
});

test('the test hands the key over first and names the reason', async () => {
  const d = desktop();
  const answers = [{ ok: true, reason: '' }, { ok: false, reason: 'quota' }];
  globalThis.fetch = async (url, o) => { assert.equal(url, '/api/v1/search-key/test'); assert.equal(o.method, 'POST'); assert.equal(o.body, undefined); return { ok: true, json: async () => answers.shift() }; };
  assert.equal(await testSearchKey('T'), '');
  assert.deepEqual(d.calls, ['deliver']);
  assert.equal(await testSearchKey('T'), 'quota');
  globalThis.fetch = async () => { throw new Error('no'); };
  assert.equal(await testSearchKey('T'), 'failed');
});

test('the pages of such a service stay out of an export; those of the usual search stay in it', () => {
  const pages = [{ title: 'Fees', url: 'https://library.example/fees' }];
  assert.deepEqual(sourcesOf({ webSources: pages, webService: { service: 'brave', reason: '', found: 1 } }), []);
  assert.deepEqual(sourcesOf({ webSources: pages, webService: { service: 'brave', reason: 'key', found: 0 } }), ['Fees (https://library.example/fees)']);
  assert.deepEqual(keptWebSources({ webSources: pages }), pages);
  const chat = [{ role: 'assistant', content: 'It costs 12.', webSources: pages, webService: { service: 'mojeek', reason: '', found: 1 } }];
  for (const format of ['md', 'json', 'html', 'txt']) {
    assert.ok(!buildChatExport(chat, 'Fees?', format).content.includes('library.example'), format);
    assert.equal(buildChatExport([{ ...chat[0], webService: null }], 'Fees?', format).content.includes('library.example'), format !== 'html', format);
  }
  const headers = (v) => ({ get: () => v });
  assert.deepEqual(webServiceOf(headers(encodeURIComponent('{"service":"brave","reason":"key","found":0}'))), { service: 'brave', reason: 'key', found: 0 });
  for (const v of [null, 'null', '%', encodeURIComponent('{"service":"x"}')]) assert.equal(webServiceOf(headers(v)), null);
});

test('a question with web search hands the key over, one without does not; no key is kept in the window', () => {
  assert.match(read('App.jsx'), /if \(useWebSearch && !offline && !page\) await deliverSearchKey\(token\)/);
  for (const f of ['utils/searchKey.js', 'components/SearchKeyRow.jsx']) assert.doesNotMatch(read(f), /localStorage|sessionStorage/);
});

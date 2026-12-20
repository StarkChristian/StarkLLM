// The app tells the engine its language once, so that a first letter is read in it (src/utils/readingLanguage.js).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { tellReadingLanguage } from '../src/utils/readingLanguage.js';

const box = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) }; };

test('told once, and again after a change of the language', async () => {
  const sent = [];
  const storage = box();
  const ask = async (url, o) => { sent.push([url, o.method, JSON.parse(o.body).language]); return { ok: true, status: 200 }; };
  assert.equal(await tellReadingLanguage('t', 'tr', { storage, ask }), true);
  assert.equal(await tellReadingLanguage('t', 'tr', { storage, ask }), false);
  await tellReadingLanguage('t', 'fa', { storage, ask });
  assert.deepEqual(sent, [['/api/v1/ocr/app-language', 'PUT', 'tr'], ['/api/v1/ocr/app-language', 'PUT', 'fa']]);
});

test('a fault is tried again, a refusal for another account is not', async () => {
  const storage = box();
  const statuses = [503, 403];
  let calls = 0;
  const ask = async () => ({ ok: false, status: statuses[calls++] });
  for (let i = 0; i < 4; i += 1) assert.equal(await tellReadingLanguage('t', 'tr', { storage, ask }), false);
  assert.equal(calls, 2);
});

test('nothing is sent before the sign-in, and a dead engine does not throw', async () => {
  assert.equal(await tellReadingLanguage(null, 'tr', { storage: box(), ask: () => assert.fail('asked') }), false);
  assert.equal(await tellReadingLanguage('t', 'tr', { storage: box(), ask: () => { throw new TypeError('no engine'); } }), false);
});

test('the app does it after the sign-in', () => {
  assert.match(readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8'), /tellReadingLanguage\(token, language\(\)\)/);
});

// The chosen interface language is also kept by the engine: a page whose storage is empty (the address of the app
// changed) gets the choice back instead of the language of the system.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { languageStep, syncKeptLanguage, LANGUAGE_KEY } from '../src/utils/keptLanguage.js';

const CODES = ['en', 'de', 'fa', 'ar'];
const store = (init = {}) => { const m = new Map(Object.entries(init)); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, v) }; };
const engine = (saved, { status = 200 } = {}) => {
  const calls = [];
  const fetch = async (url, opts = {}) => {
    calls.push({ url, ...opts });
    if (opts.method === 'PUT') { saved = JSON.parse(opts.body).language; return { ok: true, json: async () => ({ language: saved }) }; }
    return { ok: status === 200, status, json: async () => ({ language: saved }) };
  };
  return { fetch, calls, saved: () => saved };
};

test('the step: the page wins, the engine fills an empty page', () => {
  assert.deepEqual(languageStep(null, 'fa', CODES), { restore: 'fa' });
  assert.deepEqual(languageStep('de', null, CODES), { keep: 'de' });
  assert.deepEqual(languageStep('de', 'fa', CODES), { keep: 'de' });
  assert.equal(languageStep('de', 'de', CODES), null);
  assert.equal(languageStep(null, null, CODES), null);
  assert.equal(languageStep(null, 'xx', CODES), null, 'a language this version does not have is not restored');
  assert.deepEqual(languageStep('xx', 'fa', CODES), { restore: 'fa' }, 'a broken value of the page counts as empty');
});

test('empty page storage: the choice of the engine comes back and the page reloads into it', async () => {
  const s = store(); const e = engine('fa'); let reloads = 0;
  const out = await syncKeptLanguage('tok', { codes: CODES, current: 'de', storage: s, fetch: e.fetch, reload: () => { reloads += 1; } });
  assert.equal(out, 'restored');
  assert.equal(s.getItem(LANGUAGE_KEY), 'fa');
  assert.equal(reloads, 1);
  assert.equal(e.calls[0].headers.Authorization, 'Bearer tok');
});

test('empty page storage, the system language is already the choice: kept without a reload', async () => {
  const s = store(); let reloads = 0;
  await syncKeptLanguage('tok', { codes: CODES, current: 'fa', storage: s, fetch: engine('fa').fetch, reload: () => { reloads += 1; } });
  assert.equal(s.getItem(LANGUAGE_KEY), 'fa');
  assert.equal(reloads, 0);
});

test('a choice of the page is told to the engine, once', async () => {
  const s = store({ [LANGUAGE_KEY]: 'ar' }); const e = engine(null); let reloads = 0;
  const opts = { codes: CODES, current: 'ar', storage: s, fetch: e.fetch, reload: () => { reloads += 1; } };
  assert.equal(await syncKeptLanguage('tok', opts), 'kept');
  assert.equal(e.saved(), 'ar');
  assert.equal(await syncKeptLanguage('tok', opts), null);
  assert.equal(e.calls.filter((c) => c.method === 'PUT').length, 1);
  assert.equal(reloads, 0);
});

test('not signed in, an engine that refuses or is away: nothing changes and nothing throws', async () => {
  const s = store(); let reloads = 0; const reload = () => { reloads += 1; };
  assert.equal(await syncKeptLanguage(null, { codes: CODES, current: 'de', storage: s, fetch: engine('fa').fetch, reload }), null);
  assert.equal(await syncKeptLanguage('tok', { codes: CODES, current: 'de', storage: s, fetch: engine('fa', { status: 401 }).fetch, reload }), null);
  assert.equal(await syncKeptLanguage('tok', { codes: CODES, current: 'de', storage: s, fetch: async () => { throw new Error('down'); }, reload }), null);
  assert.equal(s.getItem(LANGUAGE_KEY), null);
  assert.equal(reloads, 0);
});

test('the key is the one the page reads, and the app asks after sign-in', () => {
  const i18n = fs.readFileSync(new URL('../src/i18n/index.js', import.meta.url), 'utf8');
  assert.ok(i18n.includes(`'${LANGUAGE_KEY}'`));
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /syncKeptLanguage\(token, \{ codes: LANGUAGES\.map\(\(l\) => l\.code\), current: language\(\) \}\)/);
});

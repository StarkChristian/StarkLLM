// "What works now": asks the engine for the level in force, or looks ahead to the closed one while connected.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadWhatWorks } from '../src/utils/whatWorks.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8');

async function ask(opts, desktop) {
  const seen = [];
  globalThis.window = desktop ? { starkllmDesktop: {} } : {};
  globalThis.fetch = async (url, o) => { seen.push([new URL(url, 'http://x'), o]); return { ok: true, json: async () => ({ rows: [] }) }; };
  await loadWhatWorks('tok', opts);
  return seen[0];
}

test('while closed the level in force is asked for, while connected the closed one', async () => {
  let [u, o] = await ask({ offline: true, language: 'fa' }, true);
  assert.equal(u.pathname, '/api/v1/privacy/what-works');
  assert.equal(u.searchParams.get('level'), null);
  assert.equal(u.searchParams.get('language'), 'fa');
  assert.equal(u.searchParams.get('desktop'), 'true');
  assert.equal(o.headers.Authorization, 'Bearer tok');
  [u] = await ask({ offline: false, language: 'de' }, false);
  assert.equal(u.searchParams.get('level'), 'confidential');
  assert.equal(u.searchParams.get('desktop'), 'false');
});

test('an error of the engine is an error of the list', async () => {
  globalThis.fetch = async () => ({ ok: false, status: 500 });
  await assert.rejects(loadWhatWorks('tok', { offline: true, language: 'de' }));
  globalThis.fetch = async () => ({ ok: true, json: async () => [] });
  await assert.rejects(loadWhatWorks('tok', { offline: true, language: 'de' }), /not a list/);
});

test('the state is a sign and a word, and a border of its own for partly, waiting and missing', () => {
  const jsx = read('components/WhatWorks.jsx');
  assert.match(jsx, /<Icon size=\{14\} aria-hidden="true" \/> \{word\(\)\}/);
  const css = read('components/WhatWorks.module.css');
  assert.match(css, /\.partly, \.missing \{ border-style: dashed/);
  assert.match(css, /\.waits \{ border-style: dotted/);
});

test('the bar leads to the list', () => {
  assert.match(read('App.jsx'), /onWhatWorks=\{\(\) => \{ setSettingsSection\('privacy'\)/);
  assert.match(read('components/ConnectionSwitch.jsx'), /<button type="button"[^>]*onClick=\{onWhatWorks\}>\{t\('What works now'\)\}/);
});

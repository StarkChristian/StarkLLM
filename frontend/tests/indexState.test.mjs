import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { indexRepaired, indexUnreadable } from '../src/utils/indexState.js';

test('only an unreadable index is a problem; an older engine sends no state', () => {
  assert.equal(indexUnreadable({ state: 'unreadable', documents: 3 }), true);
  assert.equal(indexUnreadable({ state: 'ok', documents: 0 }), false);
  assert.equal(indexUnreadable(undefined), false);
  assert.equal(indexUnreadable(null), false);
});

test('the lists of dates show it, and not "no deadlines" next to it', () => {
  const src = (name) => fs.readFileSync(new URL(`../src/components/${name}.jsx`, import.meta.url), 'utf8');
  for (const name of ['Dashboard', 'Inbox', 'Deadlines']) assert.match(src(name), /<IndexProblem index=/, name);
  assert.match(src('Dashboard'), /dates\.length === 0 \? \(\s*!indexUnreadable\(home\.index\) && /);
  assert.match(src('Deadlines'), /\{!indexUnreadable\(data\.index\) && <EmptyState/);
});

test('a repaired index is said, also with an older engine that says nothing', () => {
  assert.equal(indexRepaired({ state: 'ok', documents: 0 }), null);
  assert.equal(indexRepaired(undefined), null);
  assert.deepEqual(indexRepaired({ state: 'ok', repaired: { waiting: 2 } }), { waiting: 2 });
  const src = fs.readFileSync(new URL('../src/components/IndexProblem.jsx', import.meta.url), 'utf8');
  const texts = [...src.matchAll(/\bt\('([^']+)'/g)].map((m) => m[1]);
  assert.ok(texts.length >= 8);
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const have = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const text of texts) {
      assert.ok(have[text], `${lang}: ${text}`);
      assert.equal(have[text].includes('{count}'), text.includes('{count}'), `${lang}: ${text}`);
    }
  }
});

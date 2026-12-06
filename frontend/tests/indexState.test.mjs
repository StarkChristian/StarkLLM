import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { indexUnreadable } from '../src/utils/indexState.js';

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

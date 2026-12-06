import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { chatToOpen, lastPlace, savePlace, workspaceToOpen } from '../src/utils/lastPlace.js';

const list = [{ id: 1, name: 'Meine Dokumente' }, { id: 2, name: 'Steuer 2026' }];
const memory = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) }; };

test('after a reload the open workspace and chat come back', () => {
  const s = memory();
  savePlace({ workspaceId: 2, chatId: 7 }, s);
  const place = lastPlace(s);
  assert.equal(workspaceToOpen(list, null, place).id, 2);
  assert.equal(chatToOpen([{ id: 9 }, { id: 7 }], 2, place), 7);
});

test('a fresh list keeps the open workspace (an invitation was accepted)', () => {
  assert.equal(workspaceToOpen(list, { id: 2 }, { workspaceId: 1 }).id, 2);
});

test('what is gone is not opened', () => {
  assert.equal(workspaceToOpen(list, { id: 5 }, { workspaceId: 6 }).id, 1);
  assert.equal(workspaceToOpen([], null, {}), null);
  assert.equal(chatToOpen([{ id: 9 }], 2, { workspaceId: 2, chatId: 7 }), 9);
  assert.equal(chatToOpen([{ id: 9 }, { id: 7 }], 1, { workspaceId: 2, chatId: 7 }), 9); // a chat of another workspace
  assert.equal(chatToOpen([], 2, {}), null);
});

test('nothing is kept after signing out; a window without storage works', () => {
  const s = memory();
  savePlace({ workspaceId: 2 }, s);
  savePlace(null, s);
  assert.deepEqual(lastPlace(s), {});
  assert.deepEqual(lastPlace({ getItem() { throw new Error('denied'); } }), {});
  savePlace({}, { setItem() { throw new Error('denied'); } });
  s.setItem('starkllm_place', '{broken');
  assert.deepEqual(lastPlace(s), {});
});

test('the app uses it', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(app, /setActiveWorkspace\(data\[0\]\)/);
  assert.match(app, /savePlace\(null\)/);
});

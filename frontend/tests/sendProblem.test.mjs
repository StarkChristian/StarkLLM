// C02 (MSI, 2.7.1-t1): a question sent while the engine was away showed "Error: Failed to fetch".
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createUnsent, sendProblem, withUnsent, withoutUnsent } from '../src/utils/sendProblem.js';

test('which case it is', () => {
  assert.equal(sendProblem(new TypeError('Failed to fetch')), 'unreachable');
  assert.equal(sendProblem(Object.assign(new Error('API error: 503'), { status: 503 })), 'busy');
  assert.equal(sendProblem(Object.assign(new Error('API error: 500'), { status: 500 })), 'failed');
  assert.equal(sendProblem(new TypeError('network error'), 'The first part'), 'cut');
});

test('the question is kept, and asked again only once', () => {
  const note = 'not sent';
  const chat = withUnsent([{ role: 'user', content: 'old' }, { role: 'assistant', content: 'answer' }], 'What now?', note);
  assert.deepEqual(chat.slice(2).map((m) => m.content), ['What now?', note]);
  assert.equal(chat[3].failedText, 'What now?');
  assert.deepEqual(withoutUnsent(chat, 'What now?').map((m) => m.content), ['old', 'answer']);
  assert.equal(withoutUnsent(chat, 'another question'), chat);
  const reached = [{ role: 'user', content: 'q' }, { role: 'assistant', content: 'error', isError: true, failedText: 'q' }];
  assert.equal(withoutUnsent(reached, 'q'), reached);             // the engine has that one: it stays
  assert.deepEqual(withoutUnsent([], 'q'), []);
  assert.equal(withUnsent(chat, '', note), chat);
  assert.equal(withUnsent([{ role: 'assistant', content: 'hi', greeting: true }], 'q', note).length, 2);
});

test('each chat keeps its own; a workspace without a chat too', () => {
  const u = createUnsent();
  u.keep(7, 1, 'in seven');
  u.keep(null, 2, 'in a new chat');
  assert.equal(u.get(7, 1), 'in seven');
  assert.equal(u.get(8, 1), '');
  assert.equal(u.get(null, 2), 'in a new chat');
  assert.equal(u.get(null, 1), '');
  u.drop(7, 1);
  assert.equal(u.get(7, 1), '');
  u.clear();
  assert.equal(u.get(null, 2), '');
});

test('the app never shows the text of the browser', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(app, /content: `Error: /);
  const url = new URL('../src/i18n/', import.meta.url);
  for (const l of ['de', 'fr', 'es', 'it', 'tr', 'fa', 'ar', 'zh', 'ja']) {
    const d = JSON.parse(readFileSync(new URL(`${l}.json`, url), 'utf8'));
    for (const k of Object.keys(d).filter((x) => /question is kept here|question was not sent/.test(x))) assert.ok(d[k] && d[k] !== k, `${l}: ${k}`);
  }
});

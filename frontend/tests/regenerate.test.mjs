// MSI, 2.7.1-t1, round 2: Stop then Regenerate stored the question twice (S03), an edited question got the old answer
// in front of the new one (S02), an open edit box stood in the next chat (S02b).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { cutFrom, questionTurn, withQuestionId } from '../src/utils/chatTurn.js';

const user = (o) => ({ role: 'user', content: 'q', ...o });
const bot = (o) => ({ role: 'assistant', content: 'a', ...o });

test('the greeting and the lines of uploads are no messages of the chat', () => {
  const list = [bot({ greeting: true }), { role: 'system', content: 'Reading…' }, user({ id: 5 }), bot({ turnId: 't' })];
  assert.deepEqual(cutFrom(list, 2), { from_message_id: 5, keep_count: 0 }); // it was 2: the question stayed
});

test('the id of the question is known from the answer, also before the chat is loaded again', () => {
  const list = [bot({ greeting: true }), user({ turnId: questionTurn('t1') }), bot({ turnId: 't1' })];
  const next = withQuestionId(list, 't1', 42);
  assert.equal(next[1].id, 42);
  assert.deepEqual(cutFrom(next, 1), { from_message_id: 42, keep_count: 0 });
  assert.equal(withQuestionId(next, 't1', 42), next);
  assert.equal(withQuestionId(list, 'other', 42), list);
  assert.equal(withQuestionId(list, 't1', NaN), list);
});

test('without an id the messages before it are counted as the engine counts them', () => {
  const list = [bot({ greeting: true }), user({}), bot({}), user({}), bot({ isError: true, interrupted: true }), user({}), bot({})];
  assert.deepEqual(cutFrom(list, 5), { keep_count: 3 });
});

test('a question that never reached the engine is only taken from the page', () => {
  const list = [user({ id: 1 }), bot({ id: 2 }), user({}), bot({ isError: true, unsent: true })];
  assert.equal(cutFrom(list, 2), null);
  assert.deepEqual(cutFrom(list, 0), { from_message_id: 1, keep_count: 0 });
});

test('the app deletes by message, and the edit box closes with its chat', () => {
  const app = readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /handleTruncateChat\(userMsg\)/);
  assert.match(app, /handleTruncateChat\(edited, newText\)/);
  assert.doesNotMatch(app, /keep_count: keepCount/);
  // a new chat and a reset chat are empty: the start page, no greeting bubble (owner 14 Dec)
  assert.doesNotMatch(app, /What shall we work on\?|explore next\?|Chat loaded\. How can I help/);
  assert.ok((app.match(/setMessages\(\[\]\)/g) || []).length >= 3);
  const area = readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(area, /setEditingIndex\(null\); setEditText\(''\); \}, \[chatId\]/);
});

// Context step 4: the notes a web task wrote down on its pages (desktop/webtask-context.js) come with its answer, are kept
// with the chat (POST /chat/web-task stores them in the answer's sources) and go to a follow-up.
import test from 'node:test';
import assert from 'node:assert/strict';
import { initialWebTask, reduceWebTask, previousWebTask } from '../src/utils/webTask.js';

test('the answer event carries the notes; without notes nothing is added', () => {
  const s = reduceWebTask(initialWebTask('kettle'), { type: 'answer', text: 'b.example, 17.50 EUR', findings: ['a.example: Kettle 19.90 EUR', 'b.example: Kettle 17.50 EUR', 7] });
  assert.deepEqual(s.findings, ['a.example: Kettle 19.90 EUR', 'b.example: Kettle 17.50 EUR']);
  assert.equal('findings' in reduceWebTask(initialWebTask('x'), { type: 'answer', text: 'y', findings: [] }), false);
});

test('a follow-up gets the notes of the task before, live or loaded with the chat', () => {
  const live = [{ role: 'user', content: 'kettle?' }, { role: 'assistant', content: 'b', webTask: { status: 'done', answer: 'b', findings: ['b.example: 17.50 EUR'] } }];
  assert.deepEqual(previousWebTask(live), { task: 'kettle?', answer: 'b', findings: ['b.example: 17.50 EUR'] });
  const loaded = [{ role: 'user', content: 'kettle?' }, { role: 'assistant', content: 'b', sources: { web_task: true, answer: 'b', findings: ['b.example: 17.50 EUR'] } }];
  assert.deepEqual(previousWebTask(loaded), { task: 'kettle?', answer: 'b', findings: ['b.example: 17.50 EUR'] });
  const many = Array.from({ length: 30 }, (_, k) => `x: ${k}`);
  assert.equal(previousWebTask([{ role: 'user', content: 'q' }, { role: 'assistant', content: 'a', sources: { web_task: true, findings: many } }]).findings.length, 15);
});

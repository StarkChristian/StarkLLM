// MSI demo film v2: "Zum Chat" in the task window brings the open card into view again (WebTaskCard.jsx counts it).
import test from 'node:test';
import assert from 'node:assert/strict';
import { reduceWebTask, initialWebTask } from '../src/utils/webTask.js';

test('"show-card" counts up and keeps the open question', () => {
  let s = reduceWebTask(initialWebTask('x'), { type: 'ask', qid: 'q1', ask: 'confirm', text: 'Book' });
  s = reduceWebTask(s, { type: 'show-card' });
  s = reduceWebTask(s, { type: 'show-card' });
  assert.equal(s.shown, 2);
  assert.equal(s.ask.qid, 'q1');
});

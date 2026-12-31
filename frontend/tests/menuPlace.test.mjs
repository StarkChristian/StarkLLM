import { test } from 'node:test';
import assert from 'node:assert/strict';
import { opensDown } from '../src/utils/menuPlace.js';

// a button inside a message inside the scrolling chat log, which starts 100 px from the top of the window
const box = (top, overflowY, parentElement = null) => ({ overflowY, parentElement, getBoundingClientRect: () => ({ top }) });
const style = (e) => ({ overflowY: e.overflowY });
const inLog = (buttonTop) => {
  const log = box(100, 'auto', box(0, 'visible'));
  const message = box(buttonTop - 20, 'visible', log);
  return box(buttonTop, 'visible', message);
};

test('the menu of the first answer, close to the top of the chat, opens downwards', () => {
  assert.equal(opensDown(inLog(150), 90, style), true);
});

test('with room above the button the menu opens upwards, as before', () => {
  assert.equal(opensDown(inLog(400), 90, style), false);
});

test('a taller menu needs more room above', () => {
  assert.equal(opensDown(inLog(220), 90, style), false);
  assert.equal(opensDown(inLog(220), 160, style), true);
});

test('without a scrolling box the top of the window counts; no button, no change', () => {
  assert.equal(opensDown(box(50, 'visible', box(0, 'visible')), 90, style), true);
  assert.equal(opensDown(null, 90, style), false);
});

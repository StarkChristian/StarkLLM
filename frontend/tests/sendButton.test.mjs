import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sendButtonAction, SEND_STOP_GUARD_MS } from '../src/utils/sendButton.js';

// the button as the message box uses it: presses at the given times, the answer begins with the press that sends
function press(times, { generating = false } = {}) {
  let isGenerating = generating, startedAt = -Infinity, stoppedAt = -Infinity;
  return times.map((now) => {
    const action = sendButtonAction({ isGenerating, now, startedAt, stoppedAt });
    if (action === 'send') { isGenerating = true; startedAt = now; }
    if (action === 'stop') { isGenerating = false; stoppedAt = now; }
    return action;
  });
}

test('a double click on Send sends once and does not stop the answer', () => {
  assert.deepEqual(press([1000, 1090]), ['send', 'nothing']);
  assert.deepEqual(press([1000, 1500]), ['send', 'nothing']); // the slowest double click of Windows' default setting
  assert.deepEqual(press([1000, 1090, 1180, 1270]), ['send', 'nothing', 'nothing', 'nothing']);
});

test('Stop works after the guard time', () => {
  assert.deepEqual(press([1000, 1000 + SEND_STOP_GUARD_MS]), ['send', 'stop']);
  assert.deepEqual(press([1000, 60000]), ['send', 'stop']);
});

test('a double click on Stop does not send what is being typed', () => {
  assert.deepEqual(press([1000, 5000, 5090]), ['send', 'stop', 'nothing']);
  assert.deepEqual(press([1000, 5000, 5000 + SEND_STOP_GUARD_MS]), ['send', 'stop', 'send']);
});

test('an answer that was already running when the chat was opened can be stopped at once', () => {
  assert.deepEqual(press([10], { generating: true }), ['stop']);
});

test('the guard is longer than a double click and shorter than a thought', () => {
  assert.ok(SEND_STOP_GUARD_MS > 500 && SEND_STOP_GUARD_MS <= 1000);
});

test('the message box asks before it stops or sends', () => {
  const src = readFileSync(new URL('../src/components/InputBar.jsx', import.meta.url), 'utf8');
  assert.match(src, /onClick=\{pressSendOrStop\}[^>]*stopBtn|stopBtn[^>]*onClick=\{pressSendOrStop\}/);
  assert.match(src, /sendBtn[^>]*onClick=\{pressSendOrStop\}/);
  assert.doesNotMatch(src, /onClick=\{onStopGeneration\}/);
});

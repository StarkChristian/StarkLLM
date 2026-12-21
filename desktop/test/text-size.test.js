// Ctrl/Cmd + Plus, Minus and 0 change StarkLLM's own text size; Electron's zoom (the default menu on Windows, a zoom
// saved by an older version, pinching) must not change the window as well.
const test = require('node:test');
const assert = require('node:assert/strict');
const { textSizeKey, attachTextSize } = require('../text-size');

const key = (o) => ({ type: 'keyDown', control: false, meta: false, alt: false, shift: false, key: '', code: '', ...o });

test('the keys of the text size, on Windows and on a Mac, also on the number pad', () => {
  assert.equal(textSizeKey(key({ control: true, key: '=' })), 1);
  assert.equal(textSizeKey(key({ control: true, shift: true, key: '+' })), 1);
  assert.equal(textSizeKey(key({ meta: true, key: '-' })), -1);
  assert.equal(textSizeKey(key({ control: true, code: 'NumpadSubtract', key: '-' })), -1);
  assert.equal(textSizeKey(key({ control: true, key: '0', code: 'Digit0' })), 0);
  assert.equal(textSizeKey(key({ control: true, code: 'Numpad0' })), 0);
});

test('other keys, key-up, typing without Ctrl and AltGr combinations are left alone', () => {
  assert.equal(textSizeKey(key({ control: true, key: 'k' })), null);
  assert.equal(textSizeKey(key({ key: '+' })), null);
  assert.equal(textSizeKey(key({ control: true, alt: true, key: '0' })), null);
  assert.equal(textSizeKey({ ...key({ control: true, key: '=' }), type: 'keyUp' }), null);
  assert.equal(textSizeKey(null), null);
});

test('the window is caught before Electron zooms, the page gets the step, and any old zoom is reset', () => {
  const on = {};
  const sent = [];
  const calls = [];
  const wc = {
    on: (name, fn) => { on[name] = fn; },
    send: (ch, v) => sent.push([ch, v]),
    setZoomFactor: (f) => calls.push(['zoom', f]),
    setVisualZoomLevelLimits: (a, b) => calls.push(['pinch', a, b]),
  };
  attachTextSize(wc);
  let prevented = 0;
  const event = { preventDefault: () => { prevented += 1; } };
  on['before-input-event'](event, key({ control: true, key: '=' }));
  on['before-input-event'](event, key({ control: true, key: '0' }));
  on['before-input-event'](event, key({ control: true, key: 'c' }));
  assert.equal(prevented, 2);
  assert.deepEqual(sent, [['text-size:step', 1], ['text-size:step', 0]]);
  on['did-finish-load']();
  assert.deepEqual(calls, [['zoom', 1], ['pinch', 1, 1]]);
});

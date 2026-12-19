// "Open the browser" (#696): the button brings the window to the front, also when it was minimised.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

test('a minimised browser window comes back, a hidden one is shown, both get the keyboard', () => {
  const source = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  const body = /function openBrowserForUser\(\) \{([\s\S]*?)\n\}/.exec(source.replace(/\r\n/g, '\n'))[1];
  const run = (minimised) => {
    const done = [];
    const w = { isMinimized: () => minimised, restore: () => done.push('restore'), show: () => done.push('show'), focus: () => done.push('focus') };
    const names = ['featureOn', 'openWindow', 'tabs', 'newTab', 'START_PAGE'];
    assert.deepEqual(new Function(...names, body)(() => true, () => w, { count: 1 }, () => {}, ''), { ok: true });
    return done;
  };
  assert.deepEqual(run(true), ['restore', 'focus']);
  assert.deepEqual(run(false), ['show', 'focus']);
});

// Ollama that does not answer on Windows: the app once, then "ollama serve" once, never next to one that answers
// (ollama-start.js; second test PC, 20 Dec 2026: after the one-click install only "ollama serve" by hand helped).
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { startOllamaWin } = require('../ollama-start');

const APP = path.join('C:', 'Users', 'u', 'AppData', 'Local', 'Programs', 'Ollama', 'ollama app.exe');
const SERVE = path.join(path.dirname(APP), 'ollama.exe');

function fake({ upAfter = Infinity, exists = () => true, alreadyUp = false } = {}) {
  const launched = [];
  const statuses = [];
  let up = alreadyUp;
  return {
    launched, statuses,
    opts: {
      appFile: APP, exists, status: (s) => statuses.push(s),
      isUp: async () => up,
      launch: (file, args) => { launched.push([file, args]); if (launched.length >= upAfter) up = true; return true; },
      waitFor: async (check) => check()
    }
  };
}

test('an Ollama that answers is left alone', async () => {
  const f = fake({ alreadyUp: true });
  assert.deepEqual(await startOllamaWin(f.opts), { up: true, how: 'running' });
  assert.deepEqual(f.launched, []);
});

test('the app comes up: nothing more is started', async () => {
  const f = fake({ upAfter: 1 });
  assert.deepEqual(await startOllamaWin(f.opts), { up: true, how: 'app' });
  assert.deepEqual(f.launched, [[APP, []]]);
  assert.deepEqual(f.statuses, ['Starting Ollama...']);
});

test('the app brings no server up: "ollama serve" once, then it answers', async () => {
  const f = fake({ upAfter: 2 });
  assert.deepEqual(await startOllamaWin(f.opts), { up: true, how: 'serve' });
  assert.deepEqual(f.launched, [[APP, []], [SERVE, ['serve']]]);
});

test('still nothing: one attempt each, no loop', async () => {
  const f = fake();
  assert.deepEqual(await startOllamaWin(f.opts), { up: false, how: 'no-answer' });
  assert.equal(f.launched.length, 2);
});

test('not installed: nothing is started', async () => {
  const f = fake({ exists: () => false });
  assert.deepEqual(await startOllamaWin(f.opts), { up: false, how: 'not-installed' });
  assert.deepEqual(f.launched, []);
});

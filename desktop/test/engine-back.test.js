// What the window does while the engine watch starts the engine again (engine-back.js)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const { createEngineBack } = require('../engine-back');

function setup({ url = 'http://127.0.0.1:5173/', status = { hasKey: false }, unlockResult = { ok: true } } = {}) {
  const seen = { sent: [], unlocks: 0, relocks: 0, obtains: 0, passphrase: 0, lines: [] };
  const win = { isDestroyed: () => false, webContents: { getURL: () => url, send: (ch, s) => seen.sent.push([ch, s]) } };
  const b = createEngineBack({
    window: () => win, isApp: (u) => u.startsWith('http://127.0.0.1:5173'), keys: () => ({ status: () => status }),
    unlock: async () => { seen.unlocks += 1; return unlockResult; }, relock: () => { seen.relocks += 1; },
    obtain: async () => { seen.obtains += 1; }, askPassphrase: async () => { seen.passphrase += 1; }, log: (l) => seen.lines.push(l)
  });
  return { b, seen };
}

test('the app page hears "restarting", then "running", and is not loaded anew', async () => {
  const { b, seen } = setup();
  b.down();
  await b.back();
  assert.deepStrictEqual(seen.sent, [['engine:state', 'restarting'], ['engine:state', 'running']]);
  assert.deepStrictEqual([seen.unlocks, seen.relocks, seen.obtains, seen.passphrase], [0, 1, 1, 0]);
});

test('with protection on, the restarted engine gets the data key before the page hears "running"', async () => {
  const order = [];
  const { b, seen } = setup({ status: { hasKey: true, passphrase: false } });
  const send = seen.sent.push.bind(seen.sent);
  seen.sent.push = (x) => { order.push(x[1]); return send(x); };
  await b.back();
  assert.strictEqual(seen.unlocks, 1);
  assert.deepStrictEqual(order, ['running']);
});

test('a key with a passphrase: the passphrase page opens, and "running" is not sent before it', async () => {
  const { b, seen } = setup({ status: { hasKey: true, passphrase: true } });
  await b.back();
  assert.deepStrictEqual([seen.passphrase, seen.unlocks, seen.sent.length], [1, 0, 0]);
});

test('a window that does not show the app (an error page) hears nothing and is left as it is', async () => {
  const { b, seen } = setup({ url: 'data:text/html,problem', status: { hasKey: true, passphrase: true } });
  b.down();
  await b.back();
  assert.deepStrictEqual([seen.sent.length, seen.passphrase, seen.relocks], [0, 0, 1]);   // the next start (Retry) hands the key over
});

test('a refused key is written to the log, and the page still hears "running" (it shows the locked state itself)', async () => {
  const { b, seen } = setup({ status: { hasKey: true }, unlockResult: { error: 'engine-refused' } });
  await b.back();
  assert.match(seen.lines.join('\n'), /did not take the key \(engine-refused\)/);
  assert.deepStrictEqual(seen.sent, [['engine:state', 'running']]);
});

test('the app wires it: the watch tells the window, and the preload passes only the two states on', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /down: engineBack\.down, back: engineBack\.back/);
  assert.match(main, /relock: \(\) => \{ engineUnlocked = false; \}/);
  assert.doesNotMatch(main, /back: \(\) => \{[^}]*loadApp\(\)/);
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  assert.match(preload, /onEngineState: \(cb\) => \{\s+const handler = \(_event, state\) => cb\(state === 'restarting' \? 'restarting' : 'running'\);/);
});

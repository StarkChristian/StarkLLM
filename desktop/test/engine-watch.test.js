// The engine watch (engine-watch-core.js): an engine without Docker that ends by itself is started again, at most three
// times; then the window says so with Retry, and the phone link does not say "Connected" while the engine is gone
// (Android and Mac test, 26 Dec 2026, A7).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { EventEmitter } = require('events');
const { createEngineWatch, PAUSES_MS } = require('../engine-watch-core');

function watch(results, extra = {}) {
  const seen = { restarts: 0, down: 0, back: 0, gaveUp: 0, pauses: [], lines: [] };
  const w = createEngineWatch({
    restart: async () => { seen.restarts += 1; const r = results.shift(); if (r instanceof Error) throw r; return r || { ok: false }; },
    down: () => { seen.down += 1; }, back: () => { seen.back += 1; }, gaveUp: () => { seen.gaveUp += 1; }, log: (l) => seen.lines.push(l),
    pause: async (ms) => { seen.pauses.push(ms); }, ...extra
  });
  return { w, seen };
}

test('an engine that ends by itself is started again, and runs again', async () => {
  const { w, seen } = watch([{ ok: true }]);
  w.started({ fresh: true });
  assert.strictEqual(w.up(), true);
  await w.lost(1);
  assert.deepStrictEqual([seen.restarts, seen.back, seen.gaveUp], [1, 1, 0]);
  assert.strictEqual(seen.down, 1);                                   // the window hears it once, before the first try
  assert.deepStrictEqual(seen.pauses, [PAUSES_MS[0]]);
  assert.strictEqual(w.state(), 'running');
});

test('three starts that fail: the window is told, and nothing more is started by itself', async () => {
  const { w, seen } = watch([{ ok: false, detail: 'port' }, new Error('boom'), { ok: false }]);
  w.started({ fresh: true });
  await w.lost('SIGKILL');
  assert.deepStrictEqual([seen.restarts, seen.back, seen.gaveUp], [3, 0, 1]);
  assert.deepStrictEqual(seen.pauses, [2000, 10000, 30000]);          // pauses that grow
  assert.strictEqual(w.state(), 'stopped');
  assert.strictEqual(w.up(), false);                                   // the phone link says "not ready"
  await w.lost(1);                                                     // a later end changes nothing until Retry
  assert.strictEqual(seen.restarts, 3);
  w.stop(); w.started({ fresh: true });                                // Retry: a start by hand, the tries anew
  assert.strictEqual(w.up(), true);
});

test('an engine that ends again right after each start is not started forever', async () => {
  let t = 0;
  const { w, seen } = watch([{ ok: true }, { ok: true }, { ok: true }, { ok: true }], { now: () => t });
  w.started({ fresh: true });
  for (let i = 0; i < 4; i++) { t += 1000; await w.lost(1); }
  assert.deepStrictEqual([seen.restarts, seen.gaveUp], [3, 1]);
});

test('an engine that ran for ten minutes counts as healthy again', async () => {
  let t = 0;
  const { w, seen } = watch([{ ok: true }, { ok: true }, { ok: true }, { ok: true }, { ok: true }], { now: () => t });
  w.started({ fresh: true });
  for (let i = 0; i < 5; i++) { t += 11 * 60 * 1000; await w.lost(1); }
  assert.deepStrictEqual([seen.restarts, seen.gaveUp], [5, 0]);
});

test('an end during a start, or after the app stopped the engine, starts nothing', async () => {
  const { w, seen } = watch([{ ok: true }]);
  await w.lost(1);                                                     // idle: the app's own start says what went wrong
  w.started(); w.stop();
  await w.lost(1);
  assert.strictEqual(seen.restarts, 0);
});

test('a start by hand during a restart wins: the restart stops', async () => {
  let w;
  const { w: made, seen } = watch([{ ok: true }], { pause: async () => { w.stop(); } });
  w = made;
  w.started({ fresh: true });
  await w.lost(1);
  assert.deepStrictEqual([seen.restarts, seen.back, seen.down], [0, 0, 1]);   // the window heard "restarting"; the start by hand loads it anew
});

test('native-engine.js reports an engine that ends by itself, not one it stopped', () => {
  const native = require('../native-engine');
  const lost = [];
  native.whenLost((code) => lost.push(code));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'engine-watch-'));
  const children = [];
  const spawnImpl = () => { const c = new EventEmitter(); c.pid = 2 ** 30; c.exitCode = null; c.kill = () => {}; children.push(c); return c; };
  try {
    native.startNative(dir, { port: 1, userDir: dir, env: {}, logFile: path.join(dir, 'engine-native.log'), spawnImpl, platform: 'linux' });
    children[0].emit('exit', null, 'SIGKILL');                         // ended from outside
    assert.deepStrictEqual(lost, ['SIGKILL']);
    native.startNative(dir, { port: 1, userDir: dir, env: {}, logFile: path.join(dir, 'engine-native.log'), spawnImpl, platform: 'linux' });
    native.stopNative();                                               // the app ends it: no loss
    children[1].exitCode = 0;
    children[1].emit('exit', 0, null);
    assert.deepStrictEqual(lost, ['SIGKILL']);
  } finally {
    native.whenLost(null);
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('stopping a process group never signals the app\'s own group or every process', () => {
  const { stopGroup } = require('../native-engine');
  const sent = [];
  for (const pid of [0, 1, -5, undefined, NaN, 1.5]) stopGroup(pid, { kill: (p, s) => sent.push([p, s]), state: () => '', pause: () => {} });
  assert.deepStrictEqual(sent, []);
  stopGroup(4321, { kill: (p, s) => sent.push([p, s]), state: () => '', pause: () => {} });
  assert.deepStrictEqual(sent, [[-4321, 'SIGTERM'], [-4321, 'SIGKILL']]);
});

test('the app wires it: restart, Retry, and the phone link asks the watch', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /createEngineWatch\(\{ native: nativeEngine,/);
  assert.match(main, /if \(starting \|\| engineWatch\.busy\(\)\) return;/);
  assert.match(main, /engineWatch\.stop\(\);/);
  assert.match(main, /if \(result\.ok\) engineWatch\.started\(\{ fresh: true \}\);/);
  assert.match(main, /engineReady: async \(\) => engineWatch\.up\(\) && trust\.current\(apiUrl\(\)\)/);
  assert.match(main, /t\('The StarkLLM engine stopped and could not be started again\. Its log is in \{log\}\.'/);
});

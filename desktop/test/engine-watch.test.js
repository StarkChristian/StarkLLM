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

// ---- an engine that hangs: the ping
const { EventEmitter: Emitter } = require('events');
function pinged(answers, extra = {}) {
  const seen = { stops: 0, restarts: 0, asked: [], lines: [] };
  const native = { runningEngine: () => ({}), stopNative: () => { seen.stops += 1; }, ...extra.native };
  const monitor = new Emitter();
  const w = createEngineWatch({
    native, power: () => monitor, every: () => {}, pause: async () => {}, log: (l) => seen.lines.push(l),
    restart: async () => { seen.restarts += 1; return { ok: true }; },
    askAlive: async (ms) => { seen.asked.push(ms); const a = answers.shift(); if (a !== 'answer') throw new Error('no answer in time'); },
    ...extra.watch
  });
  return { w, seen, monitor };
}
const rounds = async (w, n) => { for (let i = 0; i < n; i++) await w.ping(); };

test('an engine that answers the ping is left alone; three misses are not yet a hang', async () => {
  const { w, seen } = pinged(['answer', 'miss', 'miss', 'miss', 'answer', 'miss', 'miss', 'miss']);
  w.started({ fresh: true });
  await rounds(w, 8);
  assert.deepStrictEqual([seen.stops, seen.restarts], [0, 0]);
  assert.deepStrictEqual(seen.asked, Array(8).fill(10000));          // 10 s to answer
});

test('four misses in a row: the engine is stopped and started again, and the phone hears "not ready" from the second', async () => {
  const { w, seen } = pinged(['miss', 'miss', 'miss', 'miss']);
  w.started({ fresh: true });
  await w.ping();
  assert.strictEqual(w.up(), true);
  await w.ping();
  assert.strictEqual(w.up(), false);                                  // the phone link's hello says not ready
  await rounds(w, 2);
  assert.deepStrictEqual([seen.stops, seen.restarts], [1, 1]);
  assert.strictEqual(w.state(), 'running');
  assert.strictEqual(w.up(), true);
});

test('a hang and a crash share the three tries', async () => {
  let t = 0;
  const { w, seen } = pinged(Array(12).fill('miss'), { watch: { now: () => t } });
  w.started({ fresh: true });
  await rounds(w, 4);                                                  // a hang: try 1
  t += 1000; await w.lost(1);                                          // a crash: try 2
  t += 1000; await rounds(w, 4);                                       // a hang: try 3
  t += 1000; await w.lost(1);                                          // no try left
  assert.strictEqual(seen.restarts, 3);
  assert.strictEqual(w.state(), 'stopped');
});

test('no pings while the computer sleeps, and after waking up the count starts anew', async () => {
  const { w, seen, monitor } = pinged(['miss', 'miss', 'miss', 'miss', 'miss', 'miss']);
  w.started({ fresh: true });
  await rounds(w, 3);
  monitor.emit('suspend');
  await rounds(w, 5);
  assert.strictEqual(seen.asked.length, 3);
  monitor.emit('resume');
  await w.ping();                                                      // the first round after waking up waits
  assert.strictEqual(seen.asked.length, 3);
  await rounds(w, 3);
  assert.deepStrictEqual([seen.asked.length, seen.stops], [6, 0]);     // three misses again, not six
});

test('no pings during a start, after giving up, or for an engine that is not the app\'s own', async () => {
  const { w, seen } = pinged(['miss'], { native: { runningEngine: () => null } });
  await w.ping();                                                      // idle
  w.started({ fresh: true });
  await rounds(w, 5);                                                  // Docker or left behind: not ours
  assert.strictEqual(seen.asked.length, 0);
});

test('an older engine without /alive answers 404, and that counts as an answer', async () => {
  const { w, seen } = pinged([], { watch: { askAlive: async () => ({ ok: false, status: 404 }) } });
  w.started({ fresh: true });
  await rounds(w, 6);
  assert.strictEqual(seen.stops, 0);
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
  assert.match(main, /askAlive: \(ms\) => localFetch\(`\$\{apiUrl\(\)\}\/alive`, \{ timeoutMs: ms \}\), power: \(\) => require\('electron'\)\.powerMonitor/);
  assert.match(main, /t\('The StarkLLM engine stopped and could not be started again\. Its log is in \{log\}\.'/);
});

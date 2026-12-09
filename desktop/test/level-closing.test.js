// Closing the privacy switch (#380: Offline or Confidential) ends what already runs: requests, downloads of updates,
// models and engine packages. The network log marks them "cut" (Settings: "Ended by the switch"). node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const { createGuard } = require('../netguard');
const { switchLevel } = require('../engine-offline');
const { download } = require('../ollama-install');

const CLOSED = ['offline', 'confidential'];
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-closing-'));
const within = (ms, p) => Promise.race([p, new Promise((_, reject) => setTimeout(() => reject(new Error(`not within ${ms} ms`)), ms))]);
const waitFor = async (fn, ms = 5000) => {
  const t0 = Date.now();
  while (!fn()) {
    if (Date.now() - t0 > ms) throw new Error('waited too long');
    await new Promise((r) => setTimeout(r, 20));
  }
};

test('a request that runs is aborted, marked "cut" in the log, and named', async () => {
  for (const level of CLOSED) {
    const g = createGuard({ dir: null });
    let signal = null;
    const call = g.wrapFetch((url, o) => new Promise((_, reject) => { signal = o.signal; o.signal.addEventListener('abort', () => reject(o.signal.reason)); }), 'update_check');
    const running = call('https://example.org/x');
    await Promise.resolve();
    assert.strictEqual(signal.aborted, false);
    g.setLevel(level);
    await within(2000, assert.rejects(running, (e) => e.code === 'STARKLLM_OFFLINE'));
    assert.strictEqual(g.list()[0].outcome, 'cut', level);
    assert.deepStrictEqual(g.lastStopped(), ['update_check'], level);
  }
});

test('"fully offline" (setOffline) ends them too', () => {
  const g = createGuard({ dir: null });
  const h = g.begin('engine_download', 'https://github.com/x');
  g.setOffline(true);
  assert.strictEqual(h.signal.aborted, true);
  assert.deepStrictEqual(g.lastStopped(), ['engine_download']);
});

test('the caller’s own signal still works, and a request to this PC is never ended', async () => {
  const g = createGuard({ dir: null });
  const seen = [];
  const call = g.wrapFetch(async (url, o) => { seen.push(o.signal); return { status: 200, headers: { get: () => null } }; }, 'ui');
  const own = new AbortController();
  await call('https://example.org/x', { signal: own.signal });
  own.abort();
  assert.strictEqual(seen[0].aborted, true);
  await call('http://127.0.0.1:8000/x', {});
  assert.strictEqual(seen[1], undefined);
  g.setLevel('confidential');
  assert.deepStrictEqual(g.lastStopped(), [], 'a request that is over is not named');
});

test('a body that is still read after the headers is ended', async () => {
  const g = createGuard({ dir: null });
  let signal = null;
  await g.wrapFetch(async (url, o) => { signal = o.signal; return { status: 200, headers: { get: () => null } }; }, 'update_check')('https://example.org/big');
  g.setLevel('offline');
  assert.strictEqual(signal.aborted, true);
});

test('what the local Ollama fetches for the app (a model download) is ended too', () => {
  const g = createGuard({ dir: null });
  const h = g.begin('model_download', 'http://127.0.0.1:11434/api/pull', '', { via: 'https://registry.ollama.ai' });
  assert.strictEqual(h.signal.aborted, false);
  g.setLevel('offline');
  assert.strictEqual(h.signal.aborted, true);
  h.fail(new Error('interrupted'));
  assert.strictEqual(g.list()[0].outcome, 'cut');
  assert.deepStrictEqual(g.lastStopped(), ['model_download']);
});

test('Connected, and a failure of its own, end nothing', () => {
  const g = createGuard({ dir: null });
  const h = g.begin('update_download', 'https://example.org/x');
  g.setLevel('connected');
  assert.strictEqual(h.signal.aborted, false);
  assert.deepStrictEqual(g.lastStopped(), []);
  h.fail(new Error('404'));
  assert.strictEqual(g.list()[0].outcome, 'error');
});

test('a download of the app (Ollama installer, engine package) ends within two seconds', async () => {
  let gone = false;
  const server = http.createServer((req, res) => {
    req.on('close', () => { gone = true; });
    res.on('close', () => { gone = true; });
    res.writeHead(200, { 'Content-Length': '1000000' });
    res.write('x'.repeat(1000));
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  // the module fetches https only: the same request against the local http server
  const https = require('https');
  const realGet = https.get;
  https.get = (url, o, cb) => http.get(`http://127.0.0.1:${server.address().port}/`, o, cb);
  const g = createGuard({ dir: null });
  const h = g.begin('engine_download', 'https://github.com/x');
  let got = 0;
  try {
    const running = download('https://github.com/x', path.join(tmp, 'part'), (done) => { got = done; }, 5, () => {}, h.signal);
    running.catch(() => {});
    await waitFor(() => got > 0);
    g.setLevel('confidential');
    await within(2000, assert.rejects(running));
    await waitFor(() => gone, 2000);
  } finally {
    https.get = realGet;
    server.closeAllConnections();
    server.close();
  }
});

test('the code that downloads passes the signal on', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  assert.match(read('engine.js'), /pullModelNow\(name, onStatus, announced\.signal\)/);
  assert.match(read('ollama-install.js'), /\}, announced\.signal\)\);/);
  assert.match(read('native-engine.js'), /\}, 5, onHop, dl\.signal\);/);
  assert.match(read('native-engine.js'), /readText\(url \+ '\.sha256', d, onHop, sum\.signal\)/);
  assert.match(read('updates.js'), /await autoUpdater\.downloadUpdate\(token\);/);
  const main = read('main.js');
  assert.strictEqual((main.match(/engineDetail: r\.engineDetail, stopped: r\.stopped \}/g) || []).length, 2, 'both IPC answers of the switch');
});

test('the answer of the switch names what closing ended; opening names nothing', async () => {
  const g = createGuard({ dir: null });
  g.begin('update_download', 'https://example.org/x');
  g.begin('model_download', 'http://127.0.0.1:11434/api/pull', '', { via: 'https://registry.ollama.ai' });
  const engine = async (level) => ({ ok: true, offline: level !== 'connected', level });
  const r = await switchLevel({ guard: g, level: 'offline', setEngine: engine });
  assert.deepStrictEqual(r.stopped, ['model_download', 'update_download']);
  const back = await switchLevel({ guard: g, level: 'connected', setEngine: engine });
  assert.deepStrictEqual(back.stopped, []);
});

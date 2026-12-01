// Closing the connection level ends what already runs in the app: downloads, installations, requests. node --test
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const Module = require('module');
const { EventEmitter } = require('events');
const { PassThrough } = require('stream');
const { createGuard } = require('../netguard');
const { switchLevel } = require('../engine-offline');
const { download } = require('../ollama-install');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-closing-'));
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {} }, ipcMain: { handle() {} } };
  return load.call(this, name, ...rest);
};
const connections = require('../connections');
const mcp = require('../mcp');

// connections that are programs are off on macOS (platform-features.js)
const NOT_ON_MAC = process.platform === 'darwin';
const CLOSED = ['home', 'confidential'];
const within = (ms, p) => Promise.race([p, new Promise((_, reject) => setTimeout(() => reject(new Error(`not within ${ms} ms`)), ms))]);
const waitFor = async (fn, ms = 5000) => { const t = Date.now(); while (!fn()) { if (Date.now() - t > ms) throw new Error('waited too long'); await new Promise((r) => setTimeout(r, 20)); } };

test('a request that runs is aborted, listed as ended, and named', async () => {
  for (const level of CLOSED) {
    const g = createGuard({ dir: null });
    let signal = null;
    const call = g.wrapFetch((url, o) => new Promise((_, reject) => { signal = o.signal; o.signal.addEventListener('abort', () => reject(o.signal.reason)); }), 'update_check');
    const running = call('https://example.org/x');
    await Promise.resolve();
    assert.strictEqual(signal.aborted, false);
    g.setLevel(level);
    await within(2000, assert.rejects(running, (e) => e.code === 'STARKLLM_OFFLINE'));
    assert.strictEqual(g.list()[0].outcome, 'cut');
    assert.deepStrictEqual(g.lastStopped(), ['update_check']);
  }
});

test('the caller’s own signal still works, and a request to this PC has no reason to be ended', async () => {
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
  g.setLevel('confidential');
  assert.strictEqual(signal.aborted, true);
});

test('what a local program fetches for the app is ended too', () => {
  const g = createGuard({ dir: null });
  const h = g.begin('model_download', 'http://127.0.0.1:11434/api/pull', '', { via: 'https://registry.ollama.ai' });
  assert.strictEqual(h.signal.aborted, false);
  g.setLevel('home');
  assert.strictEqual(h.signal.aborted, true);
  h.fail(new Error('interrupted'));
  assert.strictEqual(g.list()[0].outcome, 'cut');
});

test('opening and a level that stays end nothing', () => {
  const g = createGuard({ dir: null });
  const h = g.begin('update_download', 'https://example.org/x');
  g.setLevel('connected');
  assert.strictEqual(h.signal.aborted, false);
  assert.deepStrictEqual(g.lastStopped(), []);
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
    const running = download('https://github.com/x', path.join(userData, 'part'), (done) => { got = done; }, 5, () => {}, h.signal);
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
  assert.match(read('engine.js'), /signal: dl\.signal/);
  assert.match(read('engine.js'), /signal: builds\[0\]\.signal/);
  assert.match(read('ollama-install.js'), /\}, announced\.signal\)\)/);
  assert.match(read('native-engine.js'), /\}, 5, onHop, dl\.signal\)/);
  assert.match(read('native-engine.js'), /readText\(url \+ '\.sha256', d, onHop, sum\.signal\)/);
});

test('an installation of a connection ends: its program is stopped', { skip: NOT_ON_MAC }, async () => {
  const g = createGuard({ dir: null });
  let killed = 0;
  const child = Object.assign(new EventEmitter(), { stdout: new PassThrough(), stderr: new PassThrough(), kill() { killed++; setImmediate(() => child.emit('close', null)); } });
  const running = connections.runStep({ command: 'uv', args: [], env: {}, host: 'https://pypi.org/simple/', purpose: 'x' }, { guard: g, spawnFn: () => child });
  g.setLevel('confidential');
  await within(2000, assert.rejects(running));
  assert.strictEqual(killed, 1);
  assert.deepStrictEqual(g.lastStopped(), ['connection_install']);
});

test('the answer of the switch names what the app and the engine ended, once', async () => {
  const g = createGuard({ dir: null });
  g.begin('update_download', 'https://example.org/x');
  g.begin('model_download', 'http://127.0.0.1:11434/api/pull', '', { via: 'https://registry.ollama.ai' });
  const r = await switchLevel({ guard: g, level: 'confidential', setEngine: async () => ({ ok: true, offline: true, level: 'confidential', stopped: ['cloud_llm', 'model_download'] }) });
  assert.deepStrictEqual(r.stopped, ['cloud_llm', 'model_download', 'update_download']);
});

test('tool servers: closing stops them, opening starts those that ran and only those', { skip: NOT_ON_MAC }, async () => {
  let offline = false;
  const FAKE = path.join(__dirname, '..', 'testdata', 'fake-mcp-server.js');
  const server = (id) => ({ id, name: id, transport: 'stdio', kind: 'manual', command: process.execPath, args: [FAKE], env: {}, enabledTools: [] });
  fs.writeFileSync(path.join(userData, 'mcp-servers.json'), JSON.stringify([server('one'), server('two'), server('three')]));
  const h = {};
  const realTimeout = global.setTimeout;
  global.setTimeout = (fn, ms, ...a) => (ms === 5000 ? 0 : realTimeout(fn, ms, ...a)); // not the start five seconds after the app's
  mcp.register({ handle: (n, fn) => { h[n] = fn; } }, { fromApp: () => true, offline: () => offline, auditFile: path.join(userData, 'audit.jsonl') });
  global.setTimeout = realTimeout;
  const running = () => mcp.view().filter((s) => s.running).map((s) => s.id);
  try {
    await mcp.start(server('one'));
    await mcp.start(server('two'));
    assert.deepStrictEqual(running(), ['one', 'two']);
    offline = true;
    mcp.stopEverything();
    assert.deepStrictEqual(running(), []);
    mcp.stopEverything(); // closed further (home -> confidential): what ran is not forgotten
    assert.deepStrictEqual(mcp.startAgain(), [], 'not while it is closed');
    offline = false;
    assert.deepStrictEqual(mcp.startAgain(), ['one', 'two']);
    await waitFor(() => running().length === 2);
    offline = true;
    mcp.stopEverything();
    await h['mcp:stop-all']({});
    offline = false;
    assert.deepStrictEqual(mcp.startAgain(), [], 'the user stopped them all meanwhile');
    // closed while a server starts: it does not stay
    const starting = mcp.start(server('three'));
    offline = true;
    mcp.stopEverything();
    await assert.rejects(starting, /fully offline/);
    assert.deepStrictEqual(running(), []);
    offline = false;
    assert.deepStrictEqual(mcp.startAgain(), ['three']);
    await waitFor(() => running().length === 1);
  } finally {
    mcp.stopAll();
  }
});

test('the browser window closes with the level, and the tool servers come back with it (main.js, webtask.js)', () => {
  const web = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  const fn = web.slice(web.indexOf('function stopForOffline()'), web.indexOf('module.exports'));
  assert.match(fn, /closeBackgroundWindow\(\);/);
  assert.match(fn, /win\.close\(\)/);
  assert.match(fn, /current\.abort\.abort\(\)/);
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /if \(r\.level === 'connected'\) mcp\.startAgain\(\)/);
});

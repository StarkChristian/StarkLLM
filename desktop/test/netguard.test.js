// Roadmap phase 3, "provable privacy": every connection of the desktop app goes through netguard.js, is recorded, and
// is refused while the app is fully offline. node --test test/  (no Electron needed: everything outside is a fake)
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
require('../testdata/no-electron');
const { createGuard, classify, OfflineError, hostOf, FEATURES } = require('../netguard');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-net-'));

test('destinations: this PC, the local network, the internet', () => {
  for (const h of ['localhost', '127.0.0.1', '[::1]', '127.5.5.5']) assert.strictEqual(classify(h), 'this_pc', h);
  for (const h of ['192.168.1.5', '10.0.0.2', '172.20.1.1', 'nas.local', 'printer.lan']) assert.strictEqual(classify(h), 'lan', h);
  for (const h of ['api.github.com', '93.184.216.34', 'ollama.com', '172.32.0.1']) assert.strictEqual(classify(h), 'internet', h);
  assert.strictEqual(hostOf('https://API.GitHub.com:443/repos/x?q=secret'), 'api.github.com');
});

test('a connection is recorded with host, purpose and size but never with a path or a query', () => {
  const g = createGuard({ dir: null });
  const h = g.begin('update_check', 'https://api.github.com/repos/StarkChristian/StarkLLM/releases/latest?token=abc', '', {});
  h.finish({ status: 200, bytesIn: 4321 });
  const [e] = g.list();
  assert.strictEqual(e.host, 'api.github.com');
  assert.strictEqual(e.feature, 'update_check');
  assert.strictEqual(e.bytes_in, 4321);
  assert.strictEqual(e.status, 200);
  assert.strictEqual(e.source, 'app');
  assert.ok(e.purpose && e.time);
  assert.ok(!JSON.stringify(e).includes('token') && !JSON.stringify(e).includes('StarkChristian'));
  assert.strictEqual(g.list().length, 1, 'the finished entry replaces the first line');
});

test('connections to this PC are counted, not listed', () => {
  const g = createGuard({ dir: null });
  g.begin('local_engine', 'http://127.0.0.1:8000/health').finish({});
  assert.deepStrictEqual(g.list(), []);
  assert.strictEqual(g.localCounts().local_engine, 1);
});

test('offline: everything but this PC is refused, and the attempt is listed as blocked', () => {
  const g = createGuard({ dir: null });
  g.setOffline(true);
  for (const f of Object.keys(FEATURES)) assert.throws(() => g.begin(f, 'https://example.org/x'), (e) => e instanceof OfflineError && e.code === 'STARKLLM_OFFLINE');
  assert.throws(() => g.begin('model_download', 'http://127.0.0.1:11434/api/pull', 'x', { via: 'https://registry.ollama.ai' }), OfflineError);
  assert.doesNotThrow(() => g.begin('local_engine', 'http://127.0.0.1:8000/health'));
  assert.doesNotThrow(() => g.begin('model_download', 'http://127.0.0.1:11434/api/tags'));
  assert.ok(g.list().every((e) => e.outcome === 'blocked'));
  assert.strictEqual(g.list().length, Object.keys(FEATURES).length + 1);
});

test('wrapFetch announces a request, counts the answer and refuses while offline', async () => {
  const g = createGuard({ dir: null });
  let calls = 0;
  const fake = async () => {
    calls++;
    return { status: 200, headers: { get: () => '77' } };
  };
  const f = g.wrapFetch(fake, 'update_check', 'x');
  await f('https://api.github.com/x');
  assert.strictEqual(g.list()[0].bytes_in, 77);
  g.setOffline(true);
  await assert.rejects(() => f('https://api.github.com/x'), OfflineError);
  assert.strictEqual(calls, 1, 'nothing was sent while offline');
});

test('a failed request is listed as an error', async () => {
  const g = createGuard({ dir: null });
  await assert.rejects(() => g.wrapFetch(async () => { throw new Error('ECONNRESET'); }, 'update_check')('https://a.example/'));
  assert.strictEqual(g.list()[0].outcome, 'error');
  assert.match(g.list()[0].error, /ECONNRESET/);
});

test('the switch and the log are kept in the profile folder and survive a restart', () => {
  const dir = tmp();
  const g = createGuard({ dir });
  g.begin('update_check', 'https://api.github.com/x').finish({ status: 200 });
  g.setOffline(true);
  assert.deepStrictEqual(JSON.parse(fs.readFileSync(path.join(dir, 'privacy.json'), 'utf8')), { offline: true, asked: false, level: 'offline' });
  const again = createGuard({ dir });
  assert.strictEqual(again.isOffline(), true);
  assert.strictEqual(again.list().length, 1);
  again.clear();
  assert.deepStrictEqual(createGuard({ dir }).list(), []);
});

test('the log is trimmed to the newest entries', () => {
  const dir = tmp();
  const g = createGuard({ dir, maxBytes: 3000, maxKeep: 5 });
  for (let i = 0; i < 40; i++) g.record({ feature: 'ui', host: `h${i}.example` });
  assert.ok(fs.statSync(path.join(dir, 'network-log.jsonl')).size < 6000);
  assert.strictEqual(g.list(1)[0].host, 'h39.example');
});

test('CSV export is a spreadsheet-safe table', () => {
  const g = createGuard({ dir: null });
  g.record({ feature: 'ui', host: '=evil.example', purpose: 'a, "quoted" purpose' });
  const csv = g.toCsv();
  assert.ok(csv.startsWith('time,source,feature,purpose,host'));
  assert.ok(csv.includes("'=evil.example") && csv.includes('"a, ""quoted"" purpose"'));
});

// ---- the window: webRequest hook ----
function fakeSession() {
  const h = {};
  return {
    h,
    webRequest: {
      onBeforeRequest: (_f, cb) => { h.before = cb; },
      onCompleted: (_f, cb) => { h.done = cb; },
      onErrorOccurred: (_f, cb) => { h.err = cb; }
    }
  };
}
const ask = (s, url, id = 1) => new Promise((resolve) => s.h.before({ url, id, method: 'GET' }, resolve));

test('the window: requests to this PC pass, others are recorded, and offline they are cancelled', async () => {
  const g = createGuard({ dir: null });
  const s = fakeSession();
  g.attachSession(s);
  assert.deepStrictEqual(await ask(s, 'http://localhost:5173/index.html'), {});
  assert.deepStrictEqual(await ask(s, 'https://cdn.example.net/lib.js?x=1', 7), {});
  s.h.done({ id: 7, statusCode: 200, responseHeaders: { 'Content-Length': ['900'] } });
  const [e] = g.list();
  assert.deepStrictEqual([e.host, e.feature, e.status, e.bytes_in], ['cdn.example.net', 'ui', 200, 900]);
  g.setOffline(true);
  assert.deepStrictEqual(await ask(s, 'https://cdn.example.net/lib.js', 8), { cancel: true });
  assert.deepStrictEqual(await ask(s, 'wss://evil.example/socket', 9), { cancel: true });
  assert.deepStrictEqual(await ask(s, 'http://127.0.0.1:8000/api/v1/x', 10), {});
  assert.strictEqual(g.list().filter((x) => x.outcome === 'blocked').length, 2);
});

test('a main-process request announced with wrapFetch is listed once, not again by the window session hook', async () => {
  const g = createGuard({ dir: null });
  const s = fakeSession();
  g.attachSession(s);
  const url = 'https://api.github.com/repos/StarkChristian/StarkLLM/releases/latest';
  const fetchFn = async (u) => {
    assert.deepStrictEqual(await ask(s, u, 40), {});   // net.fetch goes through the default session
    return { status: 200, headers: { get: () => '10' } };
  };
  await g.wrapFetch(fetchFn, 'update_check', 'Check')(url);
  assert.deepStrictEqual(g.list().map((e) => e.feature), ['update_check']);
  // after the announced request, the same address from the window is recorded again
  assert.deepStrictEqual(await ask(s, url, 41), {});
  assert.strictEqual(g.list().length, 2);
});

test('the StarkLLM browser window (web tasks): its own feature, no way to this PC or the home network', async () => {
  const g = createGuard({ dir: null });
  const s = fakeSession();
  g.attachSession(s, { feature: 'web_task', blockLocal: true });
  // a web page must not reach the engine, Ollama or a router
  for (const [k, url] of ['http://127.0.0.1:8000/api/v1/documents', 'http://localhost:11434/api/tags', 'http://192.168.0.1/admin', 'http://[::1]:8000/', 'http://router.local/'].entries()) {
    assert.deepStrictEqual(await ask(s, url, 20 + k), { cancel: true }, url);
  }
  assert.deepStrictEqual(await ask(s, 'https://www.wikipedia.org/', 30), {});
  const entries = g.list();
  assert.ok(entries.every((e) => e.feature === 'web_task'));
  // requests to this PC are only counted (no log line per request); the home network ones are listed
  assert.deepStrictEqual(entries.filter((e) => e.outcome === 'blocked').map((e) => e.host).sort(), ['192.168.0.1', 'router.local']);
  g.setOffline(true);
  assert.deepStrictEqual(await ask(s, 'https://www.wikipedia.org/', 31), { cancel: true });
});

// ---- the exit test: with the switch on, the real modules send nothing ----
test('offline: the update check, the Ollama installer and the engine download send nothing', async () => {
  const netguard = require('../netguard');
  const real = netguard.getShared();
  real.setOffline(true);
  const sent = [];
  const realFetch = global.fetch;
  global.fetch = async (...a) => { sent.push(a[0]); throw new Error('network used'); };
  try {
    // update check (tray menu or start): no fetch, no dialog about an error
    const { createUpdater } = require('../updates');
    const fakeNet = { fetch: async (...a) => { sent.push(a[0]); throw new Error('network used'); } };
    const dialog = { showMessageBox: async () => ({ response: 0 }) };
    const u = createUpdater({ app: { getVersion: () => '2.0.15', getPath: () => tmp(), isPackaged: false }, dialog, shell: {}, net: fakeNet, getWindow: () => null, guard: real });
    assert.deepStrictEqual(await u.check({ manual: false }), { error: 'offline', stage: 'check' });
    assert.deepStrictEqual(await u.check({ manual: true }), { error: 'offline', stage: 'check' });
    await u.onStart();
    // Ollama installer
    const { installOllama } = require('../ollama-install');
    let downloaded = 0;
    await assert.rejects(() => installOllama({ deps: { guard: real, download: async () => { downloaded++; return { bytes: 1 }; } } }), OfflineError);
    assert.strictEqual(downloaded, 0);
    // layer sizes of the engine images
    const { imageLayerSizes } = require('../engine');
    const sizes = await imageLayerSizes('ghcr.io/starkchristian/starkllm-backend:2.0.15');
    assert.strictEqual(sizes.size, 0);
    assert.deepStrictEqual(sent, [], 'nothing was sent');
    assert.ok(real.list().length >= 2 && real.list().every((e) => e.outcome === 'blocked'));
  } finally {
    global.fetch = realFetch;
    real.setOffline(false);
    real.clear();
  }
});

// ---- no code opens a connection by itself ----
const DESKTOP = path.join(__dirname, '..');
const sources = fs.readdirSync(DESKTOP).filter((f) => f.endsWith('.js') && f !== 'netguard.js')
  .map((f) => [f, fs.readFileSync(path.join(DESKTOP, f), 'utf8').split('\n').filter((l) => !l.trim().startsWith('//')).join('\n')]);

// What may talk to the network, and the proof it goes through the network layer. A new file or a new way of
// connecting fails this test until it is announced to netguard (and listed in docs/privacy-network.md).
const NETWORK_USERS = {
  'updates.js': /guard\.wrapFetch\(.*net\.fetch|guard\.wrapFetch/s,
  'ollama-install.js': /guard\.begin\(/,
  'engine.js': /getShared\(\)\.wrapFetch|guard\.begin\(/,
  'native-engine.js': /guard\.begin\('engine_download'/,
  'main.js': /guard\.wrapFetch/,
  // web tasks: the local AI model through the network layer; the window's requests through attachSession
  'webtask.js': /getShared\(\)\.wrapFetch\(fetch, 'web_task'/,
  // the icon of a site: its fetch is the text of a script that runs in the visited page, so it is a request of that tab,
  // seen and refused by attachSession like all of them; the page's own origin only
  'webtask-icons.js': /executeJavaScriptInIsolatedWorld\(WORLD, \[\{ code: iconScript\(url\) \}\]/,
  // tool servers on this PC only (mcp-client.js refuses other addresses)
  'mcp.js': /getShared\(\)\.wrapFetch\(base, 'mcp'/,
  'mcp-client.js': /localUrl\(url\)/,
  // Obsidian's own certificate, pinned (docs/connections.md): only addresses on this PC; called through mcp.js's wrapFetch
  'pinned-https.js': /const href = localUrl\(url\)/,
  // does a program accept connections at the engine's port: this PC only, nothing is sent
  'native-start.js': /net\.connect\(\{ host: '127\.0\.0\.1', port \}\)/,
  // incoming only (Settings > Phone); its calls to the engine stay on 127.0.0.1
  'phonelink.js': /guard\.inbound\('phone_link'/,
  // incoming only: listeners on the home addresses hand every connection to phonelink.js's server, which checks it
  'home-listen.js': /t\.server\.emit\('connection', raw\)/,
  // phones away from home: the relay connection is recorded and refused while offline; its local side is 127.0.0.1
  'phone-relay.js': /guard\.record\(\{ feature: 'phone_relay'/,
  // phones away from home, directly: recorded and refused while offline; only paired phones with a valid key get in
  'phone-direct.js': /guard\.record\(\{ feature: 'phone_direct'/,
  // the UDP way of phone-direct.js (IPv4 through NAT): used only by phone-direct.js, which refuses it while offline;
  // every request to the STUN server goes through the record() it is given there (guard.record, feature phone_direct)
  'udp-direct.js': /record\(\{ host: server\.host, port: server\.port \}\)/,
  // the port on the home router: only the router of the home network, every request recorded
  'port-map.js': /guard\.record\(\{ feature: 'port_mapping'/
};

test('code that connects to the internet announces itself to the network layer', () => {
  const patterns = [
    [/require\((['"])https\1\)/, 'https module'],
    [/\bnet\.(fetch|request)\s*\(/, 'electron net'],
    [/(^|[^\w.])fetch\s*\(/, 'global fetch'],
    [/require\((['"])electron-updater\1\)/, 'electron-updater'],
    [/\b(autoUpdater|updater)\.(checkForUpdates|downloadUpdate)\s*\(/, 'update download'],
    [/require\((['"])(net|tls|dgram|dns|http2|node-fetch|axios|got|undici|ws)\1\)/, 'other network module'],
    [/\bnew\s+WebSocket\b|\bXMLHttpRequest\b/, 'socket / XHR']
  ];
  const problems = [];
  for (const [file, text] of sources) {
    for (const [re, label] of patterns) {
      if (!re.test(text)) continue;
      const proof = NETWORK_USERS[file];
      if (!proof || !proof.test(text)) problems.push(`${file}: ${label} without the network layer`);
    }
  }
  assert.deepStrictEqual(problems, []);
});

test('every web address in the code is one that docs/privacy-network.md knows', () => {
  const known = new Set(['127.0.0.1', 'localhost', 'api.github.com', 'github.com', 'ollama.com', 'ghcr.io', 'www.docker.com', 'www.starkllm.com',
    'registry.ollama.ai', 'registry-1.docker.io', 'pypi.org', 'deb.debian.org', 'starkllm.com', 'duckduckgo.com',
    'registry.npmjs.org',
    // the models of a connection, fetched by its setup (D15b: Docling)
    'huggingface.co',
    // XML namespaces of SOAP in the router requests (port-map.js): names, never contacted
    'schemas.xmlsoap.org',
    // the reserved example domain in the example calls of n8n-simple.js (texts for the model): never contacted
    'example.org',
    // the known news feeds of n8n-news.js: written into a workflow, fetched by the user's own n8n, never by StarkLLM
    'www.tagesschau.de', 'www.spiegel.de', 'newsfeed.zeit.de', 'www.faz.net', 'www.heise.de', 'rss.dw.com', 'feeds.bbci.co.uk', 'rss.nytimes.com', 'www.theguardian.com', 'feeds.npr.org', 'www.aljazeera.com', 'www.lemonde.fr', 'www.france24.com', 'feeds.elpais.com', 'www.ansa.it', 'www.repubblica.it', 'www.ntv.com.tr', 'www3.nhk.or.jp']);
  const doc = fs.readFileSync(path.join(DESKTOP, '..', 'docs', 'privacy-network.md'), 'utf8');
  const unknown = [];
  for (const [file, text] of sources) {
    for (const m of text.matchAll(/https?:\/\/([a-z0-9.-]+)/gi)) {
      const host = m[1].toLowerCase().replace(/\.$/, '');
      if (!known.has(host)) unknown.push(`${file}: ${host}`);
    }
  }
  assert.deepStrictEqual(unknown, [], 'a new host in the desktop code: add it to docs/privacy-network.md and to this list');
  for (const h of known) if (h !== 'localhost' && h !== '127.0.0.1') assert.ok(doc.includes(h), `${h} is missing from docs/privacy-network.md`);
});

test('local probes of the app stay on this PC', () => {
  for (const f of ['engine.js', 'diagnostics.js', 'main.js']) {
    const text = fs.readFileSync(path.join(DESKTOP, f), 'utf8');
    for (const m of text.matchAll(/(OLLAMA_URL|API_URL|HEALTH_URL)\s*=\s*([^;\n]+)/g)) {
      assert.ok(/127\.0\.0\.1|localhost/.test(m[2]), `${f}: ${m[0]}`);
    }
  }
});

test('a state that cannot be read means offline; none at all is the first start; it is written in one step', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'guard-state-'));
  const file = path.join(dir, 'privacy.json');
  assert.equal(createGuard({ dir }).isOffline(), false, 'first start');
  for (const text of ['', '{', '{"offline":tr', '[]', 'null', '{}', '\0\0\0', '{"offline":"yes"}']) {
    fs.writeFileSync(file, text);
    const g = createGuard({ dir });
    assert.deepEqual([g.isOffline(), g.hasAsked()], [true, true], JSON.stringify(text));
    g.setOffline(false);
    assert.equal(createGuard({ dir }).isOffline(), false, 'the user turned it off');
  }
  const g = createGuard({ dir });
  g.setOffline(true);
  assert.deepEqual(fs.readdirSync(dir).filter((f) => f.includes('privacy')), ['privacy.json']);
  g.setOffline(false);
  // the disk is full: on for this run, and on at the next start
  const real = fs.writeFileSync;
  fs.writeFileSync = (f, ...a) => { if (typeof f === 'number') throw Object.assign(new Error('ENOSPC'), { code: 'ENOSPC' }); return real(f, ...a); };
  try { assert.equal(g.setOffline(true), true); } finally { fs.writeFileSync = real; }
  assert.equal(createGuard({ dir }).isOffline(), true);
  fs.rmSync(dir, { recursive: true, force: true });
});

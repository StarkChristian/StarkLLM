// The checklist of the first steps with n8n (n8n-setup.js, n8n.js setupState/setupOpen; owner, 19 Dec 2026: a beginner
// got lost between n8n's pages and two pages of Settings). Against the stand-in for n8n. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');
const steps = require('../n8n-setup');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-setup-'));
const opened = [];
const allowedOrigins = new Set();
const added = [];
let offline = false;
let webTasks = true; // off on macOS, where the browser of StarkLLM has no web tasks: the same tests must pass there
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') {
    return {
      app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, getLocale: () => 'en', on() {} }, ipcMain: { handle() {} },
      shell: { openPath: async () => '', openExternal: async (url) => { opened.push(url); } },
    };
  }
  // the list of local tools is only read: any other use of webtask.js would show here
  if (name === './webtask') return new Proxy({ localFor: (u) => { const o = new URL(u).origin; return allowedOrigins.has(o) ? o : ''; } }, { get: (o, k) => { if (k !== 'localFor') added.push(String(k)); return o[k]; } });
  if (name === './platform-features') return { ...load.call(this, name, ...rest), featureOn: () => webTasks };
  return load.call(this, name, ...rest);
};
const n8n = require('../n8n');
const h = {};
const logs = [];
const kept = {};
const store = { get: async (k) => kept[k] || null, set: async (k, v) => { kept[k] = v; }, remove: async (k) => { delete kept[k]; } };
const realTimeout = global.setTimeout;
global.setTimeout = (fn, ms, ...a) => (ms === 6000 ? 0 : realTimeout(fn, ms, ...a));
n8n.register({ handle: (k, fn) => { h[k] = fn; } }, { fromApp: () => true, offline: () => offline, log: (l) => logs.push(l), ports: () => [8000], secretStore: () => store });
global.setTimeout = realTimeout;
const ipc = (name, ...args) => h[name]({ sender: {} }, ...args);

let fake;
let base;
test.before(async () => { fake = createFakeN8n({ token: 'static-SECRET' }); base = await fake.listen(); });
test.after(async () => { Module._load = load; await fake.close(); fs.rmSync(userData, { recursive: true, force: true }); });

test('each step is seen as n8n has it: no account, MCP off, MCP on, connected, the address allowed', async () => {
  const look = () => ipc('n8n:setup', { url: base });
  fake.faults.noAccount = true;
  fake.faults.mcpOff = true;
  assert.deepStrictEqual(await look(), { origin: base, allowedAs: '', found: 'n8n', pasted: false, running: true, account: false, mcp: false, connected: false, local: 'no' });
  fake.faults.noAccount = false;
  assert.deepStrictEqual(await look(), { origin: base, allowedAs: '', found: 'n8n', pasted: false, running: true, account: true, mcp: false, connected: false, local: 'no' });
  fake.faults.mcpOff = false;
  assert.deepStrictEqual(await look(), { origin: base, allowedAs: '', found: 'n8n', pasted: false, running: true, account: true, mcp: true, connected: false, local: 'no' });
  assert.strictEqual((await ipc('n8n:save', { url: base, token: 'static-SECRET' })).connected, true);
  assert.strictEqual((await look()).connected, true);
  assert.strictEqual((await look()).local, 'no');
  allowedOrigins.add(base);
  assert.strictEqual((await look()).local, 'yes');
  assert.deepStrictEqual(added, [], 'the list of local tools is only read');
  // another address in the field is not the connected one
  const other = createFakeN8n({ token: 'x' });
  const url = await other.listen();
  try { assert.strictEqual((await ipc('n8n:setup', { url })).connected, false); } finally { await other.close(); }
});

test('looking sends no token, also while one is saved', async () => {
  const before = fake.auth.length;
  await ipc('n8n:setup', { url: base });
  const sent = fake.auth.slice(before);
  assert.ok(sent.length >= 2);
  assert.ok(sent.every((a) => a === ''), JSON.stringify(sent.map(Boolean)));
});

test('an n8n that does not answer, is starting, or does not say: nothing is claimed', async () => {
  const closed = createFakeN8n({});
  const url = await closed.listen();
  await closed.close();
  const r = await ipc('n8n:setup', { url });
  assert.deepStrictEqual([r.found, r.running, r.account, r.mcp, r.connected], ['none', false, null, null, false]);
  const answers = (settings, head) => async (u, o) => { const a = o.method === 'HEAD' ? head : settings; return { status: a[0], ok: a[0] < 300, text: async () => a[1] || '' }; };
  const at = { base: 'http://127.0.0.1:1', endpoint: 'http://127.0.0.1:1/mcp-server/http' };
  assert.deepStrictEqual(await steps.look({ ...at, fetchFn: answers([503], [503]) }), { found: 'starting', running: false, account: null, mcp: null });
  assert.deepStrictEqual(await steps.look({ ...at, fetchFn: answers([200, '<html>'], [405]) }), { found: 'other', running: false, account: null, mcp: null }, 'a web page of something else');
  assert.deepStrictEqual(await steps.look({ ...at, fetchFn: answers([404], [401]) }), { found: 'unknown', running: true, account: null, mcp: true });
  const found = async (...a) => (await steps.look({ ...at, fetchFn: answers(...a) })).found;
  assert.strictEqual(await found([401], [404]), 'unknown', 'a sign-in of its own in front');
  assert.strictEqual(await found([200, '{"status":"ok"}'], [404]), 'unknown', 'only its health answers as n8n');
  assert.strictEqual(await found([200, '{"data":{"settingsMode":"public"}}'], [404]), 'n8n');
  assert.strictEqual(await found([200, 'null'], [404]), 'other');
});

test('only the two pages of this n8n open; a wrong or foreign address and fully offline open and ask nothing', async () => {
  assert.deepStrictEqual(await ipc('n8n:setup-open', 'account', { url: base }), { ok: true });
  assert.deepStrictEqual(await ipc('n8n:setup-open', 'mcp', { url: base }), { ok: true });
  assert.deepStrictEqual(opened, [`${base}/setup`, `${base}/settings/mcp`]);
  for (const step of ['', 'signin', 'local', 'constructor', '//evil.example']) assert.strictEqual((await ipc('n8n:setup-open', step, { url: base })).error, 'invalid', step);
  for (const url of ['https://evil.example', 'file:///C:/x', 'http://127.0.0.1:8000']) {
    assert.ok((await ipc('n8n:setup', { url })).error, url);
    assert.ok((await ipc('n8n:setup-open', 'mcp', { url })).error, url);
  }
  offline = true;
  const before = fake.auth.length;
  assert.strictEqual((await ipc('n8n:setup', { url: base })).error, 'offline');
  assert.strictEqual((await ipc('n8n:setup-open', 'mcp', { url: base })).error, 'offline');
  offline = false;
  assert.strictEqual(fake.auth.length, before);
  assert.strictEqual(opened.length, 2);
});

test('the step for the local address is only for an n8n on this PC, and n8n.js never writes the list', async () => {
  const r = await ipc('n8n:setup', { url: 'http://localhost:1' });
  assert.strictEqual(r.local, 'no');
  webTasks = false;
  try { assert.strictEqual((await ipc('n8n:setup', { url: 'http://localhost:1' })).local, '', 'no web tasks here: the step is not offered'); } finally { webTasks = true; }
  const src = fs.readFileSync(path.join(__dirname, '..', 'n8n.js'), 'utf8');
  assert.match(src, /addr\.zone !== 'this_pc' \|\| [^\n]* \? '' :/);
  assert.doesNotMatch(src, /local-origin|writeLocalList|addLocalTool/);
});

// real case, 19 Dec 2026: n8n answered at the address, the panel said "n8n does not answer at this address"
const errors = require('../n8n-errors');

test('a pasted text that cannot be a token is refused before it is saved, and is in no answer and no log', async () => {
  const saved = kept[n8n.SECRET_KEY];
  for (const bad of ['SECRET-a\nSECRET-b', 'SECRET a', 'SECRET\u2026', '\u200bSECRET', '"SECRET"', 'SECR\u0001ET', 'S\u00c9CRET', 'SECRET'.repeat(1000)]) {
    const r = await ipc('n8n:save', { url: base, token: bad });
    assert.strictEqual(r.error, 'bad-token', JSON.stringify(bad.slice(0, 20)));
    assert.ok(!JSON.stringify(r).includes('SECR'));
  }
  assert.strictEqual(kept[n8n.SECRET_KEY], saved, 'the saved token stays');
  // spaces and line breaks around it are only the copy
  assert.strictEqual((await ipc('n8n:save', { url: base, token: '  static-SECRET\r\n' })).connected, true);
  assert.strictEqual(kept[n8n.SECRET_KEY], 'static-SECRET');
  // one saved by an older version: nothing is sent, and it is not "n8n does not answer"
  kept[n8n.SECRET_KEY] = 'OLD-SECRET\u2026';
  const before = fake.auth.length;
  assert.strictEqual((await ipc('n8n:connect')).error, 'bad-token');
  assert.strictEqual(fake.auth.length, before);
  kept[n8n.SECRET_KEY] = 'static-SECRET';
  assert.strictEqual((await ipc('n8n:connect')).connected, true);
  assert.doesNotMatch(logs.join('\n'), /SECR/);
});

test('"unreachable" only when nothing answers; the rest is "unexpected", with the class of the error in the log', async () => {
  const net = (code) => Object.assign(new TypeError('fetch failed'), { cause: Object.assign(new Error('x'), { code }) });
  for (const c of ['ECONNREFUSED', 'ECONNRESET', 'ETIMEDOUT', 'ENOTFOUND', 'EHOSTUNREACH', 'UND_ERR_CONNECT_TIMEOUT']) assert.strictEqual(n8n.errorCode(net(c)), 'unreachable', c);
  const both = Object.assign(new TypeError('fetch failed'), { cause: new AggregateError([Object.assign(new Error(''), { code: 'ECONNREFUSED' })]) });
  assert.strictEqual(n8n.errorCode(both), 'unreachable');
  assert.strictEqual(n8n.errorCode(new DOMException('aborted', 'AbortError')), 'unreachable');
  assert.strictEqual(n8n.errorCode(new DOMException('late', 'TimeoutError')), 'unreachable');
  for (const e of [new TypeError('Headers.append: "Bearer SECRET" is an invalid header value.'), new SyntaxError('Unexpected token <'), net('CERT_HAS_EXPIRED'), new Error('no answer'), null]) assert.strictEqual(n8n.errorCode(e), 'unexpected', String(e));
  assert.strictEqual(n8n.errorCode(Object.assign(new Error('node failed: ECONNREFUSED'), { answered: true })), 'n8n-error', 'an error n8n itself reports');
  assert.strictEqual(errors.errorName(new TypeError('"Bearer SECRET"')), 'TypeError');
  assert.strictEqual(errors.errorName(net('ECONNREFUSED')), 'TypeError ECONNREFUSED');
  // a server that answers with something else than MCP
  const http = require('http');
  const odd = http.createServer((q, r) => { r.writeHead(200, { 'Content-Type': 'application/json' }); r.end('<html>'); });
  await new Promise((ok) => odd.listen(0, '127.0.0.1', ok));
  try {
    const r = await ipc('n8n:save', { url: `http://127.0.0.1:${odd.address().port}`, token: 'static-SECRET' });
    assert.strictEqual(r.error, 'unexpected');
    assert.ok(logs.some((l) => /n8n did not connect: unexpected \(SyntaxError\)/.test(l)), logs.slice(-2).join());
    assert.deepStrictEqual(await ipc('n8n:open-page', 'unexpected'), { page: '', why: 'unexpected' });
  } finally { odd.close(); odd.closeAllConnections(); }
  assert.strictEqual((await ipc('n8n:save', { url: base })).connected, true);
  assert.doesNotMatch(logs.join('\n'), /SECRET/);
});

test('the MCP client refuses a header with a forbidden character itself, without repeating the value', async () => {
  const { HttpConnection } = require('../mcp-client');
  let sent = 0;
  const c = new HttpConnection({ url: 'http://127.0.0.1:5678/x', headers: { Authorization: 'Bearer SECRET\u2026' }, fetchFn: async () => { sent++; } });
  await assert.rejects(c.request('initialize', {}), (e) => e instanceof TypeError && /Authorization/.test(e.message) && !/SECRET/.test(e.message));
  assert.strictEqual(sent, 0);
});

test('allowed under the other name of this PC (localhost, 127.0.0.1): it is offered, never added or changed by itself', async () => {
  const both = createFakeN8n({ token: 'x' });
  const url = await both.listen();
  const other = url.replace('127.0.0.1', 'localhost');
  try {
    assert.strictEqual((await ipc('n8n:setup', { url })).allowedAs, '');
    allowedOrigins.add(other);
    const r = await ipc('n8n:setup', { url });
    assert.deepStrictEqual([r.local, r.allowedAs], ['no', other]);
    assert.strictEqual((await ipc('n8n:get')).url, base, 'the saved address stays');
    const there = await ipc('n8n:setup', { url: other });
    assert.deepStrictEqual([there.local, there.allowedAs], ['yes', '']);
    // another port is another tool
    allowedOrigins.delete(other);
    allowedOrigins.add('http://localhost:1');
    assert.strictEqual((await ipc('n8n:setup', { url })).allowedAs, '');
    assert.deepStrictEqual(added, []);
  } finally { await both.close(); }
  assert.deepStrictEqual(steps.otherNames('http://192.168.0.5:5678'), []);
});

test('n8n names another port for itself (Docker): both addresses come back, the rule stays, nothing is saved', async () => {
  const oauthOpts = {};
  const f = createFakeN8n({ oauth: oauthOpts });
  const url = await f.listen();
  oauthOpts.issuer = 'http://localhost:5678';
  const openedBefore = opened.length;
  try {
    const want = { named: 'http://localhost:5678', address: url };
    const d = await ipc('n8n:discover', { url });
    assert.deepStrictEqual(d, { oauth: false, reason: 'oauth-other-origin', ...want });
    const r = await ipc('n8n:signin', { url });
    assert.deepStrictEqual({ error: r.error, named: r.named, address: r.address }, { error: 'oauth-other-origin', ...want });
    assert.strictEqual(opened.length, openedBefore, 'no page opened');
    assert.ok(!f.oauth.requests.some((q) => /register|authorize|token/.test(q.path)), 'nothing sent to the other address or registered');
    assert.strictEqual((await ipc('n8n:get')).url, base);
    oauthOpts.issuer = 'javascript:alert(1)';
    assert.strictEqual((await ipc('n8n:discover', { url })).named, '', 'only a web address is shown');
  } finally { await f.close(); }
});

// "n8n does not answer" with a valid token (19 Dec 2026): every step after the login, as a server may answer it
test('after the login: an answer in a stream that stays open connects at once; an odd answer is never "unreachable"', async () => {
  const http = require('http');
  const sse = (m) => `event: message\r\ndata: ${JSON.stringify(m)}\r\n\r\n`;
  const results = { initialize: { protocolVersion: '2025-06-18', capabilities: {}, serverInfo: { name: 'n8n MCP Server', version: '1' } }, 'tools/list': { tools: [{ name: 'search_workflows', description: 'x', inputSchema: { type: 'object' } }] } };
  let how = {};
  const server = http.createServer((q, res) => {
    let body = '';
    q.on('data', (b) => { body += b; });
    q.on('end', () => {
      const m = JSON.parse(body);
      if (m.id === undefined) { res.writeHead(202); res.end(); return; }
      const way = how[m.method] || 'open';
      const answer = { jsonrpc: '2.0', id: m.id, result: results[m.method] };
      if (way === 'cut') { res.destroy(); return; }
      if (way === 'http500') { res.writeHead(500); res.end('{}'); return; }
      if (way === 'rpc') { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ jsonrpc: '2.0', id: m.id, error: { code: -32603, message: 'Internal server error' } })); return; }
      if (way === 'html') { res.writeHead(200, { 'Content-Type': 'text/html' }); res.end('<html>'); return; }
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      if (way === 'none') { res.end(': nothing\n\n'); return; }
      // first a notification, then the answer in two pieces, then the stream stays open with keep-alive lines
      const text = sse({ jsonrpc: '2.0', method: 'notifications/message', params: {} }) + sse(answer);
      res.write(text.slice(0, -30));
      setTimeout(() => { res.write(text.slice(-30)); const k = setInterval(() => res.write(': keepalive\n\n'), 50); res.on('close', () => clearInterval(k)); }, 20);
    });
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const url = `http://127.0.0.1:${server.address().port}`;
  const { HttpConnection, connect } = require('../mcp-client');
  const run = async () => { try { return (await connect(new HttpConnection({ url }))).raw.length; } catch (e) { return n8n.errorCode(e); } };
  try {
    const t0 = Date.now();
    assert.strictEqual(await run(), 1);
    assert.ok(Date.now() - t0 < 5000, 'not waiting for the end of the stream');
    for (const step of ['initialize', 'tools/list']) {
      for (const [way, code] of [['http500', 'n8n-error'], ['rpc', 'n8n-error'], ['html', 'unexpected'], ['none', 'unexpected'], ['cut', 'unreachable']]) {
        how = { [step]: way };
        assert.strictEqual(await run(), code, `${step} ${way}`);
      }
    }
  } finally { server.close(); server.closeAllConnections(); }
});

test('"Look for n8n on this PC": only the usual ports of this PC, through the network layer, without a token; only n8n is named', async () => {
  assert.deepStrictEqual(steps.USUAL, ['http://localhost:5678', 'http://localhost:5679', 'http://localhost:5680']);
  const real = global.fetch;
  const asked = [];
  // 5678: something else, 5679: n8n (the owner's case), 5680: nothing
  global.fetch = async (u, o) => {
    asked.push([String(u), JSON.stringify(o.headers)]);
    const x = new URL(String(u));
    if (x.port === '5680') throw Object.assign(new TypeError('fetch failed'), { cause: Object.assign(new Error(''), { code: 'ECONNREFUSED' }) });
    if (x.port === '5679' && x.pathname === '/rest/settings') return new Response('{"data":{"userManagement":{"showSetupOnFirstLoad":false}}}');
    return new Response('<html>', { status: 200 });
  };
  try {
    const before = JSON.stringify(await ipc('n8n:get'));
    assert.deepStrictEqual(await ipc('n8n:find', { url: 'http://192.168.0.5:5678', ports: [1] }), { found: ['http://localhost:5679'] });
    assert.ok(asked.length > 3 && asked.every(([u]) => /^http:\/\/localhost:56(78|79|80)\//.test(u)), JSON.stringify(asked));
    assert.ok(asked.every(([, head]) => !/authorization/i.test(head)));
    assert.strictEqual(JSON.stringify(await ipc('n8n:get')), before, 'nothing is saved');
    asked.length = 0;
    offline = true;
    assert.deepStrictEqual(await ipc('n8n:find'), { error: 'offline' });
    assert.strictEqual(asked.length, 0);
  } finally { offline = false; global.fetch = real; }
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'n8n.js'), 'utf8'), /async function findHere\(\) \{[\s\S]{0,500}fetchFn: netFetch\(addr\)/);
});

test('the JSON copied from n8n, pasted as the address, is checked at the address it names', async () => {
  const json = JSON.stringify({ mcpServers: { n8n: { url: `${base}/mcp-server/http`, headers: { Authorization: 'Bearer static-SECRET' } } } });
  const before = fake.auth.length;
  const r = await ipc('n8n:setup', { url: json });
  assert.deepStrictEqual([r.origin, r.found, r.pasted], [base, 'n8n', true]);
  assert.ok(fake.auth.slice(before).every((a) => a === ''), 'looking sends no token');
  assert.strictEqual((await ipc('n8n:setup', { url: '{"x":1}' })).error, 'bad-json');
});

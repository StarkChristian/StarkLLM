// The sign-in with n8n (OAuth with PKCE, #577): n8n-oauth.js on its own, then the whole path through n8n.js and mcp.js
// against the stand-in for n8n (testdata/fake-n8n-mcp.js, { oauth: true }), including a restart of n8n. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');
const oauth = require('../n8n-oauth');
const core = require('../n8n-core');

const b64url = (buf) => buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

// the user's browser, played: open n8n's authorize page, follow n8n's redirect back to StarkLLM's loopback address
const opened = [];
async function browser(url) {
  opened.push(url);
  const r = await fetch(url, { redirect: 'manual' });
  const back = r.headers.get('location');
  if (!back) return; // n8n showed an error page: the user sees it, nothing comes back
  await fetch(back);
}

let fake;
let base;
const addrOf = (b) => core.checkAddress(b, { ownPorts: [8000] });
test.before(async () => { fake = createFakeN8n({ oauth: true }); base = await fake.listen(); });
test.after(async () => { await fake.close(); });

test('PKCE: S256 of a random verifier of 64 characters', () => {
  const p = oauth.pkce();
  assert.strictEqual(p.method, 'S256');
  assert.match(p.verifier, /^[A-Za-z0-9_-]{64}$/);
  assert.strictEqual(p.challenge, b64url(crypto.createHash('sha256').update(p.verifier).digest()));
  assert.notStrictEqual(oauth.pkce().verifier, p.verifier);
});

test('discovery: n8n\'s endpoints, only the workflow and execution scopes', async () => {
  const a = addrOf(base);
  const m = await oauth.discover({ base: a.base, endpoint: a.endpoint, fetchFn: fetch });
  assert.strictEqual(m.authorize, `${base}/mcp-oauth/authorize`);
  assert.strictEqual(m.token, `${base}/mcp-oauth/token`);
  assert.strictEqual(m.revoke, `${base}/mcp-oauth/revoke`);
  assert.strictEqual(m.resource, `${base}/mcp-server/http`);
  assert.strictEqual(m.scope, 'workflow:read workflow:write workflow:execute execution:read', 'no credential or data table scope');
  assert.strictEqual(m.issParameter, true);
});

test('discovery refuses an endpoint on another host, an n8n without S256, and an n8n without OAuth', async () => {
  const a = addrOf(base);
  fake.oauthFaults.foreignToken = true;
  await assert.rejects(oauth.discover({ base: a.base, endpoint: a.endpoint, fetchFn: fetch }), { code: 'oauth-foreign' });
  fake.oauthFaults.foreignToken = false;
  fake.oauthFaults.noS256 = true;
  await assert.rejects(oauth.discover({ base: a.base, endpoint: a.endpoint, fetchFn: fetch }), { code: 'oauth-unsupported' });
  fake.oauthFaults.noS256 = false;
  const plain = createFakeN8n();
  const pb = await plain.listen();
  try {
    const p = addrOf(pb);
    await assert.rejects(oauth.discover({ base: p.base, endpoint: p.endpoint, fetchFn: fetch }), { code: 'oauth-unsupported' });
  } finally {
    await plain.close();
  }
  assert.strictEqual(oauth.onOrigin('http://127.0.0.1:1/x', 'http://127.0.0.1:2'), null);
  assert.strictEqual(oauth.onOrigin('http://u:p@127.0.0.1:2/x', 'http://127.0.0.1:2'), null);
});

test('the loopback listener: 127.0.0.1 only, one path, only the right state, then once', async () => {
  const l = await oauth.listenLoopback({});
  assert.match(l.redirectUri, /^http:\/\/127\.0\.0\.1:\d+\/n8n-callback$/);
  const answer = l.wait('the-state', 5000);
  assert.strictEqual((await fetch(l.redirectUri.replace('/n8n-callback', '/other?state=the-state&code=x'))).status, 404);
  assert.strictEqual((await fetch(`${l.redirectUri}?state=wrong&code=stolen`)).status, 400, 'another page cannot finish the sign-in');
  const ok = await fetch(`${l.redirectUri}?state=the-state&code=c1&iss=x`);
  assert.strictEqual(ok.status, 200);
  assert.match(ok.headers.get('content-security-policy'), /default-src 'none'/);
  assert.deepStrictEqual(await answer, { code: 'c1', error: '', iss: 'x' });
  assert.strictEqual((await fetch(`${l.redirectUri}?state=the-state&code=c2`)).status, 400, 'one answer only');
  await l.close();
  const t = await oauth.listenLoopback({});
  await assert.rejects(t.wait('s', 30), { code: 'oauth-timeout' });
  await t.close();
  const c = await oauth.listenLoopback({});
  const ctrl = new AbortController();
  const w = c.wait('s', 5000, ctrl.signal);
  ctrl.abort();
  await assert.rejects(w, { code: 'oauth-cancelled' });
  await c.close();
});

test('sign-in: code with PKCE, a refresh token; the same client the next time', async () => {
  const a = addrOf(base);
  const before = fake.clients.size;
  const r = await oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser });
  assert.match(r.tokens.access, /^acc-/);
  assert.match(r.tokens.refresh, /^ref-/);
  assert.ok(r.tokens.expiresAt > Date.now());
  assert.strictEqual(fake.clients.size, before + 1);
  assert.strictEqual(fake.clients.get(r.client.clientId).auth, 'none', 'a public client, no secret');
  const q = new URL(opened[opened.length - 1]).searchParams;
  assert.strictEqual(q.get('code_challenge_method'), 'S256');
  assert.strictEqual(q.get('resource'), `${base}/mcp-server/http`);
  assert.match(q.get('redirect_uri'), /^http:\/\/127\.0\.0\.1:\d+\/n8n-callback$/);
  assert.ok(q.get('state').length >= 32);
  // the token request carried the verifier, nothing went to another path
  const tokenReq = fake.oauthLog.filter((e) => e.path === '/mcp-oauth/token').pop();
  assert.strictEqual(tokenReq.form.grant_type, 'authorization_code');
  assert.match(tokenReq.form.code_verifier, /^[A-Za-z0-9_-]{64}$/);
  // again: the port of last time is free, so no new registration
  const again = await oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser, saved: r.client });
  assert.strictEqual(again.client.clientId, r.client.clientId);
  assert.strictEqual(fake.clients.size, before + 1);
});

test('sign-in: a no in n8n, a mixed-up issuer and an answer without a refresh token are refused', async () => {
  const a = addrOf(base);
  fake.play.consent = 'deny';
  await assert.rejects(oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser }), { code: 'oauth-denied' });
  fake.play.consent = 'allow';
  fake.oauthFaults.wrongIss = true;
  await assert.rejects(oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser }), { code: 'oauth-failed' });
  fake.oauthFaults.wrongIss = false;
  fake.oauthFaults.noRefresh = true;
  await assert.rejects(oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser }), { code: 'oauth-unsupported' });
  fake.oauthFaults.noRefresh = false;
  // a client n8n no longer knows: n8n shows an error page and nothing comes back; the wait ends
  await assert.rejects(oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser, timeoutMs: 200,
    saved: { clientId: 'client-unknown', redirectUri: 'http://127.0.0.1:1/n8n-callback', issuer: base } }).then(() => null), (e) => e.code === 'oauth-timeout' || e.code === 'oauth-failed');
});

test('the token source: a new access token when it ends, the rotated refresh token saved, one refresh at a time', async () => {
  const a = addrOf(base);
  const r = await oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser });
  let saved = r.tokens.refresh;
  let now = Date.now();
  const src = oauth.createTokenSource({
    meta: r.meta, clientId: r.client.clientId, fetchFn: fetch, initial: r.tokens, now: () => now,
    loadRefresh: async () => saved, saveRefresh: async (v) => { saved = v; },
  });
  assert.strictEqual(await src.token(), r.tokens.access);
  now += 3600 * 1000; // the hour is over
  const n = fake.oauthLog.length;
  const [t1, t2] = await Promise.all([src.token(), src.token()]);
  assert.strictEqual(t1, t2);
  assert.notStrictEqual(t1, r.tokens.access);
  assert.strictEqual(fake.oauthLog.slice(n).filter((e) => e.form.grant_type === 'refresh_token').length, 1);
  assert.notStrictEqual(saved, r.tokens.refresh, 'the rotated refresh token is saved');
  assert.ok(!fake.refreshTokens.has(r.tokens.refresh));
  // n8n forgot the grant: sign in again, the saved one is removed
  fake.refreshTokens.clear();
  now += 3600 * 1000;
  await assert.rejects(src.token(), { code: 'oauth-expired' });
  assert.strictEqual(saved, null);
});

test('authFetch: a refused access token (n8n restarted) is renewed once and the request sent again', async () => {
  const a = addrOf(base);
  const r = await oauth.signIn({ base: a.base, endpoint: a.endpoint, fetchFn: fetch, openBrowser: browser });
  let saved = r.tokens.refresh;
  const src = oauth.createTokenSource({ meta: r.meta, clientId: r.client.clientId, fetchFn: fetch, initial: r.tokens, loadRefresh: async () => saved, saveRefresh: async (v) => { saved = v; } });
  const f = oauth.authFetch(fetch, src);
  const call = () => f(a.endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' }, body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list', params: {} }) });
  assert.strictEqual((await call()).status, 200);
  fake.restart();
  assert.strictEqual((await call()).status, 200, 'renewed after the restart');
});

// ── the whole path: Settings (n8n.js IPC) and the chat (mcp.js) ──
test('n8n.js: sign in, keep working after n8n restarts, reconnect from the saved sign-in, disconnect revokes it', async () => {
  const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-oauth-'));
  const load = Module._load;
  Module._load = function (name, ...rest) {
    if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, getLocale: () => 'en', on() {} }, ipcMain: { handle() {} }, shell: { openPath: async () => '', openExternal: async () => { throw new Error('not in tests'); } } };
    return load.call(this, name, ...rest);
  };
  const mcp = require('../mcp');
  const n8n = require('../n8n');
  Module._load = load;
  const h = {};
  const logs = [];
  const kept = {};
  const { createSecretStore } = require('../secret-store');
  const secrets = createSecretStore({
    platform: 'win32',
    run: async (_script, input) => {
      const req = JSON.parse(input);
      if (req.op === 'set') { kept[req.user] = Buffer.from(req.secret, 'base64').toString('utf8'); return { code: 0, stdout: 'ok' }; }
      if (req.op === 'get') return { code: 0, stdout: req.user in kept ? `ok:${Buffer.from(kept[req.user]).toString('base64')}` : 'none' };
      delete kept[req.user];
      return { code: 0, stdout: 'ok' };
    },
  });
  const ipc = (name, ...args) => h[name]({ sender: {} }, ...args);
  let browse = browser;
  const realTimeout = global.setTimeout;
  global.setTimeout = (fn, ms, ...a) => (ms === 5000 || ms === 6000 ? 0 : realTimeout(fn, ms, ...a));
  try {
    const ipcMain = { handle: (n, fn) => { h[n] = fn; } };
    mcp.register(ipcMain, { fromApp: () => true, offline: () => false, log: (l) => logs.push(l), auditFile: path.join(userData, 'audit.jsonl'), taintFile: path.join(userData, 'taint.json') });
    mcp.configure({ secrets });
    n8n.register(ipcMain, { fromApp: () => true, offline: () => false, log: (l) => logs.push(l), ports: () => [8000], secretStore: () => mcp.secrets(), browser: (u) => browse(u) });
  } finally {
    global.setTimeout = realTimeout;
  }
  try {
    // an old static token is replaced by the sign-in
    kept[n8n.SECRET_KEY] = 'old-static-token';
    const r = await ipc('n8n:sign-in', { url: base });
    assert.strictEqual(r.ok, true, JSON.stringify(r));
    assert.strictEqual(r.connected, true);
    assert.strictEqual(r.auth, 'oauth');
    assert.ok(r.tools.length >= 15);
    assert.match(kept[n8n.REFRESH_KEY], /^ref-/, 'the refresh token is in the secret store');
    assert.strictEqual(kept[n8n.SECRET_KEY], undefined, 'the static token is gone');
    const file = fs.readFileSync(path.join(userData, 'n8n.json'), 'utf8');
    assert.doesNotMatch(file, /acc-|ref-|code-/);
    assert.match(file, /"auth": "oauth"/);

    // the chat works; n8n restarts; the chat still works without a new token
    const list = () => ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: 'c1' });
    assert.strictEqual((await list()).ok, true);
    fake.restart();
    const after = await list();
    assert.strictEqual(after.ok, true, JSON.stringify(after));

    // StarkLLM starts again: only the saved refresh token, nothing in memory
    n8n.stop();
    const again = await ipc('n8n:connect');
    assert.strictEqual(again.connected, true, JSON.stringify(again));
    assert.strictEqual(again.auth, 'oauth');

    // n8n forgot the grant (revoked in n8n): the card and the page say "sign in again"
    fake.refreshTokens.clear();
    fake.restart();
    const gone = await list();
    assert.strictEqual(gone.code, 'oauth-expired');
    assert.strictEqual((await ipc('n8n:get')).error, 'oauth-expired');

    // sign in again (twice: the first grant is revoked by the second), then disconnect: n8n forgets the refresh token
    assert.strictEqual((await ipc('n8n:sign-in', { url: base })).connected, true);
    const first = kept[n8n.REFRESH_KEY];
    assert.strictEqual((await ipc('n8n:sign-in', { url: base })).connected, true);
    assert.ok(!fake.refreshTokens.has(first), 'the earlier grant is revoked');
    const refresh = kept[n8n.REFRESH_KEY];
    assert.ok(fake.refreshTokens.has(refresh));
    const d = await ipc('n8n:disconnect');
    assert.strictEqual(d.connected, false);
    assert.ok(!fake.refreshTokens.has(refresh), 'revoked in n8n');
    assert.strictEqual(kept[n8n.REFRESH_KEY], undefined);
    assert.ok(!fs.existsSync(path.join(userData, 'n8n.json')));

    // a token pasted after a sign-in replaces it
    assert.strictEqual((await ipc('n8n:sign-in', { url: base })).auth, 'oauth');
    const t = await ipc('n8n:save', { url: base, token: fake.token });
    assert.strictEqual(t.connected, true, JSON.stringify(t));
    assert.strictEqual(t.auth, 'token');
    assert.strictEqual(kept[n8n.REFRESH_KEY], undefined);

    // a sign-in the user leaves in the browser ends with Cancel, and changes nothing
    browse = async () => {};
    const waiting = ipc('n8n:sign-in', { url: base });
    for (let k = 0; k < 100 && !(await ipc('n8n:get')).signingIn; k++) await new Promise((res) => realTimeout(res, 10));
    assert.strictEqual((await ipc('n8n:get')).signingIn, true);
    await ipc('n8n:sign-in-cancel');
    const cancelled = await waiting;
    assert.strictEqual(cancelled.error, 'oauth-cancelled');
    assert.strictEqual(cancelled.auth, 'token');
    browse = browser;
    // an address on the internet is refused before anything is sent
    const n = fake.oauthLog.length;
    assert.strictEqual((await ipc('n8n:sign-in', { url: 'https://n8n.example.org' })).error, 'not-local');
    assert.strictEqual(fake.oauthLog.length, n);

    // no token, code or verifier ever reached a log line or the call log
    const all = `${logs.join('\n')}\n${fs.readFileSync(path.join(userData, 'audit.jsonl'), 'utf8')}`;
    assert.doesNotMatch(all, /acc-|ref-|code-\d|old-static-token|test-token-abc/);
    // every OAuth request went to n8n's own address (the stand-in got them all)
    assert.ok(opened.every((u) => u.startsWith(`${base}/mcp-oauth/authorize?`)));
  } finally {
    await ipc('n8n:disconnect');
    fs.rmSync(userData, { recursive: true, force: true });
  }
});

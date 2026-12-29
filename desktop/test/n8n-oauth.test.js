// "Sign in with n8n" (n8n-oauth.js, n8n.js; docs/connections.md, "n8n"): discovery, registration as a public client,
// PKCE and state, the one-shot callback on 127.0.0.1, the silent refresh after n8n restarts, "sign in again" when the
// refresh is refused, Disconnect revoking, and no token in a log, the call log or a file. Against the stand-in for
// n8n (testdata/fake-n8n-mcp.js); the browser is played by the test. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');
const oauth = require('../n8n-oauth');
const core = require('../n8n-core');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-oauth-'));
const opened = [];
let browser = async () => {};
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') {
    return {
      app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, getLocale: () => 'en', on() {} }, ipcMain: { handle() {} },
      shell: { openPath: async () => '', openExternal: async (url) => { opened.push(url); setImmediate(() => browser(url).catch(() => {})); } },
    };
  }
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
const realTimeout = global.setTimeout;
global.setTimeout = (fn, ms, ...a) => (ms === 5000 || ms === 6000 ? 0 : realTimeout(fn, ms, ...a));
try {
  const ipcMain = { handle: (n, fn) => { h[n] = fn; } };
  mcp.register(ipcMain, { fromApp: () => true, offline: () => false, log: (l) => logs.push(l), auditFile: path.join(userData, 'audit.jsonl'), taintFile: path.join(userData, 'taint.json') });
  mcp.configure({ secrets });
  n8n.register(ipcMain, { fromApp: () => true, offline: () => false, log: (l) => logs.push(l), ports: () => [8000], secretStore: () => mcp.secrets() });
} finally {
  global.setTimeout = realTimeout;
}

let fake;
let base;
const fakes = [];
const newFake = async (opts) => { const f = createFakeN8n(opts); fakes.push(f); return { f, url: await f.listen() }; };
// the user's browser: it loads n8n's page, the user allows StarkLLM, n8n sends the browser back to StarkLLM
let pages = [];
const approving = (f, opts) => async (url) => { await fetch(url); pages.push(await f.approve(opts)); };
test.before(async () => { ({ f: fake, url: base } = await newFake({ token: 'static-SECRET' })); });
test.after(async () => { for (const f of fakes) await f.close(); fs.rmSync(userData, { recursive: true, force: true }); });

// ── n8n-oauth.js on its own ──
test('the scopes: only what the tools need, never credential, project or agent; only those n8n offers', () => {
  for (const t of core.TOOLS) for (const n of t.needs) assert.ok(n in oauth.SCOPE_OF, `${n} (of ${t.name}) has a scope in SCOPE_OF`);
  const all = oauth.scopesFor(core.TOOLS);
  // n8n's own scope names (n8n 2.49.9 mcp-scopes.js); real n8n, 16 Dec 2026: the old names hid every write tool
  assert.deepStrictEqual([...all].sort(), ['execution:read', 'workflow:execute', 'workflow:read', 'workflow:write']);
  assert.deepStrictEqual([...oauth.scopesFor(core.TOOLS, ['workflow:read', 'workflow:write', 'workflow:execute', 'execution:read', 'credential:read'])].sort(),
    ['execution:read', 'workflow:execute', 'workflow:read', 'workflow:write']);
  // an n8n that lists only older fine-grained names: those, never credential, project or agent
  assert.deepStrictEqual([...oauth.scopesFor(core.TOOLS, ['workflow:list', 'workflow:read', 'workflow:create', 'workflow:update', 'workflow:delete',
    'workflow:activate', 'workflow:deactivate', 'workflow:execute', 'execution:read', 'credential:read'])].sort(),
  ['execution:read', 'workflow:activate', 'workflow:create', 'workflow:deactivate', 'workflow:delete', 'workflow:execute', 'workflow:read', 'workflow:update']);
  assert.ok(oauth.WRITE_SCOPES.includes('workflow:write'));
  assert.ok(all.every((s) => !/^(credential|project|agent):/.test(s)));
  assert.deepStrictEqual(oauth.scopesFor(core.TOOLS, ['workflow:read', 'credential:read']), ['workflow:read']);
  assert.deepStrictEqual(oauth.scopesFor([{ needs: ['search_nodes'] }]), ['workflow:read']);
});

test('an endpoint on another origin is refused; localhost, 127.0.0.1 and [::1] with the same port are the same place', async () => {
  const b = 'http://127.0.0.1:5678';
  assert.strictEqual(oauth.onBase('http://localhost:5678/mcp-oauth/token', b), 'http://127.0.0.1:5678/mcp-oauth/token');
  assert.strictEqual(oauth.onBase('http://[::1]:5678/x', b), 'http://127.0.0.1:5678/x');
  for (const other of ['http://localhost:5679/x', 'https://127.0.0.1:5678/x', 'http://evil.example:5678/x', 'http://user:pw@127.0.0.1:5678/x', 'javascript:alert(1)']) {
    assert.throws(() => oauth.onBase(other, b), (e) => e.code === 'oauth-other-origin', other);
  }
  assert.throws(() => oauth.onBase('http://localhost:5678/x', 'http://192.168.1.20:5678'), (e) => e.code === 'oauth-other-origin');

  const { url } = await newFake({ oauth: { endpointOrigin: 'http://evil.example:5678' } });
  await assert.rejects(oauth.discover(url, fetch), (e) => e.code === 'oauth-other-origin');
  const { url: url2 } = await newFake({ oauth: { issuer: 'http://n8n.example.org' } });
  await assert.rejects(oauth.discover(url2, fetch), (e) => e.code === 'oauth-other-origin', 'an issuer elsewhere');
  // n8n names itself localhost while the user typed 127.0.0.1 (n8n 2.49.9 does): accepted, requests stay on 127.0.0.1
  const named = {};
  const { url: url3 } = await newFake({ oauth: named });
  named.issuer = url3.replace('127.0.0.1', 'localhost');
  const ep = await oauth.discover(url3, fetch);
  assert.ok(ep.token.startsWith(`${url3}/`) && ep.register.startsWith(`${url3}/`), 'endpoints on the address the user entered');
  // nothing answers: a clear code, nothing else
  await assert.rejects(oauth.discover('http://127.0.0.1:9', fetch), (e) => e.code === 'unreachable');
});

test('a state that does not match is refused, and so is a denial; the page has no script', async () => {
  pages = [];
  await assert.rejects(oauth.signIn({ base, fetchFn: fetch, tools: core.TOOLS, openUrl: approving(fake, { state: 'not-the-state' }) }), (e) => e.code === 'oauth-state');
  assert.strictEqual(pages[0].status, 200);
  assert.match(pages[0].type, /^text\/plain/);
  assert.match(pages[0].text, /You can close this tab/);
  assert.doesNotMatch(pages[0].text, /<script/i);
  await assert.rejects(oauth.signIn({ base, fetchFn: fetch, tools: core.TOOLS, openUrl: approving(fake, { deny: true }) }), (e) => e.code === 'oauth-denied');
});

test('the callback listens on 127.0.0.1 only, answers only /callback by that name, and ends after the time or a cancel', async () => {
  const cb = await oauth.startCallback({ timeoutMs: 60000 });
  assert.match(cb.redirectUri, /^http:\/\/127\.0\.0\.1:\d+\/callback$/);
  const port = new URL(cb.redirectUri).port;
  assert.strictEqual((await fetch(`http://127.0.0.1:${port}/other`)).status, 404);
  const http = require('http');
  const byName = await new Promise((resolve) => http.get({ host: '127.0.0.1', port, path: '/callback?code=x&state=y', headers: { Host: `localhost:${port}` } }, (r) => { r.resume(); resolve(r.statusCode); }));
  assert.strictEqual(byName, 404, 'a request under another host name (DNS rebinding) is not answered');
  cb.cancel();
  await assert.rejects(cb.result, (e) => e.code === 'oauth-cancelled');
  await assert.rejects(fetch(cb.redirectUri), 'closed after the cancel');
  const late = await oauth.startCallback({ timeoutMs: 30 });
  await assert.rejects(late.result, (e) => e.code === 'oauth-timeout');
});

// ── through n8n.js, as the Settings page uses it ──
test('full sign-in: n8n\'s page in the browser, a public client, PKCE S256, the secrets stored, connected', async () => {
  assert.deepStrictEqual(await ipc('n8n:discover', { url: base }), { oauth: true });
  assert.strictEqual((await ipc('n8n:discover', { url: 'https://n8n.example.org' })).error, 'not-local');
  pages = [];
  browser = approving(fake);
  const r = await ipc('n8n:signin', { url: base });
  assert.strictEqual(r.ok, true, JSON.stringify(r));
  assert.strictEqual(r.connected, true);
  assert.strictEqual(r.auth, 'oauth');
  assert.ok(r.tools.length >= 15, 'n8n lists the write tools: workflow:write was granted');
  assert.ok(r.tools.some((x) => x.name === 'create_workflow') && r.tools.some((x) => x.name === 'activate_workflow'));

  const u = new URL(opened[opened.length - 1]);
  assert.strictEqual(u.origin + u.pathname, `${base}/mcp-oauth/authorize`);
  const q = Object.fromEntries(u.searchParams);
  assert.strictEqual(q.response_type, 'code');
  assert.strictEqual(q.code_challenge_method, 'S256');
  assert.match(q.code_challenge, /^[A-Za-z0-9_-]{43}$/);
  assert.ok(q.state.length >= 32);
  assert.match(q.redirect_uri, /^http:\/\/127\.0\.0\.1:\d+\/callback$/);
  assert.strictEqual(q.resource, `${base}/mcp-server/http`);
  assert.ok(q.scope.split(' ').includes('workflow:read') && q.scope.split(' ').includes('workflow:write'), q.scope);
  assert.ok(q.scope.split(' ').every((s) => !/^(credential|project|agent):/.test(s)));
  const client = fake.oauth.clients.get(q.client_id);
  assert.strictEqual(client.client_name, 'StarkLLM');
  assert.strictEqual(client.token_endpoint_auth_method, 'none');
  assert.deepStrictEqual(client.redirect_uris, [q.redirect_uri]);
  assert.match(pages[0].text, /You can close this tab/);
  await assert.rejects(fetch(q.redirect_uri), 'the callback closed after the answer');

  assert.strictEqual(kept[oauth.CLIENT_KEY], q.client_id);
  assert.match(kept[oauth.REFRESH_KEY], /^ref-/);
  assert.ok(!Object.values(kept).some((v) => String(v).startsWith('acc-')), 'the access token stays in memory');
  assert.ok(fake.auth.some((a) => String(a).startsWith('Bearer acc-')), 'the access token is the bearer');
  assert.deepStrictEqual(JSON.parse(fs.readFileSync(path.join(userData, 'n8n.json'), 'utf8')), { url: base, hosts: [], auth: 'oauth', missingScopes: [] });
  assert.strictEqual(r.readOnly, null, 'everything granted: no read-only note');
});

test('after n8n restarts, a call refreshes the sign-in silently and succeeds; the refresh token rotates', async () => {
  const before = kept[oauth.REFRESH_KEY];
  fake.restart();
  const r = await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: 'c1' });
  assert.strictEqual(r.ok, true, JSON.stringify(r));
  assert.notStrictEqual(kept[oauth.REFRESH_KEY], before, 'the new refresh token is stored');
  assert.ok(!fake.oauth.refresh.has(before), 'the old one is used up at n8n');
  assert.strictEqual((await ipc('n8n:get')).error, '');
  // and StarkLLM starting again (connect) after another restart needs no new sign-in either
  fake.restart();
  assert.strictEqual((await ipc('n8n:connect')).connected, true);
});

test('a refused refresh asks the user to sign in again; signing in again works and revokes the old sign-in', async () => {
  fake.faults.refreshRefused = true;
  fake.restart();
  const r = await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: 'c2' });
  assert.strictEqual(r.error, 'failed');
  assert.match(r.message, /sign in again/);
  assert.strictEqual((await ipc('n8n:get')).error, 'signin-needed');
  assert.strictEqual((await ipc('n8n:connect')).error, 'signin-needed');
  fake.faults.refreshRefused = false;
  const old = kept[oauth.REFRESH_KEY];
  browser = approving(fake);
  const again = await ipc('n8n:signin', { url: base });
  assert.strictEqual(again.connected, true, JSON.stringify(again));
  assert.ok(fake.oauth.revoked.includes(old));
});

test('registration refused: a clear message, and the access token method keeps working', async () => {
  const { f, url } = await newFake({ token: 'static-OTHER', oauth: { registration: 'refused' } });
  const r0 = await ipc('n8n:save', { url, token: 'static-OTHER' });
  assert.strictEqual(r0.connected, true, JSON.stringify(r0));
  assert.strictEqual(r0.auth, 'token');
  assert.deepStrictEqual(await ipc('n8n:discover', { url }), { oauth: true }, 'n8n lists a registration endpoint; refusing it shows only when used');
  browser = approving(f);
  const r = await ipc('n8n:signin', { url });
  assert.strictEqual(r.error, 'oauth-registration-refused');
  assert.strictEqual(r.auth, 'token');
  assert.strictEqual(r.connected, true);
  assert.strictEqual(f.oauth.pending.length, 0, 'the browser was not opened');
  // back to the first n8n, signed in
  browser = approving(fake);
  assert.strictEqual((await ipc('n8n:signin', { url: base })).connected, true);
});

// n8n's second gate: a protected instance refuses every change ("This instance is protected. Use read-only operations or
// production workflow executions"); the model gets a plain line, the card and Settings say it in the user's language
test('a protected n8n: the change is refused with a clear line for the model; Settings shows it; reading still works', async () => {
  fake.faults.protected = true;
  try {
    const r = await ipc('mcp:call', 'ext__n8n__run_workflow', { workflowId: '1' }, { confirmed: true, chatId: 'c-prot' });
    assert.strictEqual(r.ok, true, JSON.stringify(r));
    assert.strictEqual(r.n8n.protected, true);
    assert.strictEqual(r.n8n.verified, false);
    assert.ok(r.result.includes(core.PROTECTED_LINE));
    assert.strictEqual((await ipc('n8n:get')).protected, true);
    assert.ok(logs.some((l) => /instance is protected/.test(l)));
    const list = await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: 'c-prot' });
    assert.strictEqual(list.ok, true);
    assert.notStrictEqual(list.n8n.protected, true);
  } finally {
    fake.faults.protected = false;
  }
  assert.strictEqual((await ipc('n8n:connect')).protected, false, 'a new connection forgets it');
});

test('missingScopes: the scopes asked for that the token answer does not list', () => {
  assert.deepStrictEqual(oauth.missingScopes(['workflow:list', 'workflow:create'], 'workflow:list'), ['workflow:create']);
  assert.deepStrictEqual(oauth.missingScopes(['workflow:list'], undefined), [], 'no "scope" in the answer: granted as asked');
  assert.deepStrictEqual(oauth.missingScopes(['workflow:list'], 'workflow:list workflow:read'), []);
});

// real n8n 2.49.9, 16 Dec 2026: only the reading tools came; StarkLLM said nothing and the model claimed a workflow
test('n8n grants only reading: Settings and the model are told, a create call is steered, names only in the log', async () => {
  // the grant without workflow:write: n8n lists only the reading and running tools (as the real one did)
  const { f, url } = await newFake({ oauth: { grant: ['workflow:read', 'workflow:execute', 'execution:read'] } });
  browser = approving(f);
  const r = await ipc('n8n:signin', { url });
  assert.strictEqual(r.connected, true, JSON.stringify(r));
  assert.ok(r.readOnly, 'the panel gets the read-only state');
  assert.ok(r.readOnly.hidden.includes('create_workflow_simple') && r.readOnly.hidden.includes('activate_workflow'));
  assert.ok(r.readOnly.missing.includes('create_workflow_from_code'));
  assert.deepStrictEqual(r.readOnly.scopes, ['workflow:write']);
  assert.deepStrictEqual(JSON.parse(fs.readFileSync(path.join(userData, 'n8n.json'), 'utf8')).missingScopes, r.readOnly.scopes);
  assert.ok(logs.some((l) => /n8n allows only reading: hidden .*create_workflow_simple.*n8n lacks .*create_workflow_from_code.*scopes not granted: workflow:write/.test(l)));
  const tools = (await ipc('mcp:enabled-tools', { model: 'qwen3:14b' })).tools.filter((t) => t.name.startsWith('ext__n8n__'));
  assert.ok(!tools.some((t) => /create|activate|delete|update/.test(t.name)));
  assert.strictEqual(tools.filter((t) => t.description.includes(core.READ_ONLY_NOTE)).length, 1, 'one note, on one tool');
  assert.ok(tools.every((t) => t.description.length <= 590));
  // the model calls the hidden create anyway: no card question, the steer text
  const c = await ipc('mcp:check', 'ext__n8n__create_workflow_simple', 'c-ro', {}, false);
  assert.strictEqual(c.ask, false);
  assert.strictEqual(c.n8n.steer, true);
  const call = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'manual_set' }, { confirmed: false, chatId: 'c-ro' });
  assert.match(call.result, /allows only reading.*Nothing was created.*never say it was created/);
  assert.ok(!f.calls.some((x) => /create/.test(x.name || x)), 'nothing reached n8n');
  // back to the first n8n, signed in with everything
  browser = approving(fake);
  const back = await ipc('n8n:signin', { url: base });
  assert.strictEqual(back.connected, true);
  assert.strictEqual(back.readOnly, null);
});

// owner's demo, 17 Dec 2026: n8n down or its MCP access off, and the chat showed only a red error. The chat card asks
// for the page the user needs; StarkLLM opens it and never fills a password
test('a step that cannot reach n8n opens the page the user needs: n8n, its MCP settings, or the sign-in', async () => {
  browser = async () => {};
  const mcpPage = await ipc('n8n:open-page', 'no-mcp');
  assert.deepStrictEqual([mcpPage.page, opened[opened.length - 1]], ['mcp', `${base}/settings/mcp`]);
  const home = await ipc('n8n:open-page', 'unreachable');
  assert.deepStrictEqual([home.page, opened[opened.length - 1]], ['n8n', `${base}/`]);
  // the sign-in ended: StarkLLM's own sign-in opens n8n's page; the user signs in there; connected again
  fake.faults.refreshRefused = true;
  fake.restart();
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__list_workflows', {}, { confirmed: false, chatId: 'c-page' })).code, 'signin-needed');
  fake.faults.refreshRefused = false;
  browser = approving(fake);
  const back = await ipc('n8n:open-page', 'not-running');
  assert.strictEqual(back.page, 'signin');
  assert.strictEqual(back.connected, true, JSON.stringify(back));
  assert.ok(logs.some((l) => /MCP settings opened for the user/.test(l)));
});

// Topol film v4, 17 Dec 2026: "… und führe ihn einmal aus" was created, then the model asked "Möchtest du, dass ich den
// Workflow jetzt ausführe?". A run asked for in the message runs once right after the create (never activated)
test('a create whose message asks to run it now: the run waits for its own yes, then returns the headlines; never an activation', async () => {
  const FILM = 'Erstelle mir einen n8n-Workflow TEST-Morgennachrichten, der mir jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt, und führe ihn einmal aus.';
  const RECORDED = { name: 'TEST-Morgennachrichten', template: 'schedule_rss_text', fields: {} };
  const count = (name) => fake.calls.filter((c) => c.name === name).length;
  const runs0 = count('execute_workflow');
  const pubs0 = count('publish_workflow');
  const r = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', RECORDED, { confirmed: false, chatId: 'c-run', asked: FILM });
  assert.strictEqual(r.ok, true, JSON.stringify(r));
  assert.match(r.result, /^Created and read back from n8n/);
  assert.strictEqual(r.result.split('Never name a tool').length, 2, 'the rule once, at the end');
  assert.match(r.result, /\nNever name a tool[^\n]*$/);
  // every run asks (owner, 26 Dec 2026, for 2.9.2): the yes of the create does not count; the model calls run_workflow,
  // whose card asks, and does not ask again in words
  assert.match(r.result, /\nRun it now with run_workflow; the user already asked \u2014 do not ask again\.\nNever name a tool[^\n]*$/);
  assert.strictEqual(count('execute_workflow'), runs0, 'not run with the yes of the create');
  const ran = await ipc('mcp:call', 'ext__n8n__run_workflow', { workflowId: r.n8n.workflowId }, { confirmed: true, chatId: 'c-run' });
  assert.match(ran.result, /^Manual run of workflow \S+: execution \d+ ended: success[\s\S]*Output of the last step "Headlines as text"[\s\S]*- First headline/);
  assert.strictEqual(count('execute_workflow'), runs0 + 1);
  assert.strictEqual([...fake.calls].reverse().find((c) => c.name === 'execute_workflow').args.executionMode, 'manual');
  // the run's output (the feed's headlines) is outside data: the next create in this chat waits for the yes (outside-data.js)
  assert.strictEqual((await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'schedule_rss_text' }, { confirmed: false, chatId: 'c-run', asked: 'Erstelle noch einen.' })).error, 'needs-approval');
  for (const asked of ['Erstelle mir einen n8n-Workflow TEST-Ohne, der mir jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt.', 'Erstelle mir einen n8n-Workflow TEST-Aktiv, der mir jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt, und aktiviere ihn.']) {
    const x = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'schedule_rss_text' }, { confirmed: false, chatId: `c-run-${asked.length}`, asked });
    assert.match(x.result, /^Created and read back from n8n/, asked);
    assert.ok(!/StarkLLM ran it once|Run it now/.test(x.result), asked);
  }
  assert.strictEqual(count('execute_workflow'), runs0 + 1, 'no run without the yes');
  assert.strictEqual(count('publish_workflow'), pubs0, 'never switched on');
  // written without umlauts (Topol): the same
  const ascii = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'schedule_rss_text' }, { confirmed: false, chatId: 'c-run-ascii', asked: FILM.replace('TEST-Morgennachrichten', 'TEST-Ascii').replace('führe', 'fuehre') });
  assert.match(ascii.result, /Run it now with run_workflow/);
  assert.match(ascii.result, /the user switches it on: they say "activate it"/);
  // also when the create itself got the yes (after outside data), the run asks for its own
  const yes = await ipc('mcp:call', 'ext__n8n__create_workflow_simple', { template: 'schedule_rss_text' }, { confirmed: true, chatId: 'c-run-yes', asked: 'Make an n8n workflow TEST-Yes that shows me the BBC headlines every morning at 7am, and run it once.' });
  assert.match(yes.result, /Run it now with run_workflow/);
  assert.strictEqual(count('execute_workflow'), runs0 + 1);
  assert.strictEqual(yes.result.split('Never name a tool').length, 2, 'the rule once');
});

test('Disconnect revokes the sign-in at n8n and forgets it; no token reached a log, the call log or a file', async () => {
  const refresh = kept[oauth.REFRESH_KEY];
  const r = await ipc('n8n:disconnect');
  assert.strictEqual(r.connected, false);
  assert.ok(fake.oauth.revoked.includes(refresh));
  assert.ok(!fake.oauth.refresh.has(refresh));
  for (const k of [oauth.CLIENT_KEY, oauth.REFRESH_KEY, n8n.SECRET_KEY]) assert.strictEqual(kept[k], undefined, k);
  assert.ok(!fs.existsSync(path.join(userData, 'n8n.json')));

  const secretsSeen = [...fake.oauth.issued, 'static-SECRET', 'static-OTHER'];
  assert.ok(secretsSeen.length > 8);
  const files = [];
  const walk = (d) => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, e.name); if (e.isDirectory()) walk(p); else files.push(p); } };
  walk(userData);
  const texts = [logs.join('\n'), ...files.map((p) => fs.readFileSync(p, 'utf8'))];
  assert.ok(files.some((p) => p.endsWith('audit.jsonl')));
  for (const s of secretsSeen) for (const t of texts) assert.ok(!t.includes(s), 'a token or code was written out');
  assert.ok(logs.some((l) => /signed in/.test(l)));
});

// Sign in to the user's own n8n with OAuth (docs/connections.md, "n8n"). Why: n8n's static instance-MCP token becomes
// invalid on every restart of n8n (n8n makes new signing keys), so the user had to make and paste a new token each
// time. An OAuth refresh token is kept in n8n's database and survives a restart. No Electron here: n8n.js passes the
// browser opener, the secret store and the fetch; tested in desktop/test/n8n-oauth.test.js against a stand-in for n8n.
//
// What the user can rely on:
//  * the sign-in happens in n8n's own page in the user's browser; StarkLLM never sees the n8n password;
//  * StarkLLM registers itself as a public client (no client secret) with a loopback address
//    http://127.0.0.1:<free port>/callback, and uses the authorization code with PKCE (S256) and a random state;
//  * the one-shot callback server listens on 127.0.0.1 only and closes after the answer or after 5 minutes;
//  * every endpoint n8n names must be on the address the user entered (the same origin; localhost, 127.0.0.1 and
//    [::1] with the same port count as the same place). Requests go only to that address, redirects are refused;
//  * the refresh token and the client id live in the secret store; the access token only in memory. No token is ever
//    put into a log, a file, an audit line, a result or an error text (errors carry only a code).
const crypto = require('crypto');
const http = require('http');

const CLIENT_KEY = 'n8n/oauth-client'; // secret-store.js takes only "<id>/<field>"
const REFRESH_KEY = 'n8n/oauth-refresh';
const SIGNIN_MS = 5 * 60 * 1000;
const MCP_PATH = '/mcp-server/http';
const FORBIDDEN_SCOPE = /^(credential|project|agent):/;

// The scopes StarkLLM asks for: only what the tools of n8n-core.js (TOOLS[].needs) use. n8n tool -> scope
// (null: the tool reads n8n's own reference and needs no scope of the user's data). Never credential:*, project:*,
// agent:*. When n8n lists scopes_supported, only scopes in that list are asked for.
//   search_workflows           workflow:list        (list_workflows)
//   get_workflow_details       workflow:read        (get_workflow and every read-back)
//   prepare_workflow_pin_data  workflow:read        (test_workflow)
//   create_workflow_from_code  workflow:create      (create_workflow)
//   update_workflow            workflow:update      (update_workflow)
//   restore_workflow_version   workflow:update      (restore_backup)
//   test_workflow              workflow:execute     (test_workflow)
//   execute_workflow           workflow:execute     (run_workflow)
//   get_workflow_execution     execution:read       (run_workflow, test_workflow, get_execution)
//   publish_workflow           workflow:activate    (activate_workflow)
//   unpublish_workflow         workflow:deactivate  (deactivate_workflow)
//   archive_workflow           workflow:delete      (delete_workflow)
//   get_workflow_sdk_reference, search_nodes, get_node_types, validate_workflow: none
const SCOPE_OF = {
  search_workflows: 'workflow:list',
  get_workflow_details: 'workflow:read',
  prepare_workflow_pin_data: 'workflow:read',
  create_workflow_from_code: 'workflow:create',
  update_workflow: 'workflow:update',
  restore_workflow_version: 'workflow:update',
  test_workflow: 'workflow:execute',
  execute_workflow: 'workflow:execute',
  get_workflow_execution: 'execution:read',
  publish_workflow: 'workflow:activate',
  unpublish_workflow: 'workflow:deactivate',
  archive_workflow: 'workflow:delete',
  get_workflow_sdk_reference: null,
  search_nodes: null,
  get_node_types: null,
  validate_workflow: null,
};

// an error with only a code (n8n.js and the Settings page put it in words)
class OAuthError extends Error {
  constructor(code) { super(code); this.code = code; }
}

function scopesFor(tools, supported) {
  const want = [];
  for (const t of tools || []) {
    for (const n of t.needs || []) {
      const s = SCOPE_OF[n];
      if (s && !FORBIDDEN_SCOPE.test(s) && !want.includes(s)) want.push(s);
    }
  }
  return Array.isArray(supported) && supported.length ? want.filter((s) => supported.includes(s)) : want;
}

const b64url = (buf) => Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
function safeEqual(a, b) {
  const x = Buffer.from(String(a || ''));
  const y = Buffer.from(String(b || ''));
  return x.length > 0 && x.length === y.length && crypto.timingSafeEqual(x, y);
}

// ── the address ──
const LOOPBACK = new Set(['127.0.0.1', 'localhost', '[::1]']);
function sameOrigin(a, b) {
  if (a.origin === b.origin) return true;
  return a.protocol === b.protocol && a.port === b.port && LOOPBACK.has(a.hostname) && LOOPBACK.has(b.hostname);
}
// an address n8n named -> the same path on the address the user entered; another origin is refused
function onBase(address, base) {
  let u;
  try { u = new URL(String(address)); } catch (e) { throw new OAuthError('oauth-unavailable'); }
  const b = new URL(base);
  if ((u.protocol !== 'http:' && u.protocol !== 'https:') || u.username || u.password || !sameOrigin(u, b)) throw new OAuthError('oauth-other-origin');
  return `${b.origin}${u.pathname}${u.search}`;
}

async function getJson(fetchFn, url) {
  const res = await fetchFn(url, { method: 'GET', headers: { Accept: 'application/json' }, redirect: 'error', signal: AbortSignal.timeout(15000) });
  if (!res.ok) return { status: res.status, json: null };
  try { return { status: res.status, json: JSON.parse(await res.text()) }; } catch (e) { return { status: res.status, json: null }; }
}

// a form to n8n -> { status, json }; the answer's text is never passed on (it could hold a token)
async function postForm(fetchFn, url, fields, contentType = 'form') {
  let res;
  try {
    res = await fetchFn(url, {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(20000),
      headers: { 'Content-Type': contentType === 'json' ? 'application/json' : 'application/x-www-form-urlencoded', Accept: 'application/json' },
      body: contentType === 'json' ? JSON.stringify(fields) : new URLSearchParams(fields).toString(),
    });
  } catch (e) {
    throw new OAuthError('unreachable');
  }
  let json = null;
  try { json = JSON.parse(await res.text()); } catch (e) { /* not JSON */ }
  return { status: res.status, json: json && typeof json === 'object' ? json : null };
}

// ── discovery: n8n's public metadata (RFC 8414, RFC 9728) ──
async function discover(base, fetchFn) {
  const b = new URL(base);
  const p = b.pathname.replace(/\/+$/, '');
  const candidates = [`${b.origin}${p}/.well-known/oauth-authorization-server`];
  if (p) candidates.push(`${b.origin}/.well-known/oauth-authorization-server${p}`);
  let meta = null;
  let reached = false;
  for (const url of candidates) {
    let r;
    try { r = await getJson(fetchFn, url); } catch (e) { continue; }
    reached = true;
    if (r.json && r.json.authorization_endpoint && r.json.token_endpoint) { meta = r.json; break; }
  }
  if (!meta) throw new OAuthError(reached ? 'oauth-unavailable' : 'unreachable');
  if (meta.issuer) onBase(meta.issuer, base);
  const methods = meta.code_challenge_methods_supported;
  if (Array.isArray(methods) && !methods.includes('S256')) throw new OAuthError('oauth-unavailable');
  const grants = meta.grant_types_supported;
  if (Array.isArray(grants) && !(grants.includes('authorization_code') && grants.includes('refresh_token'))) throw new OAuthError('oauth-unavailable');
  // the MCP endpoint's own name for itself (the "resource" of RFC 8707), when n8n publishes it
  let resource = '';
  for (const url of [`${b.origin}${p}/.well-known/oauth-protected-resource${MCP_PATH}`, `${b.origin}${p}/.well-known/oauth-protected-resource`]) {
    try {
      const r = await getJson(fetchFn, url);
      if (r.json && typeof r.json.resource === 'string') { onBase(r.json.resource, base); resource = r.json.resource; break; }
    } catch (e) {
      if (e instanceof OAuthError) throw e;
    }
  }
  return {
    authorize: onBase(meta.authorization_endpoint, base),
    token: onBase(meta.token_endpoint, base),
    register: meta.registration_endpoint ? onBase(meta.registration_endpoint, base) : '',
    revoke: meta.revocation_endpoint ? onBase(meta.revocation_endpoint, base) : '',
    scopes: Array.isArray(meta.scopes_supported) ? meta.scopes_supported.map(String) : null,
    resource,
  };
}

// ── the one-shot callback on 127.0.0.1 ──
const PAGE_HEADERS = {
  'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store', 'Content-Security-Policy': "default-src 'none'",
  'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff', Connection: 'close',
};
function startCallback({ timeoutMs = SIGNIN_MS } = {}) {
  return new Promise((resolveStart, rejectStart) => {
    let settle;
    const result = new Promise((res, rej) => { settle = { res, rej }; });
    result.catch(() => {}); // the caller awaits it; a cancel before that is no crash
    let done = false;
    let expected = '';
    let timer = null;
    const server = http.createServer((req, res) => {
      const port = server.address().port;
      let u = null;
      try { u = new URL(req.url, `http://127.0.0.1:${port}`); } catch (e) { u = null; }
      // only this page on this address (no other host name: a web page cannot reach it by a name of its own)
      if (req.method !== 'GET' || !u || u.pathname !== '/callback' || req.headers.host !== `127.0.0.1:${port}`) {
        res.writeHead(404, PAGE_HEADERS);
        res.end('Not found');
        return;
      }
      const q = u.searchParams;
      let outcome;
      if (!expected || !safeEqual(q.get('state'), expected)) outcome = new OAuthError('oauth-state');
      else if (q.get('error')) outcome = new OAuthError(q.get('error') === 'access_denied' ? 'oauth-denied' : 'oauth-failed');
      else if (!q.get('code')) outcome = new OAuthError('oauth-failed');
      else outcome = q.get('code');
      res.writeHead(200, PAGE_HEADERS);
      res.end(typeof outcome === 'string' ? 'StarkLLM is signed in to n8n. You can close this tab.' : 'The sign-in did not finish. You can close this tab.');
      finish(outcome);
    });
    function finish(outcome) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      server.close();
      if (typeof server.closeIdleConnections === 'function') server.closeIdleConnections();
      if (typeof outcome === 'string') settle.res(outcome);
      else settle.rej(outcome);
    }
    server.on('error', () => { if (!server.listening) rejectStart(new OAuthError('oauth-failed')); });
    server.listen(0, '127.0.0.1', () => {
      timer = setTimeout(() => finish(new OAuthError('oauth-timeout')), timeoutMs);
      resolveStart({
        redirectUri: `http://127.0.0.1:${server.address().port}/callback`,
        expect: (s) => { expected = s; },
        result,
        cancel: () => finish(new OAuthError('oauth-cancelled')),
      });
    });
  });
}

// ── the sign-in ──
async function registerClient(fetchFn, url, redirectUri, scopes) {
  const r = await postForm(fetchFn, url, {
    client_name: 'StarkLLM', redirect_uris: [redirectUri], grant_types: ['authorization_code', 'refresh_token'], response_types: ['code'],
    token_endpoint_auth_method: 'none', scope: scopes.join(' '),
  }, 'json');
  if (r.status === 401 || r.status === 403) throw new OAuthError('oauth-registration-refused');
  if (r.status >= 400 || !r.json || typeof r.json.client_id !== 'string' || !r.json.client_id) throw new OAuthError(r.status >= 500 ? 'oauth-failed' : 'oauth-registration-refused');
  return r.json.client_id;
}

const accessOf = (json, now) => ({ token: json.access_token, expiresAt: now() + Math.max(60, Number(json.expires_in) || 3600) * 1000 });
const goodToken = (s) => typeof s === 'string' && s.length > 0 && s.length <= 8000 && !/[\s\u0000-\u001f]/.test(s);

// -> { clientId, refreshToken, access: { token, expiresAt }, endpoints, scopes }
async function signIn({ base, fetchFn, openUrl, tools, timeoutMs = SIGNIN_MS, onPending = () => {}, now = Date.now }) {
  const endpoints = await discover(base, fetchFn);
  if (!endpoints.register) throw new OAuthError('oauth-registration-refused');
  const scopes = scopesFor(tools, endpoints.scopes);
  if (!scopes.length) throw new OAuthError('oauth-unavailable');
  const cb = await startCallback({ timeoutMs });
  onPending(cb.cancel);
  try {
    const clientId = await registerClient(fetchFn, endpoints.register, cb.redirectUri, scopes);
    const verifier = b64url(crypto.randomBytes(32));
    const challenge = b64url(crypto.createHash('sha256').update(verifier).digest());
    const state = b64url(crypto.randomBytes(24));
    cb.expect(state);
    const url = new URL(endpoints.authorize);
    const q = { response_type: 'code', client_id: clientId, redirect_uri: cb.redirectUri, scope: scopes.join(' '), state, code_challenge: challenge, code_challenge_method: 'S256' };
    if (endpoints.resource) q.resource = endpoints.resource;
    for (const [k, v] of Object.entries(q)) url.searchParams.set(k, v);
    await openUrl(url.href);
    const code = await cb.result;
    const form = { grant_type: 'authorization_code', code, redirect_uri: cb.redirectUri, client_id: clientId, code_verifier: verifier };
    if (endpoints.resource) form.resource = endpoints.resource;
    const r = await postForm(fetchFn, endpoints.token, form);
    if (r.status >= 400 || !r.json || !goodToken(r.json.access_token) || !goodToken(r.json.refresh_token)) throw new OAuthError('oauth-failed');
    return { clientId, refreshToken: r.json.refresh_token, access: accessOf(r.json, now), endpoints, scopes };
  } finally {
    cb.cancel();
  }
}

// ── the access token while StarkLLM runs: refreshed when it expired, and once after n8n said 401 ──
function createTokenKeeper({ endpoints, clientId, store, fetchFn, access = null, now = Date.now, log = () => {} }) {
  let current = access;
  let pending = null;
  const fresh = () => Boolean(current && current.token && current.expiresAt - 30000 > now());
  async function doRefresh() {
    let stored = null;
    try { stored = await store.get(REFRESH_KEY); } catch (e) { throw new OAuthError('secrets'); }
    if (!stored) throw new OAuthError('signin-needed');
    const form = { grant_type: 'refresh_token', refresh_token: stored, client_id: clientId };
    if (endpoints.resource) form.resource = endpoints.resource;
    const r = await postForm(fetchFn, endpoints.token, form);
    if (r.status >= 400 && r.status < 500) { current = null; throw new OAuthError('signin-needed'); }
    if (r.status >= 400 || !r.json || !goodToken(r.json.access_token)) throw new OAuthError('n8n-error');
    // n8n may rotate the refresh token: the new one replaces the old
    if (goodToken(r.json.refresh_token) && r.json.refresh_token !== stored) {
      try { await store.set(REFRESH_KEY, r.json.refresh_token); } catch (e) { log('n8n: the renewed sign-in could not be saved; the next restart may ask for a sign-in'); }
    }
    current = accessOf(r.json, now);
    return current.token;
  }
  function refresh() {
    if (!pending) pending = doRefresh().finally(() => { pending = null; });
    return pending;
  }
  return {
    token: () => (fresh() ? Promise.resolve(current.token) : refresh()),
    refresh,
    forget: () => { current = null; },
  };
}

// a fetch for mcp-client.js HttpConnection: sends the access token; after a 401, one silent refresh and one retry
function authFetch(keeper, fetchFn) {
  const send = (url, init, token) => fetchFn(url, { ...(init || {}), headers: { ...((init && init.headers) || {}), Authorization: `Bearer ${token}` } });
  return async (url, init) => {
    const res = await send(url, init, await keeper.token());
    if (res.status !== 401) return res;
    keeper.forget();
    return send(url, init, await keeper.refresh());
  };
}

// best effort: n8n forgets the refresh token (and with it the access tokens it made)
async function revoke({ endpoints, clientId, token, fetchFn }) {
  if (!endpoints || !endpoints.revoke || !token) return false;
  try {
    const r = await postForm(fetchFn, endpoints.revoke, { token, token_type_hint: 'refresh_token', client_id: clientId || '' });
    return r.status < 400;
  } catch (e) {
    return false;
  }
}

module.exports = {
  CLIENT_KEY, REFRESH_KEY, SIGNIN_MS, SCOPE_OF, OAuthError, scopesFor, sameOrigin, onBase, discover, startCallback, signIn, createTokenKeeper, authFetch, revoke,
};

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
const { isConnectionError } = require('./n8n-errors');
const http = require('http');

const CLIENT_KEY = 'n8n/oauth-client'; // secret-store.js takes only "<id>/<field>"
const REFRESH_KEY = 'n8n/oauth-refresh';
const SIGNIN_MS = 5 * 60 * 1000;
const MCP_PATH = '/mcp-server/http';
const FORBIDDEN_SCOPE = /^(credential|project|agent):/;

// The scopes StarkLLM asks for: only what the tools of n8n-core.js (TOOLS[].needs) use. n8n tool -> its scope, as n8n
// names it (n8n 2.49.9, dist/modules/mcp/mcp-scopes.js TOOLS_BY_SCOPE; n8n lists only the tools of GRANTED scopes,
// mcp.service.js getAllowedToolNames). Real n8n, 16 Dec 2026: StarkLLM asked for workflow:list/create/update/delete/
// activate/deactivate, names n8n does not have, so the grant was read + execute only and every write tool was hidden.
// Each tool: n8n's name first, then older fine-grained names, used only when n8n lists them in scopes_supported and
// not n8n's name. Never credential:*, project:*, agent:*. With scopes_supported only scopes of that list are asked for.
//   workflow:read     search_workflows, get_workflow_details, search_nodes, get_node_types, get_workflow_sdk_reference,
//                     validate_workflow, prepare_workflow_pin_data
//   workflow:write    create_workflow_from_code, update_workflow, archive_workflow, restore_workflow_version,
//                     publish_workflow, unpublish_workflow
//   workflow:execute  execute_workflow, test_workflow
//   execution:read    get_workflow_execution, search_workflow_executions
const SCOPE_OF = {
  search_workflows: ['workflow:read', 'workflow:list'],
  get_workflow_details: ['workflow:read'],
  prepare_workflow_pin_data: ['workflow:read'],
  get_workflow_sdk_reference: ['workflow:read'],
  search_nodes: ['workflow:read'],
  get_node_types: ['workflow:read'],
  validate_workflow: ['workflow:read'],
  create_workflow_from_code: ['workflow:write', 'workflow:create'],
  update_workflow: ['workflow:write', 'workflow:update'],
  restore_workflow_version: ['workflow:write', 'workflow:update'],
  archive_workflow: ['workflow:write', 'workflow:delete'],
  publish_workflow: ['workflow:write', 'workflow:activate'],
  unpublish_workflow: ['workflow:write', 'workflow:deactivate'],
  test_workflow: ['workflow:execute'],
  execute_workflow: ['workflow:execute'],
  get_workflow_execution: ['execution:read'],
  search_workflow_executions: ['execution:read'],
};
// the scopes that let StarkLLM change workflows (n8n's name and the older ones)
const WRITE_SCOPES = ['workflow:write', 'workflow:create', 'workflow:update', 'workflow:delete', 'workflow:activate', 'workflow:deactivate'];

// an error with only a code (n8n.js and the Settings page put it in words)
class OAuthError extends Error {
  constructor(code, named = '') { super(code); this.code = code; this.named = named; } // named: the other origin n8n gave for itself
}

// supported: n8n's scopes_supported (or null): per tool n8n's name when listed, else an older name n8n lists
function scopesFor(tools, supported) {
  const listed = Array.isArray(supported) && supported.length ? supported : null;
  const want = [];
  for (const t of tools || []) {
    for (const n of t.needs || []) {
      const names = (SCOPE_OF[n] || []).filter((s) => !FORBIDDEN_SCOPE.test(s));
      const s = listed ? names.find((x) => listed.includes(x)) : names[0];
      if (s && !want.includes(s)) want.push(s);
    }
  }
  return want;
}

// the scopes asked for that n8n did not grant: the token answer's "scope" (RFC 6749 5.1) against what was asked.
// No "scope" in the answer: n8n granted what was asked (-> []). Only scope names, never a token.
function missingScopes(asked, granted) {
  if (typeof granted !== 'string' || !granted.trim()) return [];
  const got = new Set(granted.split(/\s+/).filter(Boolean));
  return (asked || []).filter((s) => !got.has(s)).map(String).filter((s) => /^[a-z]{1,30}:[a-z]{1,30}$/.test(s));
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
  try { u = new URL(String(address)); } catch { throw new OAuthError('oauth-unavailable'); }
  const b = new URL(base);
  if ((u.protocol !== 'http:' && u.protocol !== 'https:') || u.username || u.password || !sameOrigin(u, b)) {
    throw new OAuthError('oauth-other-origin', /^https?:$/.test(u.protocol) ? u.origin.slice(0, 200) : '');
  }
  return `${b.origin}${u.pathname}${u.search}`;
}

async function getJson(fetchFn, url) {
  const res = await fetchFn(url, { method: 'GET', headers: { Accept: 'application/json' }, redirect: 'error', signal: AbortSignal.timeout(15000) });
  if (!res.ok) return { status: res.status, json: null };
  try { return { status: res.status, json: JSON.parse(await res.text()) }; } catch { return { status: res.status, json: null }; }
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
    throw new OAuthError(isConnectionError(e) ? 'unreachable' : 'unexpected');
  }
  let json = null;
  try { json = JSON.parse(await res.text()); } catch { /* not JSON */ }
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
  let odd = false; // an error that is not a missing answer
  for (const url of candidates) {
    let r;
    try { r = await getJson(fetchFn, url); } catch (e) { if (!isConnectionError(e)) odd = true; continue; }
    reached = true;
    if (r.json && r.json.authorization_endpoint && r.json.token_endpoint) { meta = r.json; break; }
  }
  if (!meta) throw new OAuthError(reached ? 'oauth-unavailable' : odd ? 'unexpected' : 'unreachable');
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
      try { u = new URL(req.url, `http://127.0.0.1:${port}`); } catch { u = null; }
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
const goodToken = (s) => typeof s === 'string' && s.length > 0 && s.length <= 8000 && /^[\x21-\x7e]+$/.test(s); // what a header can carry

// -> { clientId, refreshToken, access: { token, expiresAt }, endpoints, scopes, missingScopes }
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
    return { clientId, refreshToken: r.json.refresh_token, access: accessOf(r.json, now), endpoints, scopes, missingScopes: missingScopes(scopes, r.json.scope) };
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
    try { stored = await store.get(REFRESH_KEY); } catch { throw new OAuthError('secrets'); }
    if (!stored) throw new OAuthError('signin-needed');
    const form = { grant_type: 'refresh_token', refresh_token: stored, client_id: clientId };
    if (endpoints.resource) form.resource = endpoints.resource;
    const r = await postForm(fetchFn, endpoints.token, form);
    if (r.status >= 400 && r.status < 500) { current = null; throw new OAuthError('signin-needed'); }
    if (r.status >= 400 || !r.json || !goodToken(r.json.access_token)) throw new OAuthError('n8n-error');
    // n8n may rotate the refresh token: the new one replaces the old
    if (goodToken(r.json.refresh_token) && r.json.refresh_token !== stored) {
      try { await store.set(REFRESH_KEY, r.json.refresh_token); } catch { log('n8n: the renewed sign-in could not be saved; the next restart may ask for a sign-in'); }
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
  const send = (url, init, token) => fetchFn(url, { ...init, headers: { ...(init && init.headers), Authorization: `Bearer ${token}` } });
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
  } catch {
    return false;
  }
}

module.exports = {
  CLIENT_KEY, REFRESH_KEY, SIGNIN_MS, SCOPE_OF, WRITE_SCOPES, OAuthError, scopesFor, missingScopes, sameOrigin, onBase, discover, startCallback, signIn, createTokenKeeper, authFetch, revoke,
};

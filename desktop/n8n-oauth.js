// The sign-in to the user's own n8n with OAuth (issue #577; docs/connections.md, "n8n"), instead of the static MCP access
// token. n8n's static token stops working when n8n restarts; an OAuth refresh token is kept in n8n's database and
// survives the restart, so StarkLLM gets a new access token by itself. No Electron here: tested in
// desktop/test/n8n-oauth.test.js against a stand-in for n8n (testdata/fake-n8n-mcp.js).
//
// What the user can rely on:
//  * authorization code flow with PKCE (S256 only) and a random state; the code comes back to a one-time listener on
//    127.0.0.1 (loopback only, never another interface), on one path, and only with the right state;
//  * every address of the sign-in (metadata, authorize, token, registration, revocation, issuer, resource) must be on the
//    same origin as the n8n address the user's rules allowed (n8n-core.js checkAddress); anything else is refused, so a
//    code or a token is never sent to another host;
//  * StarkLLM registers itself as a public client (no client secret) and asks only for the workflow and execution
//    scopes its tools use; the user sees and can narrow them on n8n's consent page;
//  * the refresh token is kept where every secret of a connection is kept (secret-store.js); the access token is only in
//    memory. Neither is ever part of an error, a log line or a result: errors carry a code only.
const crypto = require('crypto');
const http = require('http');

const CALLBACK_PATH = '/n8n-callback';
const SIGN_IN_MS = 5 * 60 * 1000; // the user signs in to n8n in the browser
const HTTP_SECONDS = 20;
const EARLY_MS = 60 * 1000; // a new access token this long before the old one ends
// the scopes the tools of n8n-core.js use (n8n's TOOLS_BY_SCOPE: workflow:read/write/execute, execution:read); an older
// n8n named them per action (workflow:list, workflow:activate, …): every workflow:* and execution:* it offers then
const WANTED_SCOPES = ['workflow:read', 'workflow:write', 'workflow:execute', 'execution:read'];
const SCOPE_RE = /^(workflow|execution):[A-Za-z*]{1,40}$/;
const CLIENT_ID_RE = /^[\x21-\x7e]{1,200}$/;
const REDIRECT_RE = /^http:\/\/127\.0\.0\.1:(\d{1,5})\/n8n-callback$/;

// an error of the sign-in: the message is the code, nothing of the server's answer and never a token
class OAuthError extends Error {
  constructor(code) { super(code); this.code = code; }
}
const fail = (code) => { throw new OAuthError(code); };

const b64url = (buf) => buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
function pkce() {
  const verifier = b64url(crypto.randomBytes(48)); // 64 characters (RFC 7636: 43 to 128)
  return { verifier, challenge: b64url(crypto.createHash('sha256').update(verifier).digest()), method: 'S256' };
}
const randomState = () => b64url(crypto.randomBytes(24));
function sameText(a, b) {
  const x = Buffer.from(String(a || ''));
  const y = Buffer.from(String(b || ''));
  return x.length === y.length && x.length > 0 && crypto.timingSafeEqual(x, y);
}

// an address of the sign-in: an http(s) URL on the origin of n8n, without a name and password -> its href, else null
function onOrigin(value, base) {
  if (typeof value !== 'string' || !value || value.length > 2000) return null;
  try {
    const u = new URL(value);
    const b = new URL(base);
    if ((u.protocol !== 'http:' && u.protocol !== 'https:') || u.username || u.password || u.origin !== b.origin) return null;
    return u.href;
  } catch (e) {
    return null;
  }
}

async function readJson(res) {
  try { return JSON.parse(await res.text()); } catch (e) { return null; }
}

function withTimeout(opts, seconds = HTTP_SECONDS) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), seconds * 1000);
  return { opts: { ...opts, signal: ctrl.signal, redirect: 'error' }, done: () => clearTimeout(timer) };
}

async function getJson(fetchFn, url) {
  const w = withTimeout({ method: 'GET', headers: { Accept: 'application/json' } });
  try {
    const res = await fetchFn(url, w.opts);
    if (!res.ok) return null;
    const j = await readJson(res);
    return j && typeof j === 'object' && !Array.isArray(j) ? j : null;
  } finally {
    w.done();
  }
}

async function postForm(fetchFn, url, fields) {
  const body = new URLSearchParams(Object.entries(fields).filter(([, v]) => v !== undefined && v !== null && v !== '')).toString();
  const w = withTimeout({ method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json' }, body });
  try {
    const res = await fetchFn(url, w.opts);
    return { status: res.status, ok: res.ok, json: await readJson(res) };
  } finally {
    w.done();
  }
}

// ── what n8n says about its sign-in (RFC 9728 protected resource, RFC 8414 authorization server) ──
// base: the n8n address (n8n-core.js checkAddress base); endpoint: its MCP address. -> the checked metadata, or throws
// 'oauth-unsupported' (no OAuth, no PKCE S256, no registration) or 'oauth-foreign' (an address on another origin).
async function discover({ base, endpoint, fetchFn }) {
  const origin = new URL(base).origin;
  const mcpPath = new URL(endpoint).pathname;
  const basePath = new URL(base).pathname.replace(/\/+$/, '');
  const uniq = (list) => [...new Set(list)];
  let prm = null;
  for (const url of uniq([`${origin}/.well-known/oauth-protected-resource${mcpPath}`, `${base}/.well-known/oauth-protected-resource${mcpPath.slice(basePath.length)}`, `${origin}/.well-known/oauth-protected-resource`])) {
    prm = await getJson(fetchFn, url);
    if (prm) break;
  }
  let resource = endpoint;
  let issuer = base;
  if (prm) {
    if (prm.resource !== undefined) resource = onOrigin(prm.resource, base) || fail('oauth-foreign');
    const servers = Array.isArray(prm.authorization_servers) ? prm.authorization_servers : [];
    if (servers.length) issuer = onOrigin(servers[0], base) || fail('oauth-foreign');
  }
  const iu = new URL(issuer);
  const ipath = iu.pathname.replace(/\/+$/, '');
  let meta = null;
  for (const url of uniq([`${iu.origin}/.well-known/oauth-authorization-server${ipath}`, `${iu.origin}${ipath}/.well-known/oauth-authorization-server`])) {
    meta = await getJson(fetchFn, url);
    if (meta) break;
  }
  if (!meta) fail('oauth-unsupported');
  const methods = Array.isArray(meta.code_challenge_methods_supported) ? meta.code_challenge_methods_supported : [];
  if (!methods.includes('S256')) fail('oauth-unsupported');
  const grants = Array.isArray(meta.grant_types_supported) ? meta.grant_types_supported : ['authorization_code', 'refresh_token'];
  if (!grants.includes('authorization_code') || !grants.includes('refresh_token')) fail('oauth-unsupported');
  if (!meta.registration_endpoint) fail('oauth-unsupported'); // StarkLLM registers itself; there is no client to paste
  const out = {
    issuer: meta.issuer === undefined ? '' : (onOrigin(meta.issuer, base) ? String(meta.issuer) : fail('oauth-foreign')),
    authorize: onOrigin(meta.authorization_endpoint, base) || fail(meta.authorization_endpoint ? 'oauth-foreign' : 'oauth-unsupported'),
    token: onOrigin(meta.token_endpoint, base) || fail(meta.token_endpoint ? 'oauth-foreign' : 'oauth-unsupported'),
    register: onOrigin(meta.registration_endpoint, base) || fail('oauth-foreign'),
    revoke: meta.revocation_endpoint === undefined ? '' : (onOrigin(meta.revocation_endpoint, base) || fail('oauth-foreign')),
    issParameter: meta.authorization_response_iss_parameter_supported === true,
    resource,
  };
  const offered = [prm && prm.scopes_supported, meta.scopes_supported].find((s) => Array.isArray(s) && s.length);
  const scopes = offered ? offered.filter((s) => typeof s === 'string' && SCOPE_RE.test(s)) : [];
  out.scope = (scopes.length ? scopes : WANTED_SCOPES).filter((s, k, a) => a.indexOf(s) === k).join(' ');
  return out;
}

// dynamic client registration (RFC 7591): a public client with one loopback redirect -> client_id
async function register({ meta, redirectUri, fetchFn }) {
  const w = withTimeout({
    method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ client_name: 'StarkLLM', redirect_uris: [redirectUri], grant_types: ['authorization_code', 'refresh_token'], response_types: ['code'], token_endpoint_auth_method: 'none', scope: meta.scope }),
  });
  try {
    const res = await fetchFn(meta.register, w.opts);
    const j = res.ok ? await readJson(res) : null;
    const id = j && typeof j.client_id === 'string' ? j.client_id : '';
    if (!CLIENT_ID_RE.test(id)) fail('oauth-failed');
    return id;
  } finally {
    w.done();
  }
}

// a token answer -> { access, refresh, expiresAt } (refresh may be '' on a refresh that does not rotate)
function readTokens(json, now) {
  const j = json && typeof json === 'object' ? json : {};
  const access = typeof j.access_token === 'string' ? j.access_token : '';
  if (!access || access.length > 8000 || /[\s\u0000-\u001f]/.test(access)) fail('oauth-failed');
  if (j.token_type !== undefined && String(j.token_type).toLowerCase() !== 'bearer') fail('oauth-failed');
  const refresh = typeof j.refresh_token === 'string' && j.refresh_token.length <= 8000 && !/[\s\u0000-\u001f]/.test(j.refresh_token) ? j.refresh_token : '';
  const secs = Number(j.expires_in);
  return { access, refresh, expiresAt: Number.isFinite(secs) && secs > 0 ? now() + secs * 1000 : 0, scope: typeof j.scope === 'string' ? j.scope.slice(0, 500) : '' };
}

// ── the one-time listener for the browser's redirect, on 127.0.0.1 only ──
const PAGE = (text, dir) => `<!doctype html><html dir="${dir === 'rtl' ? 'rtl' : 'ltr'}"><head><meta charset="utf-8"><title>StarkLLM</title></head>`
  + `<body style="font-family:system-ui,sans-serif;max-width:36rem;margin:4rem auto;padding:0 1rem"><p>${String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)}</p></body></html>`;

function listenLoopback({ port = 0, pages = {}, dir = 'ltr' } = {}) {
  let settle = null;
  let expected = '';
  const waiting = new Promise((resolve) => { settle = resolve; });
  const server = http.createServer((req, res) => {
    const send = (status, text) => {
      res.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'", 'X-Content-Type-Options': 'nosniff' });
      res.end(PAGE(text, dir));
    };
    let u;
    try { u = new URL(req.url, 'http://127.0.0.1'); } catch (e) { send(400, pages.failed || 'StarkLLM: the sign-in to n8n did not work.'); return; }
    if (req.method !== 'GET' || u.pathname !== CALLBACK_PATH) { res.writeHead(404); res.end(); return; }
    const q = u.searchParams;
    // a request without the right state is not the answer of this sign-in (another page can reach 127.0.0.1 too)
    if (!expected || !sameText(q.get('state'), expected)) { send(400, pages.failed || 'StarkLLM: the sign-in to n8n did not work.'); return; }
    const error = q.get('error');
    const code = q.get('code');
    send(error || !code ? 400 : 200, error || !code ? (pages.failed || 'StarkLLM: the sign-in to n8n did not work.') : (pages.done || 'StarkLLM: the sign-in to n8n is done.'));
    expected = ''; // one answer only
    settle({ code: error ? '' : String(code || ''), error: error ? String(error).slice(0, 60) : (code ? '' : 'no-code'), iss: q.get('iss') });
  });
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => {
      server.removeListener('error', reject);
      const redirectUri = `http://127.0.0.1:${server.address().port}${CALLBACK_PATH}`;
      resolve({
        redirectUri,
        // the answer with this state, or 'oauth-timeout' / 'oauth-cancelled'
        wait(state, ms, signal) {
          expected = state;
          return new Promise((res, rej) => {
            const timer = setTimeout(() => rej(new OAuthError('oauth-timeout')), ms);
            const onAbort = () => { clearTimeout(timer); rej(new OAuthError('oauth-cancelled')); };
            if (signal) { if (signal.aborted) { onAbort(); return; } signal.addEventListener('abort', onAbort, { once: true }); }
            waiting.then((r) => { clearTimeout(timer); if (signal) signal.removeEventListener('abort', onAbort); res(r); });
          });
        },
        close: () => new Promise((r) => { server.close(() => r()); server.closeAllConnections && server.closeAllConnections(); }),
      });
    });
  });
}

// ── the sign-in ──
// saved: { clientId, redirectUri, issuer } of an earlier sign-in (the same client is used again when its port is free)
// openBrowser(url): opens n8n's authorize page in the user's browser. -> { client, tokens, meta }
async function signIn({ base, endpoint, fetchFn, openBrowser, saved = null, timeoutMs = SIGN_IN_MS, signal = null, pages, dir, now = Date.now }) {
  const meta = await discover({ base, endpoint, fetchFn });
  const reuse = saved && CLIENT_ID_RE.test(String(saved.clientId || '')) && REDIRECT_RE.test(String(saved.redirectUri || '')) && saved.issuer === (meta.issuer || base) ? saved : null;
  let listener;
  try {
    listener = await listenLoopback({ port: reuse ? Number(REDIRECT_RE.exec(reuse.redirectUri)[1]) : 0, pages, dir });
  } catch (e) {
    listener = await listenLoopback({ port: 0, pages, dir }); // the port of the last time is taken: a new client
  }
  try {
    const sameRedirect = reuse && listener.redirectUri === reuse.redirectUri;
    const clientId = sameRedirect ? reuse.clientId : await register({ meta, redirectUri: listener.redirectUri, fetchFn });
    const pk = pkce();
    const state = randomState();
    const q = new URLSearchParams({ response_type: 'code', client_id: clientId, redirect_uri: listener.redirectUri, code_challenge: pk.challenge, code_challenge_method: 'S256', state });
    if (meta.scope) q.set('scope', meta.scope);
    q.set('resource', meta.resource);
    const url = `${meta.authorize}${meta.authorize.includes('?') ? '&' : '?'}${q.toString()}`;
    if (signal && signal.aborted) fail('oauth-cancelled');
    const answer = listener.wait(state, timeoutMs, signal); // armed before the browser can answer
    answer.catch(() => {});
    await openBrowser(url);
    const r = await answer;
    if (r.error) fail(r.error === 'access_denied' ? 'oauth-denied' : 'oauth-failed');
    // RFC 9207: the answer names the server that gave it (a mix-up of servers is refused)
    if (r.iss !== null && r.iss !== undefined ? r.iss !== (meta.issuer || r.iss) : meta.issParameter) fail('oauth-failed');
    const t = await postForm(fetchFn, meta.token, { grant_type: 'authorization_code', code: r.code, redirect_uri: listener.redirectUri, client_id: clientId, code_verifier: pk.verifier, resource: meta.resource });
    if (!t.ok) fail('oauth-failed');
    const tokens = readTokens(t.json, now);
    if (!tokens.refresh) fail('oauth-unsupported'); // without a refresh token it would stop at the next restart again
    return { client: { clientId, redirectUri: listener.redirectUri, issuer: meta.issuer || base }, tokens, meta };
  } finally {
    await listener.close();
  }
}

// ── the access token of a connection: from the refresh token, again when it ends or n8n refuses it ──
// loadRefresh/saveRefresh: the secret store (saveRefresh(null) forgets it). n8n gives a new refresh token on every
// refresh (rotation): it is saved before the new access token is used.
function createTokenSource({ meta, clientId, fetchFn, loadRefresh, saveRefresh, initial = null, now = Date.now, onSaveError = () => {} }) {
  let access = initial ? initial.access : '';
  let expiresAt = initial ? initial.expiresAt : 0;
  let refreshMem = initial ? initial.refresh : '';
  let running = null;
  async function refresh() {
    if (running) return running;
    running = (async () => {
      const rt = refreshMem || (await loadRefresh());
      if (!rt) fail('oauth-expired');
      const t = await postForm(fetchFn, meta.token, { grant_type: 'refresh_token', refresh_token: rt, client_id: clientId, resource: meta.resource });
      if (!t.ok) {
        const err = t.json && typeof t.json.error === 'string' ? t.json.error : '';
        // n8n no longer knows the grant (revoked in n8n, or its database was reset): sign in again
        if (t.status === 401 || (t.status === 400 && ['invalid_grant', 'invalid_client', 'unauthorized_client'].includes(err))) {
          refreshMem = '';
          access = '';
          try { await saveRefresh(null); } catch (e) { onSaveError(); }
          fail('oauth-expired');
        }
        throw new Error(`HTTP ${t.status}`); // n8n-error, as for every other answer of n8n
      }
      const tok = readTokens(t.json, now);
      if (tok.refresh && tok.refresh !== rt) {
        refreshMem = tok.refresh;
        try { await saveRefresh(tok.refresh); } catch (e) { onSaveError(); } // kept in memory for this run
      } else {
        refreshMem = rt;
      }
      access = tok.access;
      expiresAt = tok.expiresAt;
      return access;
    })();
    try { return await running; } finally { running = null; }
  }
  return {
    async token() {
      if (access && (!expiresAt || expiresAt - now() > EARLY_MS)) return access;
      return refresh();
    },
    invalidate(seen) { if (access === seen) access = ''; },
    currentRefresh: async () => refreshMem || (await loadRefresh()),
  };
}

// a fetch that sends the access token and, when n8n refuses it (401: n8n restarted), gets a new one and tries once more
function authFetch(fetchFn, source) {
  const withAuth = (opts, tok) => ({ ...opts, headers: { ...((opts && opts.headers) || {}), Authorization: `Bearer ${tok}` } });
  return async (url, opts = {}) => {
    const tok = await source.token();
    const res = await fetchFn(url, withAuth(opts, tok));
    if (res.status !== 401) return res;
    source.invalidate(tok);
    return fetchFn(url, withAuth(opts, await source.token()));
  };
}

// at disconnect: n8n forgets the refresh token (RFC 7009); a failure changes nothing for the user
async function revoke({ meta, clientId, token, fetchFn }) {
  if (!meta || !meta.revoke || !token) return false;
  try {
    const r = await postForm(fetchFn, meta.revoke, { token, token_type_hint: 'refresh_token', client_id: clientId });
    return r.ok;
  } catch (e) {
    return false;
  }
}

// the saved client of n8n.json, checked -> it or null
function cleanClient(c) {
  if (!c || typeof c !== 'object') return null;
  const clientId = String(c.clientId || '');
  const redirectUri = String(c.redirectUri || '');
  const issuer = String(c.issuer || '');
  if (!CLIENT_ID_RE.test(clientId) || !REDIRECT_RE.test(redirectUri) || issuer.length > 500) return null;
  return { clientId, redirectUri, issuer };
}

module.exports = {
  OAuthError, CALLBACK_PATH, WANTED_SCOPES, SIGN_IN_MS, pkce, discover, register, readTokens, listenLoopback, signIn, createTokenSource, authFetch, revoke, cleanClient, onOrigin,
};

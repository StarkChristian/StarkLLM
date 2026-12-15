// The n8n connection in the desktop app (docs/connections.md, "n8n"): Settings › Local Tools › n8n keeps the address
// (n8n.json in the profile folder) and the access token (Windows Credential Manager, like every secret of a connection;
// secret-store.js), connects to n8n's own MCP server, and runs the calls of the chat (mcp.js sends ext__n8n__* here).
// The rules are in n8n-core.js. The token is never written to a log, a settings file or a result.
// Or, instead of the token, the sign-in with n8n (OAuth with PKCE, n8n-oauth.js; #577): its refresh token is a secret of
// the connection like the token, and it keeps the connection working after n8n restarts.
const { app, shell } = require('electron');
const fs = require('fs');
const path = require('path');
const client = require('./mcp-client');
const core = require('./n8n-core');
const oauth = require('./n8n-oauth');
const { getShared } = require('./netguard');
const i18n = require('./i18n');

const { t } = i18n;

const SECRET_KEY = 'n8n/mcp-token'; // secret-store.js takes only "<id>/<field>"
const REFRESH_KEY = 'n8n/oauth-refresh'; // the refresh token of the sign-in with n8n
let secrets = () => null; // secret-store.js, set by mcp.js configure
let isOffline = () => false;
let ownPorts = () => [];
let log = () => {};
let state = { conn: null, connector: null, tools: [], server: null, error: '', base: '' };
let oauthLive = null; // { meta, clientId, source } of the connection signed in with n8n
let signing = null; // the AbortController of a sign-in in the browser
let openBrowser = (url) => shell.openExternal(url);

const configFile = () => path.join(app.getPath('userData'), 'n8n.json');
const backupDir = () => path.join(app.getPath('userData'), 'n8n-backups');
let backups = null;
const backupStore = () => backups || (backups = core.createBackups({ dir: backupDir() }));

function readConfig() {
  try {
    const c = JSON.parse(fs.readFileSync(configFile(), 'utf8'));
    if (!c || typeof c !== 'object') return null;
    const signIn = oauth.cleanClient(c.oauth);
    // auth: 'token' (the static MCP token; also every n8n.json from before 2.8.2) or 'oauth' (signed in with n8n)
    return { url: String(c.url || ''), hosts: core.cleanHosts(c.hosts), auth: c.auth === 'oauth' && signIn ? 'oauth' : 'token', oauth: signIn };
  } catch (e) {
    return null;
  }
}

function writeConfig(c) {
  const file = configFile();
  const signedIn = oauth.cleanClient(c.oauth);
  // the client id and its loopback address are not secret (a public client); the refresh token is in the secret store
  const body = { url: c.url, hosts: core.cleanHosts(c.hosts) };
  if (signedIn) { body.auth = c.auth === 'oauth' ? 'oauth' : 'token'; body.oauth = signedIn; }
  fs.writeFileSync(`${file}.tmp`, JSON.stringify(body, null, 1));
  fs.renameSync(`${file}.tmp`, file);
}

// an error of the connection -> a code the Settings page puts in words (no token, no answer text of the server)
function errorCode(e) {
  if (e && typeof e.code === 'string' && (/^oauth-[a-z]+$/.test(e.code) || e.code === 'secrets')) return e.code; // n8n-oauth.js: a code only
  const m = String((e && e.message) || e || '');
  if (/HTTP 40[13]/.test(m)) return 'unauthorized';
  if (/HTTP 404|HTTP 405/.test(m)) return 'no-mcp';
  if (/offline/i.test(m)) return 'offline';
  if (/HTTP \d+/.test(m)) return 'n8n-error';
  return 'unreachable';
}

function stop() {
  state = { conn: null, connector: null, tools: [], server: null, error: '', base: '' };
  oauthLive = null;
}

const purposeOf = (addr) => (addr.zone === 'this_pc' ? 'n8n on this PC' : addr.zone === 'lan' ? 'n8n on the home network' : 'n8n on a host you added');
const netFetch = (addr) => getShared().wrapFetch(fetch, 'mcp', purposeOf(addr));

// signedIn: the tokens of a sign-in that just ended (the access token is used at once, not fetched again)
async function connect(signedIn = null) {
  stop();
  const cfg = readConfig();
  if (!cfg) return { error: 'not-set' };
  if (isOffline()) { state.error = 'offline'; return { error: 'offline' }; }
  const addr = core.checkAddress(cfg.url, { hosts: cfg.hosts, ownPorts: ownPorts() });
  if (addr.error) { state.error = addr.error; return { error: addr.error }; }
  const store = secrets();
  let conn;
  let live = null;
  if (cfg.auth === 'oauth') {
    if (!store) { state.error = 'secrets'; return { error: 'secrets' }; }
    try {
      const meta = signedIn ? signedIn.meta : await oauth.discover({ base: addr.base, endpoint: addr.endpoint, fetchFn: netFetch(addr) });
      const source = oauth.createTokenSource({
        meta, clientId: cfg.oauth.clientId, fetchFn: netFetch(addr), initial: signedIn ? signedIn.tokens : null,
        loadRefresh: async () => {
          try { return await store.get(REFRESH_KEY); } catch (e) { const x = new Error('secrets'); x.code = 'secrets'; throw x; }
        },
        saveRefresh: (v) => (v ? store.set(REFRESH_KEY, v) : store.remove(REFRESH_KEY)),
        onSaveError: () => log('n8n: the new sign-in could not be saved in the secret store; it lasts until StarkLLM closes'),
      });
      live = { meta, clientId: cfg.oauth.clientId, source };
      conn = new client.HttpConnection({ url: addr.endpoint, checked: true, fetchFn: oauth.authFetch(netFetch(addr), source) });
    } catch (e) {
      state.error = errorCode(e);
      log(`n8n did not connect: ${state.error}`);
      return { error: state.error };
    }
  } else {
    let token = null;
    try { token = store ? await store.get(SECRET_KEY) : null; } catch (e) { state.error = 'secrets'; return { error: 'secrets' }; }
    if (!token) { state.error = 'no-token'; return { error: 'no-token' }; }
    conn = new client.HttpConnection({ url: addr.endpoint, checked: true, headers: { Authorization: `Bearer ${token}` }, fetchFn: netFetch(addr) });
  }
  try {
    const r = await client.connect(conn);
    if (isOffline()) throw new Error('offline');
    state = {
      conn, base: addr.base, server: r.server, error: '',
      tools: core.toolsFor(r.raw.map((t) => ({ name: t.name, description: t.description, inputSchema: t.inputSchema }))),
      connector: core.createConnector({ conn, backups: backupStore(), base: addr.base }),
    };
    oauthLive = live;
    if (!state.tools.length) { state.error = 'no-tools'; return { error: 'no-tools' }; }
    log(`n8n connected (${addr.zone}${live ? ', signed in' : ''}): ${state.tools.length} tools`);
    return { ok: true };
  } catch (e) {
    state.error = errorCode(e);
    log(`n8n did not connect: ${state.error}`);
    return { error: state.error };
  }
}

function view() {
  const cfg = readConfig();
  let count = 0;
  try { count = backupStore().list().length; } catch (e) { /* no folder yet */ }
  return {
    url: (cfg && cfg.url) || core.DEFAULT_URL, hosts: (cfg && cfg.hosts) || [], configured: Boolean(cfg),
    auth: cfg ? cfg.auth : '', signingIn: Boolean(signing),
    connected: Boolean(state.connector), error: state.error, server: state.server,
    tools: state.tools.map((t) => ({ name: t.name, tier: t.tier, mode: t.mode })), backups: count, keep: core.KEEP, offline: isOffline(),
  };
}

// ── for mcp.js: the tools of the chat ──
const PREFIX = `ext__${core.SERVER_ID}__`;
const owns = (name) => String(name || '').startsWith(PREFIX);
const toolOf = (name) => (owns(name) ? state.tools.find((t) => PREFIX + t.name === name) || null : null);

function enabledTools() {
  if (!state.connector || isOffline()) return [];
  return state.tools.map((t) => ({ name: PREFIX + t.name, description: `${t.description} (tool of your n8n)`.slice(0, 590), parameters: t.parameters, roots: [] }));
}

// Without a question: every "auto" tool, unless content of another source (documents, mails, web pages, another
// connection) is in this chat: then a tool that changes or runs asks with the second tick, like every connection
// (tool-policy.js). Activate and delete always wait for the yes in the chat.
function decide(tool, policy, chatId) {
  const tier = tool.tier === 'read' ? 'read' : 'write';
  const c = policy.check({ serverId: core.SERVER_ID, tool: tool.name, tier, chatId });
  const others = tier === 'write' && c.needsCheck;
  const auto = tool.mode === 'auto' && !others;
  // n8n's own answers do not count here (the user chose to work in n8n); content of other sources does
  return { auto, needsCheck: others, taintedBy: c.taintedBy };
}

function check(name, chatId, content, policy, sourceName) {
  const tool = toolOf(name);
  if (!tool) return { error: state.connector ? 'tool-off' : 'not-running' };
  if (content === true) policy.noteResult({ chatId, untrusted: true, server: sourceName, tool: 'StarkLLM' });
  const d = decide(tool, policy, chatId);
  return {
    ok: true, tier: tool.tier, server: 'n8n', roots: [], fill: null,
    sessionAllowed: d.auto, ask: !d.auto, canAllowSession: false, needsCheck: d.needsCheck, taintedBy: d.taintedBy,
    n8n: { mode: tool.mode, action: tool.name },
  };
}

// one call: an "auto" tool runs by itself; a "confirm" tool only after the user's yes in the chat (approval.confirmed)
async function call(name, args, approval, policy, sourceName) {
  const tool = toolOf(name);
  if (!tool) return { error: state.connector ? 'tool-off' : 'not-running' };
  if (isOffline()) return { error: 'offline' };
  const a = approval && typeof approval === 'object' ? approval : {};
  if (a.content === true) policy.noteResult({ chatId: a.chatId, untrusted: true, server: sourceName, tool: 'StarkLLM' });
  const d = decide(tool, policy, a.chatId);
  const base = { server: 'n8n', serverId: core.SERVER_ID, tool: tool.name, tier: tool.tier, args };
  if (!d.auto && a.confirmed !== true) { policy.audit({ ...base, outcome: 'refused', error: 'needs-approval' }); return { error: 'needs-approval' }; }
  if (d.needsCheck && a.checked !== true) { policy.audit({ ...base, outcome: 'refused', error: 'needs-check' }); return { error: 'needs-check' }; }
  const connector = state.connector;
  log(`n8n call: ${tool.name}`);
  const t0 = Date.now();
  try {
    const r = await connector.run(tool.name, args);
    policy.audit({ ...base, resultBytes: Buffer.byteLength(r.text, 'utf8'), ms: Date.now() - t0, auto: d.auto && a.confirmed !== true, outcome: r.error ? 'error' : 'ok' });
    // what n8n returns (names, parameters, the output of a run) is data of another source
    policy.noteResult({ chatId: a.chatId, untrusted: true, server: 'n8n', serverId: core.SERVER_ID, tool: tool.name });
    return { ok: true, result: r.text, tier: tool.tier, n8n: { verified: Boolean(r.verified), needsInput: Boolean(r.needsInput), backupId: r.backupId || '', workflowId: r.workflowId || '', action: tool.name } };
  } catch (e) {
    policy.audit({ ...base, outcome: 'error', error: e.message, ms: Date.now() - t0 });
    const code = errorCode(e);
    if (code === 'unauthorized' || code === 'oauth-expired') state.error = code;
    // code: the chat card says it in the user's language (Topol, 11 Dec 2026: this line was English in the German app)
    return { error: 'failed', code, message: `n8n: ${code === 'unreachable' ? 'no answer (is n8n running?)' : String(e.message || e).slice(0, 200)}` };
  }
}

// The address of the Settings page: the URL field, or the JSON n8n shows under "Connect a client" pasted into it
// -> { addr, hosts, pasted } or { error }
function addressFrom(i) {
  const hosts = core.cleanHosts(i.hosts);
  const pasted = core.fromPasted(i.url) || core.fromPasted(i.token);
  if (pasted && pasted.error) return { error: pasted.error };
  const url = (pasted ? pasted.url : String(i.url || '').trim()) || core.DEFAULT_URL;
  const addr = core.checkAddress(url, { hosts, ownPorts: ownPorts() });
  if (addr.error) return { error: addr.error };
  return { addr, hosts, pasted };
}

// forget the sign-in with n8n: n8n is asked to forget the refresh token too (only n8n's own revocation address, on the
// origin of n8n; when n8n does not answer, nothing changes for the user), then it leaves the secret store
async function forgetSignIn(cfg) {
  const store = secrets();
  let token = null;
  try { token = store ? await store.get(REFRESH_KEY) : null; } catch (e) { /* nothing kept */ }
  if (token && cfg && cfg.oauth && !isOffline()) {
    let meta = oauthLive && oauthLive.meta;
    const addr = core.checkAddress(cfg.url, { hosts: cfg.hosts, ownPorts: ownPorts() });
    if (!addr.error) {
      try { if (!meta) meta = await oauth.discover({ base: addr.base, endpoint: addr.endpoint, fetchFn: netFetch(addr) }); } catch (e) { meta = null; }
      if (meta && await oauth.revoke({ meta, clientId: cfg.oauth.clientId, token, fetchFn: netFetch(addr) })) log('n8n: the sign-in was revoked in n8n');
    }
  }
  try { if (store) await store.remove(REFRESH_KEY); } catch (e) { /* nothing kept */ }
}

// the sign-in with n8n in the user's browser: n8n's own page asks the user to allow StarkLLM
async function signIn(input) {
  if (signing) return { ...view(), error: 'oauth-busy' };
  if (isOffline()) return { ...view(), error: 'offline' };
  const a = addressFrom(input && typeof input === 'object' ? input : {});
  if (a.error) return { ...view(), error: a.error };
  const store = secrets();
  if (!store) return { ...view(), error: 'secrets' };
  const old = readConfig();
  const sameN8n = old && old.url === a.addr.base;
  const ctrl = new AbortController();
  signing = ctrl;
  try {
    log(`n8n sign-in started (${a.addr.zone})`);
    const r = await oauth.signIn({
      base: a.addr.base, endpoint: a.addr.endpoint, fetchFn: netFetch(a.addr), signal: ctrl.signal,
      saved: sameN8n ? old.oauth : null,
      // only n8n's own sign-in page: discover() refused every address on another origin
      openBrowser: async (url) => { if (!oauth.onOrigin(url, a.addr.base)) throw new oauth.OAuthError('oauth-foreign'); await openBrowser(url); },
      pages: { done: t('StarkLLM is signed in to your n8n. You can close this tab.'), failed: t('The sign-in to n8n did not work. You can close this tab and try again in StarkLLM.') },
      dir: i18n.direction(),
    });
    // an earlier sign-in (this n8n or another) is revoked first, so n8n does not keep a grant nobody uses
    if (old && old.auth === 'oauth') await forgetSignIn(old);
    try { await store.set(REFRESH_KEY, r.tokens.refresh); } catch (e) { return { ...view(), error: 'secrets' }; }
    // the static token is no longer needed
    try { await store.remove(SECRET_KEY); } catch (e) { /* nothing kept */ }
    writeConfig({ url: a.addr.base, hosts: a.hosts, auth: 'oauth', oauth: r.client });
    log(`n8n signed in (${a.addr.zone})`);
    const c = await connect({ meta: r.meta, tokens: r.tokens });
    return { ...view(), ...c };
  } catch (e) {
    const code = errorCode(e);
    log(`n8n sign-in ended: ${code}`);
    return { ...view(), error: code };
  } finally {
    signing = null;
  }
}

function register(ipcMain, { fromApp, offline = () => false, log: logFn = () => {}, ports = () => [], secretStore = () => null, browser = null }) {
  isOffline = offline;
  log = logFn;
  ownPorts = ports;
  secrets = secretStore;
  if (browser) openBrowser = browser; // the tests' browser
  const allowed = (fn) => async (event, ...args) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      return await fn(event, ...args);
    } catch (e) {
      return { error: 'failed', message: String((e && e.message) || e).slice(0, 200) };
    }
  };
  ipcMain.handle('n8n:get', allowed(async () => view()));
  // { url, hosts, token }: token '' keeps the saved one
  ipcMain.handle('n8n:save', allowed(async (_e, input) => {
    const i = input && typeof input === 'object' ? input : {};
    const a = addressFrom(i);
    if (a.error) return { ...view(), error: a.error };
    const { addr, hosts, pasted } = a;
    const token = pasted && pasted.token ? pasted.token : (core.fromPasted(i.token) ? '' : String(i.token || '').trim());
    if (token && (token.length > 4000 || /[\s\u0000-\u001f]/.test(token))) return { ...view(), error: 'bad-token' };
    const store = secrets();
    if (token) {
      if (!store) return { ...view(), error: 'secrets' };
      try { await store.set(SECRET_KEY, token); } catch (e) { return { ...view(), error: 'secrets' }; }
    }
    const old = readConfig();
    let auth = old ? old.auth : 'token';
    // a pasted token replaces the sign-in; another address ends it (the sign-in belongs to the n8n it was made with)
    if (old && old.auth === 'oauth' && (token || old.url !== addr.base)) { await forgetSignIn(old); stop(); auth = 'token'; }
    if (token) auth = 'token';
    writeConfig({ url: addr.base, hosts, auth, oauth: auth === 'oauth' && old ? old.oauth : null });
    log(`n8n address saved (${addr.zone})`);
    const r = await connect();
    return { ...view(), ...r };
  }));
  ipcMain.handle('n8n:connect', allowed(async () => { const r = await connect(); return { ...view(), ...r }; }));
  // { url, hosts }: the sign-in with n8n in the browser; it ends when n8n sends the user back, or after SIGN_IN_MS
  ipcMain.handle('n8n:sign-in', allowed(async (_e, input) => signIn(input)));
  ipcMain.handle('n8n:sign-in-cancel', allowed(async () => { if (signing) signing.abort(); return { ok: true }; }));
  // forget the address and the token; the backups stay
  ipcMain.handle('n8n:disconnect', allowed(async () => {
    if (signing) signing.abort();
    await forgetSignIn(readConfig());
    stop();
    try { const s = secrets(); if (s) await s.remove(SECRET_KEY); } catch (e) { /* nothing kept */ }
    try { fs.unlinkSync(configFile()); } catch (e) { /* not set */ }
    log('n8n disconnected by the user');
    return { ...view(), ok: true };
  }));
  ipcMain.handle('n8n:open-backups', allowed(async () => {
    fs.mkdirSync(backupDir(), { recursive: true });
    const err = await shell.openPath(backupDir());
    return err ? { error: 'failed' } : { ok: true };
  }));
  // a saved connection starts with StarkLLM (when it is online)
  setTimeout(() => { if (readConfig() && !isOffline()) connect().catch(() => {}); }, 6000);
}

// the privacy switch: closed -> off; open again -> on again, if it was set up
function stopForLevel() { if (signing) signing.abort(); stop(); }
function startAgain() { if (readConfig() && !isOffline()) connect().catch(() => {}); }

module.exports = { register, owns, check, call, enabledTools, stop: stopForLevel, startAgain, view, SECRET_KEY, REFRESH_KEY };
module.exports.errorCode = errorCode;

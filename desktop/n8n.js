// The n8n connection in the desktop app (docs/connections.md, "n8n"): Settings › Local Tools › n8n keeps the address
// (n8n.json in the profile folder) and how StarkLLM signs in: with OAuth ("Sign in with n8n", n8n-oauth.js; the refresh
// token survives a restart of n8n) or with an access token the user pastes. Secrets live in Windows Credential Manager,
// like every secret of a connection (secret-store.js). It connects to n8n's own MCP server and runs the calls of the
// chat (mcp.js sends ext__n8n__* here). The rules are in n8n-core.js. No token is ever written to a log, a settings
// file or a result.
const { app, shell } = require('electron');
const fs = require('fs');
const path = require('path');
const client = require('./mcp-client');
const core = require('./n8n-core');
const simple = require('./n8n-simple');
const { sizeOf } = require('./webtask-model');
const oauth = require('./n8n-oauth');
const toolArgs = require('./tool-args');
const { getShared } = require('./netguard');

const SECRET_KEY = 'n8n/mcp-token'; // secret-store.js takes only "<id>/<field>"
let secrets = () => null; // secret-store.js, set by mcp.js configure
let isOffline = () => false;
let ownPorts = () => [];
let log = () => {};
let state = { conn: null, connector: null, tools: [], server: null, error: '', base: '' };
let protectedSeen = false; // n8n answered "This instance is protected" to a change since the last connect
let freshAccess = null; // the access token of a sign-in that just finished, used once by connect()
let pendingSignIn = null; // cancels the sign-in that waits for the browser

const configFile = () => path.join(app.getPath('userData'), 'n8n.json');
const backupDir = () => path.join(app.getPath('userData'), 'n8n-backups');
let backups = null;
const backupStore = () => backups || (backups = core.createBackups({ dir: backupDir() }));

function readConfig() {
  try {
    const c = JSON.parse(fs.readFileSync(configFile(), 'utf8'));
    return c && typeof c === 'object' ? { url: String(c.url || ''), hosts: core.cleanHosts(c.hosts), auth: c.auth === 'oauth' ? 'oauth' : 'token' } : null;
  } catch {
    return null;
  }
}

function writeConfig(c) {
  const file = configFile();
  fs.writeFileSync(`${file}.tmp`, JSON.stringify({ url: c.url, hosts: core.cleanHosts(c.hosts), auth: c.auth === 'oauth' ? 'oauth' : 'token' }, null, 1));
  fs.renameSync(`${file}.tmp`, file);
}

// an error of the connection -> a code the Settings page puts in words (no token, no answer text of the server)
const OWN_CODES = new Set(['signin-needed', 'secrets', 'unreachable', 'n8n-error', 'oauth-unavailable', 'oauth-registration-refused', 'oauth-other-origin',
  'oauth-denied', 'oauth-timeout', 'oauth-state', 'oauth-failed', 'oauth-cancelled']);
function errorCode(e) {
  if (e && OWN_CODES.has(e.code)) return e.code;
  const m = String((e && e.message) || e || '');
  if (/HTTP 40[13]/.test(m)) return 'unauthorized';
  if (/HTTP 404|HTTP 405/.test(m)) return 'no-mcp';
  if (/offline/i.test(m)) return 'offline';
  if (/HTTP \d+/.test(m)) return 'n8n-error';
  return 'unreachable';
}

function stop() {
  state = { conn: null, connector: null, tools: [], server: null, error: '', base: '' };
}

// the fetch for this address, through the network guard (the privacy switch, the network log)
function netFetch(addr) {
  const purpose = addr.zone === 'this_pc' ? 'n8n on this PC' : addr.zone === 'lan' ? 'n8n on the home network' : 'n8n on a host you added';
  return getShared().wrapFetch(fetch, 'mcp', purpose);
}

// OAuth: the refresh token from the secret store -> a fetch that sends a fresh access token
async function oauthFetch(addr, store) {
  let clientId = null;
  let refresh = null;
  try {
    clientId = store ? await store.get(oauth.CLIENT_KEY) : null;
    refresh = store ? await store.get(oauth.REFRESH_KEY) : null;
  } catch {
    throw new oauth.OAuthError('secrets');
  }
  if (!clientId || !refresh) throw new oauth.OAuthError('signin-needed');
  const fetchFn = netFetch(addr);
  const endpoints = await oauth.discover(addr.base, fetchFn);
  const keeper = oauth.createTokenKeeper({ endpoints, clientId, store, fetchFn, access: freshAccess, log });
  freshAccess = null;
  return oauth.authFetch(keeper, fetchFn);
}

async function connect() {
  stop();
  const cfg = readConfig();
  if (!cfg) return { error: 'not-set' };
  if (isOffline()) { state.error = 'offline'; return { error: 'offline' }; }
  const addr = core.checkAddress(cfg.url, { hosts: cfg.hosts, ownPorts: ownPorts() });
  if (addr.error) { state.error = addr.error; return { error: addr.error }; }
  const store = secrets();
  let conn;
  if (cfg.auth === 'oauth') {
    try {
      conn = new client.HttpConnection({ url: addr.endpoint, checked: true, fetchFn: await oauthFetch(addr, store) });
    } catch (e) {
      state.error = errorCode(e);
      log(`n8n did not connect: ${state.error}`);
      return { error: state.error };
    }
  } else {
    let token = null;
    try { token = store ? await store.get(SECRET_KEY) : null; } catch { state.error = 'secrets'; return { error: 'secrets' }; }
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
    if (!state.tools.length) { state.error = 'no-tools'; return { error: 'no-tools' }; }
    protectedSeen = false;
    log(`n8n connected (${addr.zone}, ${cfg.auth === 'oauth' ? 'signed in' : 'access token'}): ${state.tools.length} tools`);
    return { ok: true };
  } catch (e) {
    state.error = errorCode(e);
    // signed in with OAuth: n8n refusing even after the silent refresh means the sign-in is gone
    if (cfg.auth === 'oauth' && state.error === 'unauthorized') state.error = 'signin-needed';
    log(`n8n did not connect: ${state.error}`);
    return { error: state.error };
  }
}

function view() {
  const cfg = readConfig();
  let count = 0;
  try { count = backupStore().list().length; } catch { /* no folder yet */ }
  return {
    url: (cfg && cfg.url) || core.DEFAULT_URL, hosts: (cfg && cfg.hosts) || [], configured: Boolean(cfg), auth: (cfg && cfg.auth) || 'token',
    connected: Boolean(state.connector), error: state.error, server: state.server, signingIn: Boolean(pendingSignIn),
    tools: state.tools.map((t) => ({ name: t.name, tier: t.tier, mode: t.mode })), backups: count, keep: core.KEEP, offline: isOffline(),
    protected: protectedSeen && Boolean(state.connector),
  };
}

// ── for mcp.js: the tools of the chat ──
const PREFIX = `ext__${core.SERVER_ID}__`;
const owns = (name) => String(name || '').startsWith(PREFIX);
const toolOf = (name) => (owns(name) ? state.tools.find((t) => PREFIX + t.name === name) || null : null);

// model: the local model of the chat (Ollama's name, e.g. "qwen3:14b"). For one of about 14B or less the code tools say
// that they are not for it, so it takes create_workflow_simple (n8n-simple.js steer); unknown size: both, simple first.
function enabledTools({ model = '' } = {}) {
  if (!state.connector || isOffline()) return [];
  const billions = model ? sizeOf(null, String(model).slice(0, 200)) : null;
  return simple.steer(state.tools, billions).map((t) => ({ name: PREFIX + t.name, description: `${t.description} (tool of your n8n)`.slice(0, 590), parameters: t.parameters, roots: [] }));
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

// the words of a failed call for the chat (never a token: errors of the sign-in carry only a code)
function failText(e, code) {
  if (code === 'signin-needed') return 'n8n: the sign-in to n8n is no longer valid. The user can sign in again in Settings › Local Tools › Your own n8n.';
  if (code === 'unreachable') return 'n8n: no answer (is n8n running?)';
  if (e && e.code) return `n8n: ${code}`;
  return `n8n: ${String((e && e.message) || e).slice(0, 200)}`;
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
  // arguments the tool's input schema does not allow: nothing goes to n8n, the model is told what is wrong (#569)
  const wrong = toolArgs.check(args, tool.parameters);
  if (wrong.length) {
    policy.audit({ ...base, outcome: 'invalid', error: wrong.join('; ').slice(0, 300) });
    return { ok: true, result: toolArgs.note(name, wrong), tier: tool.tier, invalid: true };
  }
  const connector = state.connector;
  log(`n8n call: ${tool.name}`);
  const t0 = Date.now();
  try {
    let r = await connector.run(tool.name, args);
    // n8n's protected instance: no change is possible at all; the model and the user are told so (not "an error")
    const isProtected = core.PROTECTED_RE.test(r.text || '');
    if (isProtected) {
      protectedSeen = true;
      log(`n8n refused ${tool.name}: the instance is protected (read-only)`);
      r = { ...r, verified: false, text: `${r.text}\n${core.PROTECTED_LINE}` };
    }
    policy.audit({ ...base, resultBytes: Buffer.byteLength(r.text, 'utf8'), ms: Date.now() - t0, auto: d.auto && a.confirmed !== true, outcome: r.error ? 'error' : 'ok' });
    // what n8n returns (names, parameters, the output of a run) is data of another source
    policy.noteResult({ chatId: a.chatId, untrusted: true, server: 'n8n', serverId: core.SERVER_ID, tool: tool.name });
    return { ok: true, result: r.text, tier: tool.tier, n8n: { verified: Boolean(r.verified), needsInput: Boolean(r.needsInput), backupId: r.backupId || '', workflowId: r.workflowId || '', action: tool.name, protected: isProtected } };
  } catch (e) {
    let code = errorCode(e);
    const cfg = readConfig();
    if (cfg && cfg.auth === 'oauth' && code === 'unauthorized') code = 'signin-needed';
    policy.audit({ ...base, outcome: 'error', error: e && e.code ? code : e.message, ms: Date.now() - t0 });
    if (code === 'signin-needed' || code === 'unauthorized') state.error = code;
    if (code === 'signin-needed') log('n8n: the sign-in is no longer valid');
    // code: the chat card says it in the user's language (Topol, 11 Dec 2026: this line was English in the German app)
    return { error: 'failed', code, message: failText(e, code) };
  }
}

// ── the sign-in with OAuth (n8n-oauth.js) ──
async function signIn(input) {
  const i = input && typeof input === 'object' ? input : {};
  if (pendingSignIn) return { ...view(), error: 'busy' };
  const hosts = core.cleanHosts(i.hosts);
  const addr = core.checkAddress(String(i.url || '').trim() || core.DEFAULT_URL, { hosts, ownPorts: ownPorts() });
  if (addr.error) return { ...view(), error: addr.error };
  if (isOffline()) return { ...view(), error: 'offline' };
  const store = secrets();
  if (!store) return { ...view(), error: 'secrets' };
  let old = { clientId: null, refresh: null };
  try { old = { clientId: await store.get(oauth.CLIENT_KEY), refresh: await store.get(oauth.REFRESH_KEY) }; } catch { /* nothing to revoke */ }
  const fetchFn = netFetch(addr);
  pendingSignIn = () => {};
  log('n8n sign-in started: waiting for the browser');
  let r;
  try {
    r = await oauth.signIn({ base: addr.base, fetchFn, openUrl: (u) => shell.openExternal(u), tools: core.TOOLS, onPending: (cancel) => { pendingSignIn = cancel; } });
    try {
      await store.set(oauth.CLIENT_KEY, r.clientId);
      await store.set(oauth.REFRESH_KEY, r.refreshToken);
    } catch {
      throw new oauth.OAuthError('secrets');
    }
  } catch (e) {
    const code = e && e.code ? errorCode(e) : 'oauth-failed';
    log(`n8n sign-in did not finish: ${code}`);
    return { ...view(), error: code };
  } finally {
    pendingSignIn = null;
  }
  // the sign-in before this one is no longer needed (best effort)
  if (old.refresh && old.refresh !== r.refreshToken) await oauth.revoke({ endpoints: r.endpoints, clientId: old.clientId, token: old.refresh, fetchFn });
  writeConfig({ url: addr.base, hosts, auth: 'oauth' });
  freshAccess = r.access;
  log(`n8n signed in (${addr.zone}), ${r.scopes.length} scopes`);
  const c = await connect();
  return { ...view(), ...c };
}

// can this address sign in with OAuth? (only n8n's public metadata is read; nothing is saved)
async function discover(input) {
  const i = input && typeof input === 'object' ? input : {};
  const addr = core.checkAddress(String(i.url || '').trim() || core.DEFAULT_URL, { hosts: core.cleanHosts(i.hosts), ownPorts: ownPorts() });
  if (addr.error) return { oauth: false, error: addr.error };
  if (isOffline()) return { oauth: false, error: 'offline' };
  try {
    const ep = await oauth.discover(addr.base, netFetch(addr));
    return { oauth: Boolean(ep.register) };
  } catch (e) {
    return { oauth: false, reason: errorCode(e) };
  }
}

// forget everything; a refresh token is revoked at n8n first (best effort)
async function forget() {
  stop();
  const cfg = readConfig();
  const s = secrets();
  if (s && cfg && !isOffline()) {
    try {
      const refresh = await s.get(oauth.REFRESH_KEY);
      const addr = core.checkAddress(cfg.url, { hosts: cfg.hosts, ownPorts: ownPorts() });
      if (refresh && !addr.error) {
        const fetchFn = netFetch(addr);
        const ok = await oauth.revoke({ endpoints: await oauth.discover(addr.base, fetchFn), clientId: await s.get(oauth.CLIENT_KEY), token: refresh, fetchFn });
        log(`n8n sign-in ${ok ? 'revoked at n8n' : 'not revoked at n8n (no answer)'}`);
      }
    } catch { /* best effort */ }
  }
  for (const key of [SECRET_KEY, oauth.CLIENT_KEY, oauth.REFRESH_KEY]) {
    try { if (s) await s.remove(key); } catch { /* nothing kept */ }
  }
  freshAccess = null;
  try { fs.unlinkSync(configFile()); } catch { /* not set */ }
  log('n8n disconnected by the user');
}

function register(ipcMain, { fromApp, offline = () => false, log: logFn = () => {}, ports = () => [], secretStore = () => null }) {
  isOffline = offline;
  log = logFn;
  ownPorts = ports;
  secrets = secretStore;
  const allowed = (fn) => async (event, ...args) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      return await fn(event, ...args);
    } catch (e) {
      return { error: 'failed', message: e && e.code ? e.code : String((e && e.message) || e).slice(0, 200) };
    }
  };
  ipcMain.handle('n8n:get', allowed(async () => view()));
  // { url, hosts, token, auth }: token '' keeps the saved one; a token (or auth 'token') chooses the token method
  ipcMain.handle('n8n:save', allowed(async (_e, input) => {
    const i = input && typeof input === 'object' ? input : {};
    const hosts = core.cleanHosts(i.hosts);
    // the JSON n8n shows under "Connect a client", pasted into either field
    const pasted = core.fromPasted(i.url) || core.fromPasted(i.token);
    if (pasted && pasted.error) return { ...view(), error: pasted.error };
    const url = (pasted ? pasted.url : String(i.url || '').trim()) || core.DEFAULT_URL;
    const addr = core.checkAddress(url, { hosts, ownPorts: ownPorts() });
    if (addr.error) return { ...view(), error: addr.error };
    const token = pasted && pasted.token ? pasted.token : (core.fromPasted(i.token) ? '' : String(i.token || '').trim());
    if (token && (token.length > 4000 || /[\s\u0000-\u001f]/.test(token))) return { ...view(), error: 'bad-token' };
    const store = secrets();
    if (token) {
      if (!store) return { ...view(), error: 'secrets' };
      try { await store.set(SECRET_KEY, token); } catch { return { ...view(), error: 'secrets' }; }
    }
    const old = readConfig();
    const auth = token || i.auth === 'token' ? 'token' : (old ? old.auth : 'token');
    writeConfig({ url: addr.base, hosts, auth });
    log(`n8n address saved (${addr.zone})`);
    const r = await connect();
    return { ...view(), ...r };
  }));
  ipcMain.handle('n8n:connect', allowed(async () => { const r = await connect(); return { ...view(), ...r }; }));
  ipcMain.handle('n8n:discover', allowed(async (_e, input) => discover(input)));
  ipcMain.handle('n8n:signin', allowed(async (_e, input) => signIn(input)));
  ipcMain.handle('n8n:signin-cancel', allowed(async () => { if (pendingSignIn) pendingSignIn(); return { ok: true }; }));
  // forget the address, the token and the sign-in; the backups stay
  ipcMain.handle('n8n:disconnect', allowed(async () => {
    await forget();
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
function stopForLevel() { stop(); if (pendingSignIn) pendingSignIn(); }
function startAgain() { if (readConfig() && !isOffline()) connect().catch(() => {}); }

module.exports = { register, owns, check, call, enabledTools, stop: stopForLevel, startAgain, view, SECRET_KEY };
module.exports.errorCode = errorCode;

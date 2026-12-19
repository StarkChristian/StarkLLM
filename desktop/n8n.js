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
const fill = require('./n8n-fill');
const words = require('./n8n-words');
const { sizeOf } = require('./webtask-model');
const oauth = require('./n8n-oauth');
const firstSteps = require('./n8n-setup');
const { isConnectionError, errorName, isToken } = require('./n8n-errors');
const toolArgs = require('./tool-args');
const { getShared } = require('./netguard');

const SECRET_KEY = 'n8n/mcp-token'; // secret-store.js takes only "<id>/<field>"
let secrets = () => null; // secret-store.js, set by mcp.js configure
let isOffline = () => false;
let ownPorts = () => [];
let log = () => {};
let state = { conn: null, connector: null, tools: [], server: null, error: '', base: '', limits: null };
let protectedSeen = false; // n8n answered "This instance is protected" to a change since the last connect
let freshAccess = null; // the access token of a sign-in that just finished, used once by connect()
let pendingSignIn = null; // cancels the sign-in that waits for the browser
let checkedAt = 0; // when n8n last answered a health check (or connected)
let audit = () => {}; // the call log (tool-policy.js), set by mcp.js: restores from Settings are in it too
const CHECK_EVERY = 5 * 60 * 1000;

const configFile = () => path.join(app.getPath('userData'), 'n8n.json');
const backupDir = () => path.join(app.getPath('userData'), 'n8n-backups');
let backups = null;
const backupStore = () => backups || (backups = core.createBackups({ dir: backupDir() }));

// the scopes n8n did not grant at the last sign-in (names only, n8n-oauth.js missingScopes)
const cleanScopes = (v) => (Array.isArray(v) ? v.map(String).filter((s) => /^[a-z]{1,30}:[a-z]{1,30}$/.test(s)).slice(0, 20) : []);

function readConfig() {
  try {
    const c = JSON.parse(fs.readFileSync(configFile(), 'utf8'));
    return c && typeof c === 'object' ? { url: String(c.url || ''), hosts: core.cleanHosts(c.hosts), auth: c.auth === 'oauth' ? 'oauth' : 'token', missingScopes: cleanScopes(c.missingScopes) } : null;
  } catch {
    return null;
  }
}

function writeConfig(c) {
  const file = configFile();
  const auth = c.auth === 'oauth' ? 'oauth' : 'token';
  fs.writeFileSync(`${file}.tmp`, JSON.stringify({ url: c.url, hosts: core.cleanHosts(c.hosts), auth, missingScopes: auth === 'oauth' ? cleanScopes(c.missingScopes) : [] }, null, 1));
  fs.renameSync(`${file}.tmp`, file);
}

// an error of the connection -> a code the Settings page puts in words (no token, no answer text of the server)
const OWN_CODES = new Set(['token-cleared', 'signin-needed', 'secrets', 'unreachable', 'unexpected', 'n8n-error', 'oauth-unavailable', 'oauth-registration-refused', 'oauth-other-origin',
  'oauth-denied', 'oauth-timeout', 'oauth-state', 'oauth-failed', 'oauth-cancelled']);
function errorCode(e) {
  if (e && OWN_CODES.has(e.code)) return e.code;
  if (e && e.answered) return 'n8n-error'; // n8n's own error answer
  const m = String((e && e.message) || e || '');
  if (/HTTP 40[13]/.test(m)) return 'unauthorized';
  if (/HTTP 404|HTTP 405/.test(m)) return 'no-mcp';
  if (/offline/i.test(m)) return 'offline';
  if (/HTTP \d+/.test(m)) return 'n8n-error';
  // only a missing answer is "n8n does not answer"; anything else is said as what it is (n8n-errors.js)
  return isConnectionError(e) ? 'unreachable' : 'unexpected';
}

function stop() {
  state = { conn: null, connector: null, tools: [], server: null, error: '', base: '', limits: null };
}

// n8n refused the saved access token (it does after every restart of n8n): a dead token is of no use, so it is removed
// and the panel asks for a new one ('token-cleared'). A refused OAuth sign-in is not removed here: the next sign-in
// replaces it and revokes it at n8n (n8n-oauth.js).
async function clearRefusedToken() {
  const s = secrets();
  try {
    if (s && (await s.get(SECRET_KEY))) {
      await s.remove(SECRET_KEY);
      log('n8n refused the saved access token: it was removed');
      return true;
    }
  } catch { /* the store says no: the token stays, the panel still says it was refused */ }
  return false;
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

// fresh: the token was pasted just now (then a refusal says "refused", not "removed")
async function connect({ fresh = false } = {}) {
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
      log(`n8n did not connect: ${state.error} (${errorName(e)})`);
      return { error: state.error };
    }
  } else {
    let token = null;
    try { token = store ? await store.get(SECRET_KEY) : null; } catch { state.error = 'secrets'; return { error: 'secrets' }; }
    if (!token) { state.error = 'no-token'; return { error: 'no-token' }; }
    // saved by an older version, or damaged: it cannot be sent, so nothing is sent
    if (!isToken(token)) { state.error = 'bad-token'; log('n8n did not connect: the saved access token is not a valid token'); return { error: 'bad-token' }; }
    conn = new client.HttpConnection({ url: addr.endpoint, checked: true, headers: { Authorization: `Bearer ${token}` }, fetchFn: netFetch(addr) });
  }
  try {
    const r = await client.connect(conn);
    if (isOffline()) throw new Error('offline');
    const served = r.raw.map((t) => ({ name: t.name, description: t.description, inputSchema: t.inputSchema }));
    state = {
      conn, base: addr.base, server: r.server, error: '', limits: core.missingWrites(served),
      tools: core.toolsFor(served),
      connector: core.createConnector({ conn, backups: backupStore(), base: addr.base }),
    };
    if (!state.tools.length) { state.error = 'no-tools'; return { error: 'no-tools' }; }
    checkedAt = Date.now();
    protectedSeen = false;
    log(`n8n connected (${addr.zone}, ${cfg.auth === 'oauth' ? 'signed in' : 'access token'}): ${state.tools.length} tools`);
    // names only: which of our tools n8n does not serve, and what n8n lacks for them (and the scopes it did not grant)
    if (state.limits.hidden.length) log(`n8n allows only reading: hidden ${state.limits.hidden.join(', ')}; n8n lacks ${state.limits.missing.join(', ')}${cfg.missingScopes.length ? `; scopes not granted: ${cfg.missingScopes.join(', ')}` : ''}`);
    return { ok: true };
  } catch (e) {
    state.error = errorCode(e);
    // signed in with OAuth: n8n refusing even after the silent refresh means the sign-in is gone
    if (cfg.auth === 'oauth' && state.error === 'unauthorized') state.error = 'signin-needed';
    if (cfg.auth !== 'oauth' && state.error === 'unauthorized' && (await clearRefusedToken()) && !fresh) state.error = 'token-cleared';
    log(`n8n did not connect: ${state.error} (${errorName(e)})`);
    return { error: state.error };
  }
}

// Is n8n still there? With a connection: one cheap request (tools/list). When it fails, or there is no connection yet,
// one new connect (n8n may have restarted; a sign-in with OAuth renews itself there). The panel's "Reconnect" and its
// opening run this; a timer runs it every few minutes (autoCheck).
async function health() {
  const cfg = readConfig();
  if (!cfg) return view();
  if (isOffline()) { stop(); state.error = 'offline'; return view(); }
  if (pendingSignIn) return view();
  if (state.connector && state.conn) {
    try {
      await state.conn.request('tools/list', {}, 15);
      checkedAt = Date.now();
      return view();
    } catch (e) {
      log(`n8n health check failed: ${errorCode(e)} (${errorName(e)}); connecting again`);
    }
  }
  const r = await connect();
  return { ...view(), ...r };
}

// the timer: a connection is checked; a lost one (n8n not running, an error of n8n) is tried again. Nothing is tried
// again that needs the user (a refused token or sign-in, a wrong address).
const RETRY = new Set(['unreachable', 'unexpected', 'n8n-error', 'no-mcp', 'no-tools', 'offline']);
async function autoCheck() {
  if (!readConfig() || isOffline() || pendingSignIn) return;
  if (state.connector || RETRY.has(state.error)) await health();
}

function readOnlyView(cfg) {
  const limits = state.connector && state.limits;
  const scopes = cfg && cfg.auth === 'oauth' ? cfg.missingScopes : [];
  if (!limits || (!limits.hidden.length && !scopes.length)) return null;
  return { hidden: limits.hidden, missing: limits.missing, scopes, oauth: Boolean(cfg && cfg.auth === 'oauth') };
}

function view() {
  const cfg = readConfig();
  let count = 0;
  try { count = backupStore().list().length; } catch { /* no folder yet */ }
  return {
    url: (cfg && cfg.url) || core.DEFAULT_URL, hosts: (cfg && cfg.hosts) || [], configured: Boolean(cfg), auth: (cfg && cfg.auth) || 'token',
    connected: Boolean(state.connector), error: state.error, server: state.server, signingIn: Boolean(pendingSignIn),
    tools: state.tools.map((t) => ({ name: t.name, tier: t.tier, mode: t.mode })), backups: count, keep: core.KEEP, offline: isOffline(),
    checkedAt: state.connector && checkedAt ? new Date(checkedAt).toISOString() : '',
    protected: protectedSeen && Boolean(state.connector),
    // creating/changing is not available: the panel says so and why (hidden tools, n8n's missing tools, scopes not granted)
    readOnly: readOnlyView(cfg),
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
  const note = state.limits && state.limits.hidden.some((n) => /create/.test(n)) ? core.READ_ONLY_NOTE : '';
  // the note rides on the first tool (the model reads it with the tools; one line, not on every tool)
  return simple.steer(state.tools, billions).map((t, i) => {
    const d = `${t.description} (tool of your n8n)`;
    return { name: PREFIX + t.name, description: i === 0 && note ? `${d.slice(0, 590 - note.length - 1)} ${note}` : d.slice(0, 590), parameters: t.parameters, roots: [] };
  });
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

// args: the call's arguments. For a tool that waits for the yes (activate, delete) the card shows the
// workflow's name as n8n has it now (Topol, 12 Dec 2026: the card showed only an id); reading it never blocks the card.
const withTime = (p, ms) => Promise.race([p, new Promise((resolve) => { const t = setTimeout(() => resolve(null), ms); if (t.unref) t.unref(); })]);
// a name of n8n's prefix that this n8n does not serve now (made up, or hidden because n8n lacks a tool it needs):
// the call runs nothing and tells the model which tool to use instead (n8n-core.js steerText)
const steerable = (name) => owns(name) && Boolean(state.connector) && !isOffline();
async function check(name, chatId, content, policy, sourceName, args) {
  const tool = toolOf(name);
  if (!tool && steerable(name)) {
    return { ok: true, tier: 'read', server: 'n8n', roots: [], fill: null, sessionAllowed: true, ask: false, canAllowSession: false, needsCheck: false, taintedBy: '', n8n: { mode: 'auto', action: name.slice(PREFIX.length), steer: true } };
  }
  if (!tool) return { error: state.connector ? 'tool-off' : 'not-running' };
  if (content === true) policy.noteResult({ chatId, untrusted: true, server: sourceName, tool: 'StarkLLM' });
  const d = decide(tool, policy, chatId);
  const out = {
    ok: true, tier: tool.tier, server: 'n8n', roots: [], fill: null,
    sessionAllowed: d.auto, ask: !d.auto, canAllowSession: false, needsCheck: d.needsCheck, taintedBy: d.taintedBy,
    n8n: { mode: tool.mode, action: tool.name },
  };
  if (tool.mode === 'confirm' && state.connector && !isOffline()) {
    try {
      const target = await withTime(state.connector.target(tool.name, args).catch(() => null), 8000);
      if (target) out.n8n.target = target;
    } catch { /* the card shows the arguments only */ }
  }
  return out;
}

// the words of a failed call for the chat (never a token: errors of the sign-in carry only a code)
function failText(e, code) {
  if (code === 'signin-needed') return 'n8n: the sign-in to n8n is no longer valid. The user can sign in again in Settings › Local Tools › Your own n8n.';
  if (code === 'unreachable') return 'n8n: no answer (is n8n running?)';
  if (code === 'unexpected') return `n8n: the request could not be finished (${errorName(e)}). This is not a missing answer of n8n; nothing is known about the result.`;
  if (e && e.code) return `n8n: ${code}`;
  return `n8n: ${String((e && e.message) || e).slice(0, 200)}`;
}

// one call: an "auto" tool runs by itself; a "confirm" tool only after the user's yes in the chat (approval.confirmed)
async function call(name, args, approval, policy, sourceName) {
  const tool = toolOf(name);
  if (!tool && steerable(name)) {
    const text = `Error: ${core.steerText(name, state.tools.map((t) => t.name))}`;
    policy.audit({ server: 'n8n', serverId: core.SERVER_ID, tool: name.slice(PREFIX.length).slice(0, 80), tier: 'read', args, outcome: 'invalid', error: 'not-available' });
    return { ok: true, result: text, tier: 'read', invalid: true, n8n: { verified: false, needsInput: false, backupId: '', workflowId: '', action: name.slice(PREFIX.length) } };
  }
  if (!tool) return { error: state.connector ? 'tool-off' : 'not-running' };
  if (isOffline()) return { error: 'offline' };
  const a = approval && typeof approval === 'object' ? approval : {};
  if (a.content === true) policy.noteResult({ chatId: a.chatId, untrusted: true, server: sourceName, tool: 'StarkLLM' });
  const d = decide(tool, policy, a.chatId);
  const base = { server: 'n8n', serverId: core.SERVER_ID, tool: tool.name, tier: tool.tier, args };
  if (!d.auto && a.confirmed !== true) { policy.audit({ ...base, outcome: 'refused', error: 'needs-approval' }); return { error: 'needs-approval' }; }
  if (d.needsCheck && a.checked !== true) { policy.audit({ ...base, outcome: 'refused', error: 'needs-check' }); return { error: 'needs-check' }; }
  // create_workflow_simple: the arguments are made forgiving first (n8n-simple.js normalize) and then checked field by
  // field by its own plan(), whose errors name a call to copy; the schema check would only repeat it less clearly
  if (tool.name === 'create_workflow_simple') args = simple.normalize(args);
  // arguments the tool's input schema does not allow: nothing goes to n8n, the model is told what is wrong (#569)
  const wrong = tool.name === 'create_workflow_simple' ? [] : toolArgs.check(args, tool.parameters);
  if (wrong.length) {
    policy.audit({ ...base, outcome: 'invalid', error: wrong.join('; ').slice(0, 300) });
    return { ok: true, result: toolArgs.note(name, wrong), tier: tool.tier, invalid: true };
  }
  const connector = state.connector;
  log(`n8n call: ${tool.name}`);
  const t0 = Date.now();
  try {
    // the user's latest message (from the chat card): create_workflow_simple fills what the call left out (n8n-fill.js)
    let r = await connector.run(tool.name, args, { asked: typeof a.asked === 'string' ? a.asked.slice(0, 2000) : '' });
    // n8n's protected instance: no change is possible at all; the model and the user are told so (not "an error")
    const isProtected = core.PROTECTED_RE.test(r.text || '');
    if (isProtected) {
      protectedSeen = true;
      log(`n8n refused ${tool.name}: the instance is protected (read-only)`);
      r = { ...r, verified: false, text: `${r.text}\n${core.PROTECTED_LINE}` };
    }
    policy.audit({ ...base, resultBytes: Buffer.byteLength(r.text, 'utf8'), ms: Date.now() - t0, auto: d.auto && a.confirmed !== true, outcome: r.error ? 'error' : 'ok' });
    if (tool.name === 'create_workflow_simple' && r.verified && r.workflowId && fill.runIntent(a.asked)) r = await runOnceAsked(connector, r, a, policy);
    // what n8n returns (names, parameters, the output of a run) is data of another source
    policy.noteResult({ chatId: a.chatId, untrusted: true, server: 'n8n', serverId: core.SERVER_ID, tool: tool.name });
    return { ok: true, result: r.text, tier: tool.tier, n8n: { verified: Boolean(r.verified), needsInput: Boolean(r.needsInput), filled: Array.isArray(r.filled) ? r.filled.length > 0 : false, backupId: r.backupId || '', workflowId: r.workflowId || '', action: tool.name, protected: isProtected } };
  } catch (e) {
    let code = errorCode(e);
    const cfg = readConfig();
    if (cfg && cfg.auth === 'oauth' && code === 'unauthorized') code = 'signin-needed';
    policy.audit({ ...base, outcome: 'error', error: (e && e.code) || code === 'unexpected' ? `${code} (${errorName(e)})` : e.message, ms: Date.now() - t0 });
    if (code === 'signin-needed' || code === 'unauthorized') {
      // the tools leave the chat until the user acts; a refused access token is removed (clearRefusedToken)
      const cleared = code === 'unauthorized' && (await clearRefusedToken());
      stop();
      state.error = cleared ? 'token-cleared' : code;
    }
    if (code === 'signin-needed') log('n8n: the sign-in is no longer valid');
    // code: the chat card says it in the user's language (Topol, 11 Dec 2026: this line was English in the German app)
    return { error: 'failed', code, message: failText(e, code) };
  }
}

// The user's message asked to run the new workflow now (Topol film v4, 17 Dec 2026: "… und führe ihn einmal aus" ended
// in "Möchtest du, dass ich den Workflow jetzt ausführe?"): StarkLLM runs it once, as run_workflow would, after the
// same policy check (auto, or the yes/tick the create got; after content of other sources the tick), never activates
// it, and adds what the run gave. When it cannot, the model is told to run it without asking again.
const bare = (text) => String(text || '').split(`\n${words.NO_TOOL_NAMES}`).join('');
async function runOnceAsked(connector, created, a, policy) {
  const runTool = state.tools.find((t) => t.name === 'run_workflow');
  const ask = `\nRun it now with run_workflow; the user already asked \u2014 do not ask again.\n${words.NO_TOOL_NAMES}`;
  if (!runTool) return created;
  const d = decide(runTool, policy, a.chatId);
  const args = { workflowId: created.workflowId };
  const base = { server: 'n8n', serverId: core.SERVER_ID, tool: runTool.name, tier: runTool.tier, args };
  if ((!d.auto && a.confirmed !== true) || (d.needsCheck && a.checked !== true)) {
    policy.audit({ ...base, outcome: 'refused', error: d.needsCheck ? 'needs-check' : 'needs-approval' });
    return { ...created, text: `${bare(created.text)}${ask}` };
  }
  log('n8n call: run_workflow (asked in the message of the create)');
  const t0 = Date.now();
  try {
    const run = await connector.run('run_workflow', args);
    policy.audit({ ...base, resultBytes: Buffer.byteLength(run.text, 'utf8'), ms: Date.now() - t0, auto: d.auto && a.confirmed !== true, outcome: run.error ? 'error' : 'ok' });
    if (run.error || run.status !== 'success') return { ...created, text: `${bare(created.text)}\nStarkLLM tried to run it once because the user asked, and the run did not succeed: ${bare(run.text)}${ask}` };
    return words.plain({ ...created, ran: true, text: `${bare(created.text)}\nStarkLLM ran it once because the user asked (not switched on): ${bare(run.text)}` });
  } catch (e) {
    policy.audit({ ...base, outcome: 'error', error: errorCode(e), ms: Date.now() - t0 });
    return { ...created, text: `${bare(created.text)}${ask}` };
  }
}

// the address in the field of Settings; also the JSON n8n shows under "Connect a client", pasted there (pasted: true)
function addressIn(i) {
  const pasted = core.fromPasted(i.url);
  if (pasted && pasted.error) return pasted;
  const addr = core.checkAddress((pasted ? pasted.url : String(i.url || '').trim()) || core.DEFAULT_URL, { hosts: core.cleanHosts(i.hosts), ownPorts: ownPorts() });
  return pasted && !addr.error ? { ...addr, pasted: true } : addr;
}

// ── the sign-in with OAuth (n8n-oauth.js) ──
async function signIn(input) {
  const i = input && typeof input === 'object' ? input : {};
  if (pendingSignIn) return { ...view(), error: 'busy' };
  const hosts = core.cleanHosts(i.hosts);
  const addr = addressIn(i);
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
    return { ...view(), error: code, named: (e && e.named) || '', address: new URL(addr.base).origin };
  } finally {
    pendingSignIn = null;
  }
  // the sign-in before this one is no longer needed (best effort)
  if (old.refresh && old.refresh !== r.refreshToken) await oauth.revoke({ endpoints: r.endpoints, clientId: old.clientId, token: old.refresh, fetchFn });
  writeConfig({ url: addr.base, hosts, auth: 'oauth', missingScopes: r.missingScopes });
  freshAccess = r.access;
  log(`n8n signed in (${addr.zone}), ${r.scopes.length} scopes${r.missingScopes && r.missingScopes.length ? `; not granted: ${r.missingScopes.join(', ')}` : ''}`);
  const c = await connect();
  return { ...view(), ...c };
}

// The page of n8n the user needs when a step in the chat could not reach n8n (owner's demo, 17 Dec 2026: n8n was
// down, then its MCP access was off, and the chat showed only a red error). StarkLLM does not run n8n, so it starts
// nothing: it opens n8n itself (n8n shows its own sign-in when needed), n8n's MCP settings (Settings > AI > MCP, to
// switch it on or make a new token), or, signed in with OAuth, StarkLLM's own sign-in at n8n. The user types every
// password in n8n's page; StarkLLM never sees or fills one. The chat card checks again when the user comes back.
const MCP_PAGE_CODES = new Set(['no-mcp', 'unauthorized', 'token-cleared', 'no-token', 'bad-token']);
async function openPage(code) {
  const cfg = readConfig();
  if (!cfg) return { error: 'not-set' };
  if (isOffline()) return { error: 'offline' };
  const addr = core.checkAddress(cfg.url, { hosts: cfg.hosts, ownPorts: ownPorts() });
  if (addr.error) return { error: addr.error };
  // 'not-running': the chat has no connection; why is in state.error (n8n down, MCP off, the sign-in ended)
  const why = code === 'not-running' || !code ? state.error || 'unreachable' : String(code);
  if (why === 'signin-needed' && cfg.auth === 'oauth') {
    log('n8n: the sign-in page opens for the user (from the chat)');
    return { page: 'signin', ...(await signIn({ url: cfg.url, hosts: cfg.hosts })) };
  }
  if (why === 'unexpected') return { page: '', why }; // n8n's page would not help: the card says what happened
  const page = MCP_PAGE_CODES.has(why) ? 'mcp' : 'n8n';
  await shell.openExternal(page === 'mcp' ? `${addr.base}/settings/mcp` : `${addr.base}/`);
  log(`n8n: its ${page === 'mcp' ? 'MCP settings' : 'page'} opened for the user (from the chat: ${why})`);
  return { page, why };
}

// can this address sign in with OAuth? (only n8n's public metadata is read; nothing is saved)
async function discover(input) {
  const i = input && typeof input === 'object' ? input : {};
  const addr = addressIn(i);
  if (addr.error) return { oauth: false, error: addr.error };
  if (isOffline()) return { oauth: false, error: 'offline' };
  try {
    const ep = await oauth.discover(addr.base, netFetch(addr));
    return { oauth: Boolean(ep.register) };
  } catch (e) {
    // n8n names another address for itself (Docker with another port): the panel shows both and what to set in n8n
    return { oauth: false, reason: errorCode(e), named: (e && e.named) || '', address: new URL(addr.base).origin };
  }
}

// the checklist of the first steps (n8n-setup.js), for the address in the field: what is done, what is missing
// local: is n8n's address in the list of local tools ('yes' | 'no'), '' where the browser cannot open it anyway (home
// network, another host). It is only read here: adding it stays in Settings > Privacy & network, with the app's question.
async function setupState(input) {
  const i = input && typeof input === 'object' ? input : {};
  const addr = addressIn(i);
  if (addr.error) return { error: addr.error };
  if (isOffline()) return { error: 'offline' };
  const origin = new URL(addr.base).origin;
  const webtask = () => require('./webtask');
  const local = addr.zone !== 'this_pc' || !require('./platform-features').featureOn('webTasks') ? '' : webtask().localFor(`${origin}/`) ? 'yes' : 'no';
  const seen = await firstSteps.look({ base: addr.base, endpoint: addr.endpoint, fetchFn: netFetch(addr) });
  const connected = seen.running && Boolean(state.connector) && state.base === addr.base;
  // a working connection proves the two steps before it
  // "localhost" and 127.0.0.1 are two addresses in that list: the same n8n may be allowed under its other name. It is
  // only offered (the panel asks), and only when the same n8n answers there
  let allowedAs = '';
  for (const url of local === 'no' && seen.running ? firstSteps.otherNames(addr.base) : []) {
    if (allowedAs || !webtask().localFor(`${new URL(url).origin}/`)) continue;
    const there = core.checkAddress(url, { ownPorts: ownPorts() });
    if (there.error) continue;
    const same = await firstSteps.look({ base: there.base, endpoint: there.endpoint, fetchFn: netFetch(there) });
    if (same.running && same.account === seen.account && same.mcp === seen.mcp) allowedAs = there.base;
  }
  return { origin, allowedAs, ...seen, ...(connected ? { account: true, mcp: true } : {}), connected, local, pasted: Boolean(addr.pasted) };
}

// "Look for n8n on this PC": the usual ports of this PC, once, on the user's click; only what says it is n8n is named
async function findHere() {
  if (isOffline()) return { error: 'offline' };
  const seen = await Promise.all(firstSteps.USUAL.map(async (url) => {
    const addr = core.checkAddress(url, { ownPorts: ownPorts() });
    if (addr.error || addr.zone !== 'this_pc') return '';
    const r = await firstSteps.look({ base: addr.base, endpoint: addr.endpoint, fetchFn: netFetch(addr), timeoutMs: 3000 });
    return r.found === 'n8n' ? addr.base : '';
  }));
  return { found: seen.filter(Boolean) };
}

// the page of n8n for one step, in the user's browser (only the two pages n8n-setup.js names)
async function setupOpen(step, input) {
  const i = input && typeof input === 'object' ? input : {};
  const addr = addressIn(i);
  if (addr.error) return { error: addr.error };
  if (isOffline()) return { error: 'offline' };
  const page = firstSteps.pageFor(step, addr.base);
  if (!page) return { error: 'invalid' };
  await shell.openExternal(page);
  log(`n8n: its page for the step "${step}" opened for the user (from Settings)`);
  return { ok: true };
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
  // the chat card asks whether the workflow can be built in front of the user in the n8n editor (n8n-tutor.js)
  require('./n8n-tutor').register(ipcMain, { fromApp, address: () => view().url });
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
    if (token && !isToken(token)) return { ...view(), error: 'bad-token' };
    const store = secrets();
    if (token) {
      if (!store) return { ...view(), error: 'secrets' };
      try { await store.set(SECRET_KEY, token); } catch { return { ...view(), error: 'secrets' }; }
    }
    const old = readConfig();
    const auth = token || i.auth === 'token' ? 'token' : (old ? old.auth : 'token');
    writeConfig({ url: addr.base, hosts, auth, missingScopes: old && auth === 'oauth' ? old.missingScopes : [] });
    log(`n8n address saved (${addr.zone})`);
    const r = await connect({ fresh: Boolean(token) });
    return { ...view(), ...r };
  }));
  ipcMain.handle('n8n:connect', allowed(async () => { const r = await connect(); return { ...view(), ...r }; }));
  // the panel opens, or "Reconnect": is n8n there? (one cheap request; else connect again)
  ipcMain.handle('n8n:health', allowed(async () => health()));
  // a step in the chat could not reach n8n: the page the user needs opens (openPage)
  ipcMain.handle('n8n:open-page', allowed(async (_e, code) => openPage(String(code || '').slice(0, 40))));
  // the backups, one entry per workflow (name, times); with a connection, whether n8n still has each workflow
  ipcMain.handle('n8n:backups', allowed(async () => listBackups()));
  // restore one backup after the yes in the panel's dialog (the panel asks, like Disconnect does); in the call log
  ipcMain.handle('n8n:restore', allowed(async (_e, backupId) => restoreFromSettings(backupId)));
  ipcMain.handle('n8n:discover', allowed(async (_e, input) => discover(input)));
  ipcMain.handle('n8n:setup', allowed(async (_e, input) => setupState(input)));
  ipcMain.handle('n8n:find', allowed(async () => findHere()));
  ipcMain.handle('n8n:setup-open', allowed(async (_e, step, input) => setupOpen(String(step || '').slice(0, 20), input)));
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
  // and is checked every few minutes; a lost one comes back by itself when n8n is there again
  const timer = setInterval(() => { autoCheck().catch(() => {}); }, CHECK_EVERY);
  if (timer.unref) timer.unref();
}

async function listBackups() {
  let live = null;
  if (state.connector && !isOffline()) {
    try {
      const r = await state.conn.request('tools/call', { name: 'search_workflows', arguments: { limit: 200 } }, 15);
      const p = core.parseResult(r);
      if (!p.error && p.data && Array.isArray(p.data.data)) live = new Set(p.data.data.map((w) => String(w.id)));
    } catch { live = null; }
  }
  let workflows = [];
  try { workflows = core.backupGroups(backupStore(), { live }); } catch { workflows = []; }
  return { workflows, connected: Boolean(state.connector), keep: core.KEEP };
}

async function restoreFromSettings(backupId) {
  const id = String(backupId || '').slice(0, 200);
  if (!backupStore().read(id)) return { error: 'no-backup' };
  if (isOffline()) return { error: 'offline' };
  if (!state.connector) return { error: 'not-running' };
  const base = { server: 'n8n', serverId: core.SERVER_ID, tool: 'restore_backup', tier: 'write', args: { backupId: id } };
  log('n8n call: restore_backup (from Settings)');
  const t0 = Date.now();
  try {
    const r = await state.connector.run('restore_backup', { backupId: id });
    audit({ ...base, resultBytes: Buffer.byteLength(r.text, 'utf8'), ms: Date.now() - t0, auto: false, outcome: r.error ? 'error' : 'ok' });
    return { ok: !r.error, verified: Boolean(r.verified), text: r.text, workflowId: r.workflowId || '' };
  } catch (e) {
    const code = errorCode(e);
    audit({ ...base, outcome: 'error', error: code, ms: Date.now() - t0 });
    return { error: 'failed', code };
  }
}

// the call log of mcp.js (tool-policy.js audit)
function useAudit(fn) { audit = typeof fn === 'function' ? fn : () => {}; }

// the privacy switch: closed -> off; open again -> on again, if it was set up
function stopForLevel() { stop(); if (pendingSignIn) pendingSignIn(); }
function startAgain() { if (readConfig() && !isOffline()) connect().catch(() => {}); }

module.exports = { register, owns, check, call, enabledTools, stop: stopForLevel, startAgain, view, health, autoCheck, useAudit, SECRET_KEY };
module.exports.errorCode = errorCode;
module.exports.openPage = openPage;

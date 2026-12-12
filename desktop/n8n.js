// The n8n connection in the desktop app (docs/connections.md, "n8n"): Settings › Local Tools › n8n keeps the address
// (n8n.json in the profile folder) and the access token (Windows Credential Manager, like every secret of a connection;
// secret-store.js), connects to n8n's own MCP server, and runs the calls of the chat (mcp.js sends ext__n8n__* here).
// The rules are in n8n-core.js. The token is never written to a log, a settings file or a result.
const { app, shell } = require('electron');
const fs = require('fs');
const path = require('path');
const client = require('./mcp-client');
const core = require('./n8n-core');
const simple = require('./n8n-simple');
const { sizeOf } = require('./webtask-model');
const { getShared } = require('./netguard');

const SECRET_KEY = 'n8n/mcp-token'; // secret-store.js takes only "<id>/<field>"
let secrets = () => null; // secret-store.js, set by mcp.js configure
let isOffline = () => false;
let ownPorts = () => [];
let log = () => {};
let state = { conn: null, connector: null, tools: [], server: null, error: '', base: '' };

const configFile = () => path.join(app.getPath('userData'), 'n8n.json');
const backupDir = () => path.join(app.getPath('userData'), 'n8n-backups');
let backups = null;
const backupStore = () => backups || (backups = core.createBackups({ dir: backupDir() }));

function readConfig() {
  try {
    const c = JSON.parse(fs.readFileSync(configFile(), 'utf8'));
    return c && typeof c === 'object' ? { url: String(c.url || ''), hosts: core.cleanHosts(c.hosts) } : null;
  } catch (e) {
    return null;
  }
}

function writeConfig(c) {
  const file = configFile();
  fs.writeFileSync(`${file}.tmp`, JSON.stringify({ url: c.url, hosts: core.cleanHosts(c.hosts) }, null, 1));
  fs.renameSync(`${file}.tmp`, file);
}

// an error of the connection -> a code the Settings page puts in words (no token, no answer text of the server)
function errorCode(e) {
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

async function connect() {
  stop();
  const cfg = readConfig();
  if (!cfg) return { error: 'not-set' };
  if (isOffline()) { state.error = 'offline'; return { error: 'offline' }; }
  const addr = core.checkAddress(cfg.url, { hosts: cfg.hosts, ownPorts: ownPorts() });
  if (addr.error) { state.error = addr.error; return { error: addr.error }; }
  const store = secrets();
  let token = null;
  try { token = store ? await store.get(SECRET_KEY) : null; } catch (e) { state.error = 'secrets'; return { error: 'secrets' }; }
  if (!token) { state.error = 'no-token'; return { error: 'no-token' }; }
  const purpose = addr.zone === 'this_pc' ? 'n8n on this PC' : addr.zone === 'lan' ? 'n8n on the home network' : 'n8n on a host you added';
  const conn = new client.HttpConnection({ url: addr.endpoint, checked: true, headers: { Authorization: `Bearer ${token}` }, fetchFn: getShared().wrapFetch(fetch, 'mcp', purpose) });
  try {
    const r = await client.connect(conn);
    if (isOffline()) throw new Error('offline');
    state = {
      conn, base: addr.base, server: r.server, error: '',
      tools: core.toolsFor(r.raw.map((t) => ({ name: t.name, description: t.description, inputSchema: t.inputSchema }))),
      connector: core.createConnector({ conn, backups: backupStore(), base: addr.base }),
    };
    if (!state.tools.length) { state.error = 'no-tools'; return { error: 'no-tools' }; }
    log(`n8n connected (${addr.zone}): ${state.tools.length} tools`);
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
    connected: Boolean(state.connector), error: state.error, server: state.server,
    tools: state.tools.map((t) => ({ name: t.name, tier: t.tier, mode: t.mode })), backups: count, keep: core.KEEP, offline: isOffline(),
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
    if (code === 'unauthorized') state.error = 'unauthorized';
    // code: the chat card says it in the user's language (Topol, 11 Dec 2026: this line was English in the German app)
    return { error: 'failed', code, message: `n8n: ${code === 'unreachable' ? 'no answer (is n8n running?)' : String(e.message || e).slice(0, 200)}` };
  }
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
      return { error: 'failed', message: String((e && e.message) || e).slice(0, 200) };
    }
  };
  ipcMain.handle('n8n:get', allowed(async () => view()));
  // { url, hosts, token }: token '' keeps the saved one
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
      try { await store.set(SECRET_KEY, token); } catch (e) { return { ...view(), error: 'secrets' }; }
    }
    writeConfig({ url: addr.base, hosts });
    log(`n8n address saved (${addr.zone})`);
    const r = await connect();
    return { ...view(), ...r };
  }));
  ipcMain.handle('n8n:connect', allowed(async () => { const r = await connect(); return { ...view(), ...r }; }));
  // forget the address and the token; the backups stay
  ipcMain.handle('n8n:disconnect', allowed(async () => {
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
function stopForLevel() { stop(); }
function startAgain() { if (readConfig() && !isOffline()) connect().catch(() => {}); }

module.exports = { register, owns, check, call, enabledTools, stop: stopForLevel, startAgain, view, SECRET_KEY };
module.exports.errorCode = errorCode;

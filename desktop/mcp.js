// MCP servers of the user (docs/roadmap-2026-12.md, R6; docs/connections.md): the list in the profile folder
// (mcp-servers.json), the running connections, and the IPC for Settings and the tool card in the chat. The protocol is in
// mcp-client.js; the catalog, risk tiers and pins in connections-core.js; the per-call rules in tool-policy.js.
// Three kinds of servers share this list: "manual" (Settings › Local Tools), "catalog" and "bundle" (Settings ›
// Connections, connections.js). Secrets are never in this list: only the names under which Windows Credential Manager
// keeps them.
const { app } = require('electron');
const fs = require('fs');
const path = require('path');
const client = require('./mcp-client');
const core = require('./connections-core');
const { t } = require('./i18n');
const { createPolicy } = require('./tool-policy');
const perms = require('./permissions');
const { getShared } = require('./netguard');
const { featureOn } = require('./platform-features');
const n8n = require('./n8n');
const toolArgs = require('./tool-args');
const argRules = require('./arg-rules');
const resultRules = require('./result-rules');
const fileSearch = require('./file-search-core'); // StarkLLM's own reading tool of a Files connection
const safePath = require('./safe-path'); // paths on another computer are refused as text

const MAX_SERVERS = 24;
const connections = new Map(); // server id -> { conn, tools, raw, server, error }
let isOffline = () => false;
let policy = createPolicy();
let secretStore = null; // set by connections.js (secret-store.js)
let confirm = null; // the native questions (native-confirm.js); without them nothing that needs one is done
let resolveLaunch = () => null; // set by connections.js: catalog and bundle entries -> { command, args, env }
let folders = null; // set by connections.js: asks for the folder an older version did not ask for (connection-folder.js)
let log = () => {};

function file() {
  return path.join(app.getPath('userData'), 'mcp-servers.json');
}

function readServers() {
  try {
    const list = JSON.parse(fs.readFileSync(file(), 'utf8'));
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function writeServers(list) {
  fs.writeFileSync(file(), JSON.stringify(list.slice(0, MAX_SERVERS), null, 1));
}

function updateServer(id, fn) {
  const list = readServers().map((s) => (s.id === id ? fn(s) : s));
  writeServers(list);
  return list.find((s) => s.id === id);
}

// the user's environment without secrets, plus the variables the user set for this server
function serverEnv(extra) {
  const env = {};
  for (const [k, v] of Object.entries(process.env)) {
    if (/token|secret|passw|pwd$|api_?key|private|credential|^starkllm|^electron|^aws_|^azure_|^gh_|^github_/i.test(k)) continue;
    // another package index, start-up code or search path of the user's own tools does not reach ours
    if (/^(uv_|pip_|npm_config_|node_options$|node_path$|python(path|home|startup|inspect|userbase)$|ld_preload$|ld_library_path$|dyld_)/i.test(k)) continue;
    env[k] = v;
  }
  for (const [k, v] of Object.entries(extra || {})) if (/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(k)) env[k] = String(v).slice(0, 4000);
  return env;
}

// a server from the Settings form -> the stored entry, or null
function cleanServer(input, id) {
  const name = String((input && input.name) || '').trim().slice(0, 60);
  const transport = input && input.transport === 'http' ? 'http' : 'stdio';
  if (!name) return null;
  const entry = { id, name, transport, kind: 'manual', enabledTools: [] };
  if (transport === 'http') {
    const url = client.localUrl(input.url);
    if (!url) return null;
    entry.url = url;
  } else {
    const command = String(input.command || '').trim().slice(0, 500);
    if (!command) return null;
    entry.command = command;
    entry.args = (Array.isArray(input.args) ? input.args : String(input.args || '').split(/\s+/)).map((a) => String(a)).filter(Boolean).slice(0, 40);
    entry.env = {};
    for (const [k, v] of Object.entries(input.env || {})) if (/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(k)) entry.env[k] = String(v).slice(0, 4000);
  }
  // never a server that listens on every network interface
  if (core.checkBinding({ args: entry.args || [], env: entry.env || {}, url: entry.url || '' })) return null;
  return entry;
}

// ── tiers of a server's tools ──
// catalog entries carry the catalog's rules. Other servers (added by hand, a .mcpb bundle) have none: every tool is "exec"
// (each call is asked in a dialog of the main process). Their own output counts as untrusted.
function toolTier(entry, tool) {
  if (fileSearch.isSearch(entry, tool)) return 'read';
  return entry.rules ? core.tierOf(entry.rules, tool) : core.guessTier(tool);
}
function toolLocked(entry, tool) {
  const tier = toolTier(entry, tool);
  if (tier === 'blocked') return 'blocked';
  if (entry.readOnly && tier !== 'read') return 'read-only';
  if ((entry.changedTools || []).includes(tool)) return 'changed';
  return '';
}
const untrustedOutput = (entry, tool) => (entry.rules ? core.isUntrustedOutput(entry.rules, tool) : true);

function stop(id) {
  const c = connections.get(id);
  if (c && c.conn) c.conn.close();
  connections.delete(id);
  return c && c.conn;
}

// stops the server and waits (at most 10 s) until its program is gone: its files can be replaced or removed then
async function stopAndWait(id) {
  const conn = stop(id);
  if (!conn || !conn.ended) return;
  let timer;
  await Promise.race([conn.ended, new Promise((resolve) => { timer = setTimeout(resolve, 10000); })]);
  clearTimeout(timer);
}

const isRunning = (id) => Boolean((connections.get(id) || {}).conn);

function stopAll() {
  for (const id of Array.from(connections.keys())) stop(id); // a copy: stop() deletes from the map
}

// Closing the privacy switch (Offline, Confidential) stops the tool servers; back on Connected, those that ran before
// start again (startAgain), and only those. A server the user stopped meanwhile is not started again.
let resume = new Set();
function stopForLevel() {
  for (const [id, c] of connections) if (c.conn) resume.add(id);
  stopAll();
  policy.stopAll();
  n8n.stop();
}
function startAgain() {
  if (isOffline()) return [];
  const again = readServers().filter((s) => resume.has(s.id) && !(connections.get(s.id) || {}).conn);
  resume = new Set();
  for (const s of again) start(s).catch((e) => log(`MCP server ${s.name} did not start again: ${e.message}`));
  n8n.startAgain();
  return again.map((s) => s.id);
}

const fillSecrets = (s, values) => String(s).replace(/\$\{secret:([\w-]+)\}/g, (_, k) => (values[k] == null ? '' : values[k]));

async function readSecrets(entry) {
  const values = {};
  for (const [field, ref] of Object.entries(entry.secretRefs || {})) {
    if (!secretStore) throw new Error('secrets are not available');
    const v = await secretStore.get(ref);
    if (v == null) throw new Error('a saved secret of this connection is missing: remove the connection and add it again');
    values[field] = v;
  }
  return values;
}

async function start(entry) {
  stop(entry.id);
  if (entry.transport !== 'http' && !featureOn('programConnections')) throw new Error('not-on-mac');
  if (isOffline()) throw new Error('StarkLLM is fully offline: tool servers are off.');
  const bind = core.checkBinding({ args: entry.args || [], env: entry.env || {}, url: entry.url || '', allowLan: Boolean(entry.allowLan) });
  if (bind) throw new Error(bind === 'binds-all' ? 'refused: this server would listen on every network interface (0.0.0.0)' : `refused: ${bind}`);
  const secrets = await readSecrets(entry);
  let conn;
  if (entry.transport === 'http') {
    const headers = {};
    for (const [h, spec] of Object.entries(entry.secretHeaders || {})) headers[h] = String(spec.format || '{value}').replace('{value}', secrets[spec.field] || '');
    let base = fetch;
    if (entry.tls === 'pin') {
      const { pinnedFetch } = require('./pinned-https');
      base = pinnedFetch({ pin: entry.tlsPin || '', onPin: (fp) => updateServer(entry.id, (s) => ({ ...s, tlsPin: fp })) });
    }
    const purpose = entry.allowLan ? `A connection on the home network: ${entry.name}` : 'A tool server (MCP) on this computer';
    conn = new client.HttpConnection({ url: entry.url, allowLan: Boolean(entry.allowLan), headers, fetchFn: getShared().wrapFetch(base, 'mcp', purpose) });
  } else {
    const launch = entry.kind && entry.kind !== 'manual' ? resolveLaunch(entry) : null;
    if (entry.kind && entry.kind !== 'manual' && !launch) throw new Error('this connection is not installed');
    const secretEnv = {};
    for (const [k, field] of Object.entries(entry.secretEnv || {})) secretEnv[k] = secrets[field] || '';
    conn = new client.StdioConnection({
      command: launch ? launch.command : entry.command,
      args: [...(launch ? launch.args : []), ...(entry.args || []).map((a) => fillSecrets(a, secrets))],
      cwd: entry.cwd || undefined,
      env: serverEnv({ ...entry.env, ...(launch && launch.env), ...secretEnv }),
    });
  }
  try {
    const r = await client.connect(conn);
    // the switch closed while it started: it does not stay, and it starts again with the others
    if (isOffline()) { resume.add(entry.id); throw new Error('StarkLLM is fully offline: tool servers are off.'); }
    let current = readServers().find((s) => s.id === entry.id) || entry;
    // pins: taken at the first start after installation; a later change of a tool turns it off until the user looks again
    if (!current.pins) {
      current = updateServer(entry.id, (s) => ({ ...s, ...core.pinned(r.raw), changedTools: [] })) || current;
    } else {
      const cmp = core.comparePins(current.pins, r.raw);
      // an installation of before: the texts of the tools that are still the pinned ones are kept for a later comparison
      if (!current.pinned) current = updateServer(entry.id, (s) => ({ ...s, pinned: core.pinnedTexts(r.raw.filter((t) => !cmp.changed.includes(t.name) && !cmp.added.includes(t.name))) })) || current;
      const changed = [...cmp.changed, ...cmp.added];
      if (changed.length) {
        log(`MCP server ${entry.name}: tools changed since installation: ${changed.join(', ')}`);
        current = updateServer(entry.id, (s) => ({ ...s, changedTools: [...new Set([...(s.changedTools || []), ...changed])], enabledTools: (s.enabledTools || []).filter((t) => !changed.includes(t)) })) || current;
      }
    }
    connections.set(entry.id, { conn, tools: fileSearch.withSearch(entry, r.tools), raw: r.raw, server: r.server, error: '' });
    return r;
  } catch (e) {
    conn.close();
    let why = String(e.message || e);
    if (client.blockedByWindows(`${why}\n${conn.stderr || ''}`)) {
      log(`MCP server ${entry.name}: blocked by Windows: ${why}`);
      why = t('Windows blocked a program file of this connection. Smart App Control or another rule on this computer does not allow it. Remove the connection and add it again; if that does not help, please report it on the StarkLLM page on GitHub.');
    }
    connections.set(entry.id, { conn: null, tools: [], raw: [], server: null, error: why.slice(0, 400) });
    throw why === String(e.message || e) ? e : new Error(why);
  }
}

function view() {
  return readServers().map((s) => {
    const c = connections.get(s.id);
    const tools = ((c && c.tools) || []).map((t) => ({ ...t, tier: toolTier(s, t.name), locked: toolLocked(s, t.name) }));
    return {
      id: s.id, name: s.name, transport: s.transport, kind: s.kind || 'manual', catalogId: s.catalogId || '', command: s.command || '', args: s.args || [], url: s.url || '',
      envNames: Object.keys(s.env || {}), enabledTools: fileSearch.enabledNames(s), readOnly: Boolean(s.readOnly), allowLan: Boolean(s.allowLan), onInternet: Boolean(s.onInternet),
      changedTools: s.changedTools || [], secretNames: Object.keys(s.secretRefs || {}),
      needsFolder: Boolean(folders && folders.missing(s)),
      running: Boolean(c && c.conn), error: (c && c.error) || '', tools, server: (c && c.server) || null,
    };
  });
}

// the tools the user turned on, of the servers that run: for the model's prompt (names ext__<server>__<tool>)
function enabledTools(opts = {}) {
  const out = [...n8n.enabledTools(opts)]; // the user's own n8n (n8n.js), first: the list has room for 30
  for (const s of readServers()) {
    const c = connections.get(s.id);
    if (!c || !c.conn) continue;
    const on = fileSearch.enabledNames(s);
    for (const t of c.tools) {
      if (on.includes(t.name) && !toolLocked(s, t.name) && perms.levels().standing(s.id, toolTier(s, t.name)) !== 'never') {
        const names = fileSearch.hasSearch(s) && t.name === 'search_files' ? `${fileSearch.NAMES_ONLY} ${on.includes(fileSearch.NAME) ? `For a word inside files use ${client.externalName(s.id, fileSearch.NAME)}.` : 'For a word inside files read the files.'} ` : '';
        // tier: the engine tells a tool that only reads from one that can change something (services/change_claims.py)
        out.push({ name: client.externalName(s.id, t.name), description: `${names}${t.description} (tool of "${s.name}")`.slice(0, 700), parameters: t.parameters, roots: core.rootsOf(s), tier: toolTier(s, t.name) });
      }
    }
  }
  return out.slice(0, 30);
}

// the JSON schema of a tool as its server sent it (mcp-client.js cleanTool)
function toolSchema(l) {
  const t = (l.c.tools || []).find((x) => x.name === l.p.tool);
  return (t && t.parameters) || {};
}

function lookup(name) {
  const p = client.parseExternalName(name);
  if (!p) return { error: 'unknown-tool' };
  const s = readServers().find((x) => x.id === p.serverId);
  const c = connections.get(p.serverId);
  if (!s || !c || !c.conn) return { error: 'not-running' };
  if (!c.tools.some((t) => t.name === p.tool)) return { error: 'tool-off' };
  return { p, s, c, tier: toolTier(s, p.tool) };
}

function register(ipcMain, { fromApp, offline = () => false, log: logFn = () => {}, auditFile = null, taintFile = null, confirm: ask = null }) {
  isOffline = offline;
  log = logFn;
  confirm = ask;
  policy = createPolicy({ auditFile, taintFile, standing: (id, tier) => perms.levels().standing(id, tier) }); // permissions.js
  n8n.useAudit((entry) => policy.audit(entry)); // restores from Settings › Your own n8n are in the call log too
  const allowed = (fn) => async (event, ...args) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      return await fn(event, ...args);
    } catch (e) {
      return { error: e && e.code === 'STARKLLM_BUSY' ? 'busy' : 'failed', message: String(e.message || e).slice(0, 300) };
    }
  };
  ipcMain.handle('mcp:list', allowed(async () => ({ servers: view() })));
  ipcMain.handle('mcp:add', allowed(async (_e, input) => {
    const list = readServers();
    if (list.length >= MAX_SERVERS) return { error: 'too-many' };
    const entry = cleanServer(input, `s${Date.now().toString(36)}`);
    if (!entry) return { error: 'invalid' };
    if (entry.transport !== 'http' && !featureOn('programConnections')) return { error: 'not-on-mac' };
    if (!confirm || !(await confirm.addServer(entry))) return { error: 'cancelled' };
    if (readServers().length >= MAX_SERVERS) return { error: 'too-many' };
    writeServers([...readServers(), entry]);
    log(`MCP server added: ${entry.name} (${entry.transport})`);
    try { await start(entry); } catch { /* shown in the list */ }
    return { ok: true, servers: view() };
  }));
  ipcMain.handle('mcp:remove', allowed(async (_e, id) => {
    stop(String(id));
    writeServers(readServers().filter((s) => s.id !== String(id)));
    return { ok: true, servers: view() };
  }));
  ipcMain.handle('mcp:start', allowed(async (_e, id) => {
    const entry = readServers().find((s) => s.id === String(id));
    if (!entry) return { error: 'unknown' };
    await start(entry);
    return { ok: true, servers: view() };
  }));
  ipcMain.handle('mcp:stop', allowed(async (_e, id) => { resume.delete(String(id)); stop(String(id)); return { ok: true, servers: view() }; }));
  ipcMain.handle('mcp:set-tool', allowed(async (_e, id, tool, on) => {
    const entry = readServers().find((s) => s.id === String(id));
    if (!entry) return { error: 'unknown' };
    const locked = toolLocked(entry, String(tool));
    if (on && locked) return { error: `tool-${locked}`, servers: view() };
    updateServer(entry.id, (s) => {
      const set = new Set(s.enabledTools || []);
      if (on) set.add(String(tool)); else set.delete(String(tool));
      return { ...s, enabledTools: [...set].slice(0, 100), ...(fileSearch.isSearch(s, String(tool)) ? { searchChosen: true } : {}) };
    });
    return { ok: true, servers: view() };
  }));
  // the user looked at the changed tools: pin them again (they stay off until turned on)
  ipcMain.handle('mcp:accept-changes', allowed(async (_e, id) => {
    const c = connections.get(String(id));
    const entry = readServers().find((s) => s.id === String(id));
    if (!c || !c.conn || !entry) return { error: 'not-running' };
    const shown = JSON.stringify(c.raw);
    const tools = c.raw.filter((t) => (entry.changedTools || []).includes(t.name)).map((t) => ({ name: t.name, ...core.toolText(t), before: Object.hasOwn(entry.pinned || {}, t.name) ? entry.pinned[t.name] : null }));
    if (tools.length && (!confirm || !(await confirm.acceptTools({ server: entry.name, tools })))) return { error: 'cancelled', servers: view() };
    // exactly what was shown, still running
    if (connections.get(String(id)) !== c || !c.conn || JSON.stringify(c.raw) !== shown) return { error: 'not-running', servers: view() };
    updateServer(String(id), (s) => ({ ...s, ...core.pinned(c.raw), changedTools: [] }));
    return { ok: true, servers: view() };
  }));
  ipcMain.handle('mcp:enabled-tools', allowed(async (_e, o) => ({ tools: enabledTools({ model: o && typeof o.model === 'string' ? o.model : '' }) })));
  // what the tool card must ask: { tier, ask, canAllowSession, needsCheck, ... }
  // with the model's arguments: a required path it left out is filled with the connection's only folder, so the card
  // shows what will run (§52)
  // content: the page says that documents, mails or web pages are in this chat (it can only make the rules stricter)
  ipcMain.handle('mcp:check', allowed(async (_e, name, chatId, args, content) => {
    if (n8n.owns(name)) return n8n.check(name, chatId, content, policy, t('your documents, mails or web pages'), args);
    const l = lookup(name);
    if (l.error) return l;
    if (content === true) policy.noteResult({ chatId, untrusted: true, server: t('your documents, mails or web pages'), tool: 'StarkLLM' });
    const roots = core.rootsOf(l.s);
    const fill = args && typeof args === 'object' ? core.fillToolArgs(toolSchema(l), core.confirmArg(toolSchema(l), args, { tier: l.tier, rules: l.s.rules }), roots) : null;
    const c = policy.check({ serverId: l.s.id, tool: l.p.tool, tier: l.tier, chatId });
    // a tool that can run programs, send or delete: the main process asks (mcp:call), with the second tick when it is needed
    if (l.tier === 'exec') Object.assign(c, { native: true, needsCheck: false, canAllowSession: false });
    return { ok: true, ...c, server: l.s.name, roots, fill };
  }));
  ipcMain.handle('mcp:allow-session', allowed(async (_e, name, chatId) => {
    const l = lookup(name);
    if (l.error) return l;
    if (!l.s.rules && l.tier === 'exec') return { error: 'not-read-tool' };
    if (!l.s.rules) return { ok: true };
    return policy.allowSession({ serverId: l.s.id, tool: l.p.tool, tier: l.tier, chatId }) ? { ok: true } : { error: 'not-read-tool' };
  }));
  // one call, after the user's yes in the tool card of the chat (or a read tool allowed for this session)
  ipcMain.handle('mcp:call', allowed(async (event, name, args, approval) => {
    // the user's n8n: list, explain, create, edit and test without a question; activate and delete after the yes (n8n.js)
    if (n8n.owns(name)) return n8n.call(name, args, approval, policy, t('your documents, mails or web pages'));
    let l = lookup(name);
    if (l.error) return l;
    if (!fileSearch.enabledNames(l.s).includes(l.p.tool) || toolLocked(l.s, l.p.tool)) return { error: 'tool-off' };
    if (isOffline()) return { error: 'offline' };
    const a = approval && typeof approval === 'object' ? approval : {};
    // the first use of a connection without the folder it needs: asked now, then it starts again and the call goes on
    if (folders && folders.missing(l.s) && (a.confirmed === true || !policy.check({ serverId: l.s.id, tool: l.p.tool, tier: l.tier, chatId: a.chatId }).ask)) {
      const given = await folders.ask(l.s.id, event);
      if (given.error) return given;
      l = lookup(name);
      if (l.error) return l;
      if (!fileSearch.enabledNames(l.s).includes(l.p.tool) || toolLocked(l.s, l.p.tool)) return { error: 'tool-off' };
      if (isOffline()) return { error: 'offline' };
    }
    const { p, s, c, tier } = l;
    if (a.content === true) policy.noteResult({ chatId: a.chatId, untrusted: true, server: t('your documents, mails or web pages'), tool: 'StarkLLM' });
    const roots = core.rootsOf(s);
    const fill = core.fillToolArgs(toolSchema(l), core.confirmArg(toolSchema(l), args, { tier, rules: s.rules }), roots);
    args = fill.args;
    const base = { server: s.name, serverId: s.id, tool: p.tool, tier, args };
    // a path on another computer or a device (\\host\share, //host/x, \\?\UNC, file://host/x) is not given to any
    // connection, unless it lies in a folder the user chose: opening it would sign in to that computer (safe-path.js)
    const elsewhere = safePath.otherPlaceArgs(args, roots);
    if (elsewhere.length) {
      policy.audit({ ...base, outcome: 'invalid', error: `path on another computer: ${elsewhere.join(', ')}` });
      return { ok: true, result: `Error: ${elsewhere.join(', ')} names a path on another computer or a device. Only files on this computer, inside the folders chosen for this connection, can be used. Nothing was done.`, tier, invalid: true, filled: fill.filled };
    }
    // an argument with a rule of the catalog (arg-rules.js): only a file inside the chosen folders, handed over as the real
    // path that was checked; before the question below, so the dialog shows what the server will get
    const ruled = await argRules.applyArgRules(s.rules && s.rules.argRules, p.tool, args, roots);
    if (ruled.refused.length) {
      policy.audit({ ...base, outcome: 'invalid', error: `argument rule: ${ruled.refused.map((x) => `${x.arg} ${x.why}`).join(', ')}` });
      return { ok: true, result: argRules.refusedText(p.tool, ruled.refused, roots), tier, invalid: true, filled: fill.filled };
    }
    args = ruled.args;
    base.args = args;
    // the page's yes is enough for reading and writing; a tool that can run programs, send or delete runs only after the
    // yes in a dialog of the main process, which shows exactly these arguments (the page cannot answer it)
    const given = { confirmed: a.confirmed === true, checked: a.checked === true };
    if (tier === 'exec') {
      given.checked = false;
      if (given.confirmed && !fill.missing.length) {
        const c0 = policy.check({ serverId: s.id, tool: p.tool, tier, chatId: a.chatId });
        const yes = confirm ? await confirm.runTool({ server: s.name, tool: p.tool, args, taintedBy: c0.needsCheck ? c0.taintedBy : '' }) : false;
        if (!yes) {
          policy.audit({ ...base, outcome: 'refused', error: 'cancelled' });
          return { error: 'cancelled' };
        }
        given.checked = true;
        // meanwhile the server may have ended, the tool may be off, or StarkLLM may be offline
        const again = lookup(name);
        if (again.error) return again;
        if (again.c.conn !== c.conn || again.tier !== tier) return { error: 'not-running' };
        if (!fileSearch.enabledNames(again.s).includes(p.tool) || toolLocked(again.s, p.tool)) return { error: 'tool-off' };
        if (isOffline()) return { error: 'offline' };
        // untrusted content came into the chat while the question was open: ask again with the warning
        if (!c0.needsCheck && policy.check({ serverId: s.id, tool: p.tool, tier, chatId: a.chatId }).needsCheck) given.checked = false;
      }
    }
    const auth = policy.authorize({ serverId: s.id, tool: p.tool, tier, chatId: a.chatId, approval: given });
    if (!auth.ok) {
      policy.audit({ ...base, outcome: 'refused', error: auth.error });
      return { error: auth.error };
    }
    // a required argument is missing: the tool does not run, and the model gets a result it can call again with
    if (fill.missing.length) {
      policy.audit({ ...base, outcome: 'invalid', error: `missing: ${fill.missing.join(', ')}` });
      return { ok: true, result: core.missingArgsText(p.tool, fill.missing, roots), tier, invalid: true, filled: fill.filled };
    }
    // arguments the tool's input schema does not allow: the tool does not run, the model is told what is wrong (#569)
    const wrong = toolArgs.check(args, toolSchema(l));
    if (wrong.length) {
      policy.audit({ ...base, outcome: 'invalid', error: wrong.join('; ').slice(0, 300) });
      return { ok: true, result: toolArgs.note(name, wrong), tier, invalid: true, filled: fill.filled };
    }
    log(`MCP call: ${s.name} / ${p.tool} (${tier})`);
    const t0 = Date.now();
    try {
      const own = (c.tools.find((x) => x.name === p.tool) || {}).own;
      const { text, isError } = own ? client.ownResult(await fileSearch.search(roots, args)) : await client.callTool(c.conn, p.tool, args);
      policy.audit({ ...base, resultBytes: Buffer.byteLength(text, 'utf8'), ms: Date.now() - t0, auto: auth.auto, ...(isError ? { outcome: 'error', error: text.slice(client.TOOL_ERROR.length).trim() } : {}) });
      policy.noteResult({ chatId: a.chatId, untrusted: untrustedOutput(s, p.tool), server: s.name, serverId: s.id, tool: p.tool });
      // a document without text (a scan) is not "empty": the assistant gets a note instead (result-rules.js)
      if (!isError && resultRules.nearlyEmpty(s.rules && s.rules.emptyResult, p.tool, text)) {
        return { ok: true, result: resultRules.emptyNote(), tier, filled: fill.filled, noText: true };
      }
      return { ok: true, result: text, tier, filled: fill.filled, ...(isError ? { toolError: true } : {}) };
    } catch (e) {
      policy.audit({ ...base, outcome: 'error', error: e.message, ms: Date.now() - t0 });
      throw e;
    }
  }));
  // "Stop all connections": every server ends, allowances for this session are gone
  ipcMain.handle('mcp:stop-all', allowed(async () => { resume = new Set(); stopAll(); policy.stopAll(); log('MCP: all connections stopped by the user'); return { ok: true, servers: view() }; }));
  ipcMain.handle('mcp:audit', allowed(async (_e, limit) => ({ entries: policy.auditList(Math.min(Number(limit) || 200, 2000)) })));

  // the servers the user added start with StarkLLM (when it is online)
  setTimeout(() => {
    if (isOffline()) { for (const s of readServers()) resume.add(s.id); return; } // they start when it is Connected again
    for (const s of readServers()) start(s).catch((e) => log(`MCP server ${s.name} did not start: ${e.message}`));
  }, 5000);
}

// the secrets of connections (secret-store.js), for n8n.js
const secrets = () => secretStore;

function configure({ secrets, launch, folder }) {
  if (secrets) secretStore = secrets;
  if (launch) resolveLaunch = launch;
  if (folder) folders = folder;
}

module.exports = {
  register, configure, stopAll, cleanServer, serverEnv, readServers, writeServers, updateServer, start, stop, stopAndWait, isRunning, view, toolTier, toolLocked,
  stopEverything: stopForLevel, startAgain, MAX_SERVERS, secrets,
};

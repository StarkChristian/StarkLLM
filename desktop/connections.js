// Settings › Connections (docs/connections.md): the catalog of apps, the installation of a catalog entry or a .mcpb
// bundle through the runtimes StarkLLM brings, and the secrets in Windows Credential Manager. The servers themselves are
// run by mcp.js (the same list as Settings › Local Tools), so every rule there applies: tools start off, each call asks.
// Package downloads go through the network layer (netguard, feature "connection_install") and are refused while fully
// offline.
const { app, dialog, BrowserWindow } = require('electron');
const keychain = require('./keychain-gate');
const { execFile, spawn } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const core = require('./connections-core');
const runtimes = require('./runtimes');
const localTimezone = require('./local-timezone');
const mcpb = require('./mcpb');
const { guardGroup, groups } = require('./process-group');
const mcp = require('./mcp');
const { createSecretStore } = require('./secret-store');
const { createFolderQuestion } = require('./connection-folder');
const { getShared } = require('./netguard');
const { system32 } = require('./programs');
const { featureOn } = require('./platform-features');

const STEP_MINUTES = 15;
let catalog = null;
let paths = null;
let secrets = null;
let isOffline = () => false;
let log = () => {};
let confirm = null; // the native questions (native-confirm.js)
let pendingBundle = ''; // a .mcpb file opened with StarkLLM (file association), until the Settings page takes it
const previews = new Map(); // token -> { file, info, at }
const chosenFolders = new Set(); // chosen in the folder dialog of this run: only these become folders of a connection

const cat = () => {
  if (!catalog) catalog = core.loadCatalog();
  return catalog;
};
const findEntry = (id) => cat().entries.find((e) => e.id === id);
const onInternet = (entry, form) => core.onInternet(entry, form.values);

// ends a program together with everything it started; endGroup: of guardGroup (macOS, Linux)
function endProgram(child, endGroup) {
  if (process.platform === 'win32' && child.pid) {
    execFile(system32('taskkill'), ['/pid', String(child.pid), '/T', '/F'], { windowsHide: true }, () => {});
  } else {
    endGroup();
    try { child.kill(); } catch { /* gone */ }
  }
}

// one command of an installation; host: announced to netguard first (refused while fully offline)
function runStep(step, { spawnFn = spawn, guard = getShared() } = {}) {
  if (!featureOn('programConnections')) return Promise.reject(new Error('not-on-mac'));
  return new Promise((resolve, reject) => {
    let handle = null;
    try {
      if (step.host) handle = guard.begin('connection_install', step.host, step.purpose || 'Connection package', { method: 'GET' });
    } catch (e) {
      reject(e);
      return;
    }
    let child;
    try {
      child = spawnFn(step.command, step.args, { env: mcp.serverEnv(step.env), windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], detached: groups });
    } catch (e) {
      if (handle) handle.fail(e);
      reject(e);
      return;
    }
    const endGroup = guardGroup(child); // a step that hangs ends with what it started, also when StarkLLM quits
    let out = '';
    let err = '';
    const timer = setTimeout(() => { endGroup(); try { child.kill(); } catch { /* gone */ } }, STEP_MINUTES * 60 * 1000);
    // the privacy switch closed: the program ends with everything it started; nothing it left counts as installed
    const closed = handle && handle.signal;
    const end = () => endProgram(child, endGroup);
    if (closed) closed.addEventListener('abort', end, { once: true });
    // over: its number may belong to another program by the time the switch closes
    const over = () => { clearTimeout(timer); if (closed) closed.removeEventListener('abort', end); };
    child.stdout.on('data', (b) => { out = (out + b.toString('utf8')).slice(-20000); });
    child.stderr.on('data', (b) => { err = (err + b.toString('utf8')).slice(-20000); });
    child.on('error', (e) => { over(); if (handle) handle.fail(e); reject(new Error(`could not start ${path.basename(step.command)}: ${e.message}`)); });
    child.on('close', (code) => {
      over();
      if (closed && closed.aborted) {
        handle.fail(closed.reason);
        reject(closed.reason);
      } else if (code === 0) {
        if (handle) handle.finish({ status: 0 });
        resolve({ stdout: out, stderr: err });
      } else {
        const e = new Error(`${path.basename(step.command)} ended with code ${code}: ${(err || out).trim().split('\n').slice(-3).join(' ').slice(0, 300)}`);
        if (handle) handle.fail(e);
        reject(e);
      }
    });
  });
}

async function runSteps(steps, { onProgress = () => {}, ...opts } = {}) {
  const captured = {};
  for (let i = 0; i < steps.length; i++) {
    onProgress({ step: i + 1, total: steps.length, label: steps[i].purpose || path.basename(steps[i].command) });
    const r = await runStep(steps[i], opts);
    if (steps[i].capture) captured[steps[i].capture] = r.stdout.trim().split(/\r?\n/).pop();
  }
  return captured;
}

// the program a catalog or bundle entry starts (mcp.js asks before each start)
function launchFor(server) {
  if (server.kind === 'bundle') {
    // a bundle installed by a run from source, where the development Electron was its Node
    if (paths && server.command === process.execPath) {
      const node = runtimes.nodeCommand(paths, { packaged: app.isPackaged });
      return node && { command: node.command, args: [], env: node.env };
    }
    return { command: server.command, args: [], env: {} };
  }
  const entry = findEntry(server.catalogId);
  if (!entry || !paths) return null;
  // a program that needs the time zone of this PC named (Time): asked at each start, so a changed zone counts
  const launch = localTimezone.withTimezone(runtimes.launchCommand(entry, paths), entry);
  if (!launch || launch.command !== paths.node) return launch;
  const node = runtimes.nodeCommand(paths, { packaged: app.isPackaged });
  if (!node) return null;
  return { ...launch, command: node.command, env: { ...launch.env, ...node.env } };
}

function runtimeReady(entry) {
  const rt = entry.package && entry.package.runtime;
  const pythonReady = (v) => fs.existsSync(paths.uv) && (!paths.python[v] || fs.existsSync(paths.python[v]));
  if (rt === 'uv') return pythonReady(entry.package.python);
  if (rt === 'builtin') return Boolean(runtimes.nodeCommand(paths, { packaged: app.isPackaged }));
  if (rt === 'npm') return fs.existsSync(paths.node) && fs.existsSync(paths.npmCli) && (!entry.package.python || pythonReady(entry.package.python));
  return true;
}

async function saveSecrets(serverId, values) {
  const refs = {};
  for (const [field, value] of Object.entries(values)) {
    const ref = `${serverId}/${field}`;
    await secrets.set(ref, value);
    refs[field] = ref;
  }
  return refs;
}

async function removeSecrets(server) {
  for (const ref of Object.values(server.secretRefs || {})) {
    try { await secrets.remove(ref); } catch (e) { log(`Connections: could not remove a secret: ${e.message}`); }
  }
}

const newId = () => `c${Date.now().toString(36)}${crypto.randomBytes(2).toString('hex')}`;

async function installCatalog(id, values, { acknowledged = false, lang = 'en', onProgress = () => {} } = {}) {
  const entry = findEntry(String(id));
  if (!entry || entry.status !== 'ready' || !core.onPlatform(entry)) return { error: 'unknown' };
  if (core.startsProgram(entry) && !featureOn('programConnections')) return { error: 'not-on-mac' };
  if (entry.advanced && acknowledged !== true) return { error: 'needs-acknowledgement' };
  if (mcp.readServers().length >= mcp.MAX_SERVERS) return { error: 'too-many' };
  const form = core.applyForm(entry, values || {}, { chosen: (f) => chosenFolders.has(f) });
  if (!form.ok) return { error: 'invalid', errors: form.errors };
  if (isOffline()) return { error: 'offline' };
  if (!runtimeReady(entry)) return { error: 'runtime-missing' };
  if (entry.advanced) {
    const pkg = entry.package ? [entry.package.name, entry.package.version].filter(Boolean).join(' ') : '';
    if (!confirm || !(await confirm.installAdvanced({ name: core.text(entry.name, lang, cat().texts), publisher: entry.publisher, pkg, args: form.args, env: form.env }))) return { error: 'cancelled' };
  } else if (form.unlocked.length) {
    const folders = (entry.fields || []).filter((f) => f.kind === 'folder' && form.values[f.id]).map((f) => form.values[f.id]);
    if (!confirm || !(await confirm.installWritable({ name: core.text(entry.name, lang, cat().texts), folders, args: form.args, env: form.env, internet: onInternet(entry, form) }))) return { error: 'cancelled' };
  } else {
    // every other installation asks too: the program comes from another publisher (docs/connections.md)
    const folders = (entry.fields || []).filter((f) => f.kind === 'folder' && form.values[f.id]).map((f) => form.values[f.id]);
    const address = (entry.fields || []).filter((f) => f.kind === 'url' && form.values[f.id]).map((f) => form.values[f.id])[0] || entry.url || '';
    const pkg = entry.package && entry.package.name ? `${entry.package.name} ${entry.package.version}` : '';
    if (!confirm || !(await confirm.installEntry({ name: core.text(entry.name, lang, cat().texts), publisher: entry.publisher, pkg, source: core.sourceOf(entry), builtin: (entry.package || {}).runtime === 'builtin', address, folders, setupSource: core.setupSourceOf(entry), sizeMb: (entry.package || {}).sizeMb || null, internet: onInternet(entry, form) }))) return { error: 'cancelled' };
  }
  // the same entry once more (a second folder or repository) while the first one runs: its program is there already, and
  // replacing it would delete the files under the running one. Another version: the running ones stop for the installation.
  const running = mcp.readServers().filter((s) => s.kind === 'catalog' && s.catalogId === entry.id && mcp.isRunning(s.id));
  const inPlace = running.some((s) => s.version === entry.package.version);
  const steps = runtimes.installSteps(entry, paths).filter((s) => !inPlace || s.capture);
  let captured;
  try {
    if (!inPlace) for (const s of running) await mcp.stopAndWait(s.id);
    captured = await runSteps(steps, { onProgress });
  } finally {
    if (!inPlace) for (const s of running) mcp.start(s).catch((e) => log(`MCP server ${s.name} did not start again: ${e.message}`));
  }
  const env = { ...form.env };
  if (entry.package.pythonEnv && captured.python) env[entry.package.pythonEnv] = captured.python;
  // a program that keeps its own files (DaVinci Resolve's helper): inside StarkLLM's folder, not in the user's profile
  Object.assign(env, runtimes.dataDirEnv(entry, paths));
  // the setup of the entry (the Blender add-on, the GIMP plug-in ...), with the program that was just installed
  const launch = launchFor({ kind: 'catalog', catalogId: entry.id });
  const setup = runtimes.setupSteps(entry, paths, env).map((s) => (s.python ? s : { ...s, command: launch.command, args: [...launch.args, ...s.setupArgs], env: { ...s.env, ...launch.env } }));
  // DaVinci Resolve's setup ends with a check that needs Resolve itself: without it the helper is still in place, and the
  // server says what is missing when it is used
  let setupWarning = '';
  if (setup.length) {
    try {
      await runSteps(setup, { onProgress });
    } catch (e) {
      if (!entry.package.setupOptional || e.code === 'STARKLLM_OFFLINE') throw e;
      setupWarning = String(e.message || e).slice(0, 300);
      log(`Connection ${entry.id}: setup incomplete: ${setupWarning}`);
    }
  }
  const serverId = newId();
  const secretRefs = await saveSecrets(serverId, form.secrets);
  const server = {
    id: serverId,
    name: core.text(entry.name, lang, cat().texts),
    transport: entry.transport,
    kind: 'catalog',
    catalogId: entry.id,
    version: (entry.package && entry.package.version) || '',
    args: form.args,
    // the folders the connection may read: named to the model, and the path of a call that has none (§52)
    roots: (entry.fields || []).filter((f) => f.kind === 'folder' && form.values[f.id]).map((f) => form.values[f.id]),
    env,
    url: form.url || '',
    secretRefs,
    secretEnv: form.secretEnv,
    secretHeaders: form.secretHeaders,
    allowLan: Boolean(entry.allowLan),
    ...(onInternet(entry, form) ? { onInternet: true } : {}),
    tls: entry.tls || '',
    rules: { tiers: entry.tiers, defaultTier: entry.defaultTier, blockedTools: entry.blockedTools, untrustedOutput: entry.untrustedOutput, ...(entry.argRules ? { argRules: entry.argRules } : {}), ...(entry.emptyResult ? { emptyResult: entry.emptyResult } : {}) },
    readOnly: Boolean(entry.readOnlyByDefault) && !form.unlocked.includes('write'),
    enabledTools: [],
    pins: null,
  };
  mcp.writeServers([...mcp.readServers(), server]);
  log(`Connection installed: ${entry.id} ${server.version}`);
  let startError = '';
  try { await mcp.start(server); } catch (e) { startError = String(e.message || e).slice(0, 400); }
  return { ok: true, serverId, startError: startError || setupWarning, servers: mcp.view() };
}

async function uninstall(serverId) {
  const server = mcp.readServers().find((s) => s.id === String(serverId));
  if (!server) return { error: 'unknown' };
  await mcp.stopAndWait(server.id);
  mcp.writeServers(mcp.readServers().filter((s) => s.id !== server.id));
  await removeSecrets(server);
  try {
    if (server.kind === 'bundle' && server.bundleDir && path.resolve(server.bundleDir).startsWith(path.resolve(paths.mcpb) + path.sep)) {
      fs.rmSync(server.bundleDir, { recursive: true, force: true });
    } else if (server.kind === 'catalog') {
      const entry = findEntry(server.catalogId);
      const others = mcp.readServers().filter((s) => s.kind === 'catalog').map((s) => findEntry(s.catalogId)).filter(Boolean);
      if (entry && !others.some((e) => e.id === entry.id)) {
        for (const dir of runtimes.installedFolders(entry, paths, others)) await fs.promises.rm(dir, { recursive: true, force: true, maxRetries: 8, retryDelay: 250 });
      }
    }
  } catch (e) {
    log(`Connections: files of ${server.name} were not all removed: ${e.message}`);
  }
  return { ok: true, servers: mcp.view() };
}

// ── .mcpb bundles ──
function previewBundle(file) {
  if (!featureOn('programConnections')) return { error: 'not-on-mac' };
  const f = String(file || '');
  if (!/\.(mcpb|dxt)$/i.test(f) || !fs.existsSync(f)) return { error: 'not-a-bundle' };
  const info = mcpb.inspectBundle(f); // with the SHA-256 of what was read: exactly this is installed, or nothing
  const token = crypto.randomBytes(12).toString('hex');
  previews.set(token, { file: f, info, at: Date.now() });
  for (const [k, v] of previews) if (Date.now() - v.at > 30 * 60 * 1000) previews.delete(k);
  const m = info.manifest;
  return {
    ok: true, token,
    manifest: {
      name: m.displayName, id: m.name, version: m.version, description: m.description, author: m.author, license: m.license, homepage: m.homepage,
      serverType: m.serverType, command: m.command, args: m.args, envNames: Object.keys(m.env), tools: info.tiers, platforms: m.platforms,
      manifestVersion: m.manifestVersion, fileCount: info.fileCount, unpackedSize: info.unpackedSize,
    },
    fields: info.form,
  };
}

async function installBundle(token, values = {}, { onProgress = () => {} } = {}) {
  if (!featureOn('programConnections')) return { error: 'not-on-mac' };
  const p = previews.get(String(token));
  if (!p) return { error: 'expired' };
  if (mcp.readServers().length >= mcp.MAX_SERVERS) return { error: 'too-many' };
  const man = p.info.manifest;
  const secretValues = {};
  const plain = {};
  const errors = [];
  for (const f of p.info.form) {
    const v = values[f.id] === undefined || values[f.id] === '' ? f.default : values[f.id];
    if ((v === undefined || v === '') && f.required) { errors.push({ field: f.id, error: 'required' }); continue; }
    if (v === undefined) continue;
    if (/[\u0000-\u001f]/.test(String(v))) { errors.push({ field: f.id, error: 'invalid' }); continue; }
    if (f.kind === 'folder' && v !== f.default && !chosenFolders.has(String(v))) { errors.push({ field: f.id, error: 'folder' }); continue; }
    if (f.kind === 'secret') secretValues[f.id] = String(v); else plain[f.id] = f.kind === 'checkbox' ? Boolean(v) : v;
  }
  if (errors.length) return { error: 'invalid', errors };
  // the same bytes that were shown: a file that changed since is not installed
  const bytes = mcpb.readBundle(p.file);
  if (mcpb.sha256(bytes) !== p.info.sha256) { previews.delete(String(token)); return { error: 'expired' }; }
  const serverId = newId();
  const dir = path.join(paths.mcpb, `${man.name.replace(/[^\w.-]/g, '_').slice(0, 40)}-${serverId}`);
  const node = runtimes.nodeCommand(paths, { packaged: app.isPackaged });
  if (!node) return { error: 'runtime-missing' };
  const srv = mcpb.bundleServer(man, { dir, values: plain, secretIds: Object.keys(secretValues), paths: { ...paths, node: node.command } });
  const bind = core.checkBinding({ args: srv.args, env: srv.env });
  if (bind) return { error: bind };
  if (!confirm || !(await confirm.installBundle({ name: man.displayName, version: man.version, author: man.author, command: srv.command, args: srv.args, env: srv.env, sha256: p.info.sha256 }))) return { error: 'cancelled' };
  previews.delete(String(token));
  if (man.serverType === 'python' || man.command === 'uv' || man.command === 'uvx') {
    if (isOffline()) return { error: 'offline' };
    if (!fs.existsSync(paths.uv)) return { error: 'runtime-missing' };
    await runSteps(runtimes.pythonSteps(paths, '3.12', man.name), { onProgress });
  }
  mcpb.unpackBundle(bytes, dir);
  if (srv.command === node.command) Object.assign(srv.env, node.env);
  const secretRefs = await saveSecrets(serverId, secretValues);
  const server = {
    id: serverId, name: man.displayName, transport: 'stdio', kind: 'bundle', version: man.version, command: srv.command, args: srv.args, env: srv.env, cwd: srv.cwd,
    secretRefs, secretEnv: srv.secretEnv, rules: null, readOnly: false, enabledTools: [], pins: null, bundleDir: dir,
  };
  mcp.writeServers([...mcp.readServers(), server]);
  log(`Connection installed from a bundle: ${man.name} ${man.version}`);
  let startError = '';
  try { await mcp.start(server); } catch (e) { startError = String(e.message || e).slice(0, 400); }
  return { ok: true, serverId, startError, servers: mcp.view() };
}

// a .mcpb file opened with StarkLLM (double-click, "Open with"): remembered until Settings › Connections takes it
function openBundleFile(file, win) {
  if (!/\.(mcpb|dxt)$/i.test(String(file || ''))) return false;
  pendingBundle = String(file);
  if (win && !win.isDestroyed()) win.webContents.send('connections:open-mcpb');
  return true;
}

// resourcesPath: where runtime/ is (the installed app: process.resourcesPath; tools/connections-try.js passes its own)
function register(ipcMain, { fromApp, offline = () => false, log: logFn = () => {}, resourcesPath = process.resourcesPath, confirm: ask = null }) {
  confirm = ask;
  isOffline = offline;
  log = logFn;
  paths = runtimes.runtimePaths({ resourcesPath, userData: app.getPath('userData') });
  // The key store is asked when a secret is saved or read, never here at the start (keychain-gate.js): a Mac may put
  // a question about its Keychain on the screen, and need() waits for the answer or says in the user's language why not.
  const gate = keychain.shared();
  const sealOk = gate.asks || gate.available();
  secrets = createSecretStore({
    file: path.join(app.getPath('userData'), 'connections-secrets.json'),
    seal: sealOk ? async (t) => { await gate.need(); return (await gate.sealText(t)).toString('base64'); } : null,
    unseal: sealOk ? async (d) => { await gate.need(30000, { again: false }); return gate.openText(Buffer.from(d, 'base64')); } : null,
  });
  const pickFolder = async (event) => {
    const win = event && event.sender ? BrowserWindow.fromWebContents(event.sender) : null;
    const opts = { properties: ['openDirectory'] };
    const r = await (win ? dialog.showOpenDialog(win, opts) : dialog.showOpenDialog(opts));
    return r.canceled ? '' : r.filePaths[0] || '';
  };
  const folder = createFolderQuestion({ findEntry, mcp, confirm, pick: pickFolder, log });
  mcp.configure({ secrets, launch: launchFor, folder });
  const allowed = (fn) => async (event, ...args) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      return await fn(event, ...args);
    } catch (e) {
      return { error: e && e.code === 'STARKLLM_OFFLINE' ? 'offline' : e && e.code === 'STARKLLM_BUSY' ? 'busy' : 'failed', message: String((e && e.message) || e).slice(0, 300) };
    }
  };
  const progressTo = (event, id) => (p) => { try { event.sender.send('connections:progress', { id, ...p }); } catch { /* window closed */ } };
  ipcMain.handle('connections:catalog', allowed(async (_e, lang) => {
    const installed = mcp.readServers().filter((s) => s.kind === 'catalog');
    // every entry, also those of other systems, with the marks of where it works (the Connections page shows them all)
    const entries = core.catalogView(cat(), core.LANGS.includes(lang) ? lang : 'en', process.platform, { all: true, macPrograms: featureOn('programConnections', 'darwin') }).map((e) => {
      const full = findEntry(e.id);
      return { ...e, installed: installed.filter((s) => s.catalogId === e.id).map((s) => s.id), runtimeReady: full.status === 'ready' ? runtimeReady(full) : false, offHere: core.startsProgram(full) && !featureOn('programConnections') };
    });
    return { entries, secretStore: secrets.kind, offline: isOffline() };
  }));
  ipcMain.handle('connections:pick-folder', allowed(async (event) => {
    const chosen = await pickFolder(event);
    if (!chosen) return { canceled: true };
    chosenFolders.add(chosen);
    return { path: chosen };
  }));
  // Settings: the folder of a connection that an older version made without one
  ipcMain.handle('connections:give-folder', allowed(async (event, serverId) => {
    if (isOffline()) return { error: 'offline' };
    return { ...(await folder.ask(String(serverId), event)), servers: mcp.view() };
  }));
  ipcMain.handle('connections:install', allowed(async (event, id, values, opts) => installCatalog(id, values, { ...opts, onProgress: progressTo(event, id) })));
  ipcMain.handle('connections:uninstall', allowed(async (_e, serverId) => uninstall(serverId)));
  ipcMain.handle('connections:choose-bundle', allowed(async (event) => {
    const win = BrowserWindow.fromWebContents(event.sender);
    const r = await dialog.showOpenDialog(win, { properties: ['openFile'], filters: [{ name: 'MCP Bundle', extensions: ['mcpb', 'dxt'] }] });
    return r.canceled || !r.filePaths[0] ? { canceled: true } : previewBundle(r.filePaths[0]);
  }));
  ipcMain.handle('connections:preview-bundle', allowed(async (_e, file) => previewBundle(file)));
  ipcMain.handle('connections:has-pending', allowed(async () => ({ pending: Boolean(pendingBundle) })));
  ipcMain.handle('connections:pending-bundle', allowed(async () => {
    const f = pendingBundle;
    pendingBundle = '';
    return f ? previewBundle(f) : { none: true };
  }));
  ipcMain.handle('connections:install-bundle', allowed(async (event, token, values) => installBundle(token, values, { onProgress: progressTo(event, 'bundle') })));
}

module.exports = { register, openBundleFile, runStep, runSteps, previewBundle };

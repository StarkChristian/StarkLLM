// A connection that an older version made without the folder its program now needs (Excel and Word before 2.8.3: without a
// folder they refuse every file). StarkLLM asks for the folder when the connection is used for the first time, or in
// Settings, and the connection keeps everything else: its tools, its rights, its name (docs/connections.md).
const core = require('./connections-core');
const { t } = require('./i18n');

// the field of the folder that is missing, or null. Only a folder that is handed over as a variable: one in the arguments
// was always asked for at the installation
function missingFolder(entry, server) {
  if (!entry || !server || server.kind !== 'catalog' || core.rootsOf(server).length) return null;
  return (entry.fields || []).find((f) => f.kind === 'folder' && f.required && f.env && !(server.env || {})[f.env]) || null;
}

// the connection with the folder, as a new installation would have it -> { server } or { error }
function withFolder(entry, server, folder) {
  const field = missingFolder(entry, server);
  if (!field) return { server };
  const had = server.env || {};
  const values = { [field.id]: folder };
  for (const f of entry.fields) if (f.kind === 'checkbox' && f.env) values[f.id] = had[f.env] === 'true';
  const form = core.applyForm(entry, values, { chosen: (f) => f === folder });
  const wrong = form.errors.find((e) => e.field === field.id);
  if (wrong) return { error: wrong.error };
  return {
    server: {
      ...server,
      env: { ...had, ...form.env },
      roots: [form.values[field.id]],
      // which tools only read was corrected together with the folder
      rules: { tiers: entry.tiers, defaultTier: entry.defaultTier, blockedTools: entry.blockedTools, untrustedOutput: entry.untrustedOutput },
    },
  };
}

// findEntry(id) -> entry of the catalog; mcp: { readServers, updateServer, start, stopAndWait }; confirm: native-confirm.js;
// pick(win) -> the folder chosen in the folder dialog, or ''
function createFolderQuestion({ findEntry, mcp, confirm, pick, log = () => {} }) {
  const open = new Map(); // server id -> the question that is open: two calls at once ask once
  const missing = (server) => missingFolder(findEntry(server && server.catalogId), server);

  async function run(id, win) {
    const find = () => mcp.readServers().find((s) => s.id === id);
    const server = find();
    if (!server) return { error: 'unknown' };
    if (!missing(server)) return { ok: true, changed: false };
    if (!confirm || !(await confirm.chooseFolder({ name: server.name, writes: !server.readOnly }))) return { error: 'cancelled' };
    const folder = await pick(win);
    if (!folder) return { error: 'cancelled' };
    const now = find(); // removed, or given its folder, while the question was open
    if (!now) return { error: 'unknown' };
    const r = withFolder(findEntry(now.catalogId), now, folder);
    if (r.error) return { error: 'folder', message: t('This folder cannot be used. Please choose a folder on this computer whose path has no comma or semicolon.') };
    await mcp.stopAndWait(id);
    const saved = mcp.updateServer(id, () => r.server);
    log(`Connection ${now.catalogId}: the folder was chosen`);
    await mcp.start(saved);
    return { ok: true, changed: true };
  }

  function ask(id, win) {
    if (!open.has(id)) open.set(id, run(id, win).finally(() => open.delete(id)));
    return open.get(id);
  }
  return { missing: (server) => Boolean(missing(server)), ask };
}

module.exports = { missingFolder, withFolder, createFolderQuestion };

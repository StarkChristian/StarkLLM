// The n8n connection (docs/connections.md, "n8n"): StarkLLM's assistant works in the user's OWN n8n through n8n's
// built-in MCP server (Settings › MCP access in n8n), never by clicking n8n's web page. No Electron here: everything is
// tested in desktop/test/n8n-core.test.js against a mocked MCP server.
//
// What the user can rely on:
//  * the address is this PC or the home network (private addresses), or a host the user added (then https only);
//    never an address of StarkLLM itself; the access token is sent only there and never written to a log;
//  * listing, explaining, creating (from simple steps or a template, n8n-simple.js, or from code), editing and restoring
//    a backup (the undo) run without a question; running a workflow (by hand or with test data), switching it on
//    (activate) and deleting it (n8n archives it) wait for the user's yes in the chat every time (owner, 26 Dec 2026, for
//    2.9.2: "always ask before running or testing a workflow"); a restore from Settings asks;
//  * before every edit, delete or restore, the workflow is exported as JSON into StarkLLM's data folder (the last KEEP of
//    each workflow are kept), and the chat or Settings can restore it; a deleted workflow comes back as a new workflow
//    written from its backup (n8n-import.js);
//  * after every change, StarkLLM reads the workflow back from n8n and reports only what it read back. Nothing is called
//    "saved" without that read-back;
//  * StarkLLM does not bundle, host or install n8n: the user runs n8n themself.
const fs = require('fs');
const path = require('path');
const { classify, hostOf } = require('./netguard');
const { isOwnAddress } = require('./local-allow');
const steer = require('./n8n-steer');
const paths = require('./n8n-paths');
const schedule = require('./n8n-schedule');
const results = require('./n8n-results');
const fill = require('./n8n-fill');
const tools = require('./n8n-words');
const { steerText, UNVERIFIED_LINE, withUnverified, READ_ONLY_NOTE } = steer;
const { cleanText, cleanTool } = require('./mcp-client');
const simple = require('./n8n-simple');
const importer = require('./n8n-import');

const SERVER_ID = 'n8n'; // the model sees the tools as ext__n8n__<tool> (mcp-client.js externalName)
const DEFAULT_URL = 'http://127.0.0.1:5678';
const MCP_PATH = '/mcp-server/http';
const KEEP = 20; // backups kept per workflow
const MAX_BACKUPS = 500; // all workflows together
const MAX_HOSTS = 10;

// ── the address ──
// a host the user added: a name or an IP address, nothing else
const HOST_RE = /^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$/;
function cleanHosts(list) {
  const out = [];
  for (const raw of Array.isArray(list) ? list : String(list || '').split(/[\s,]+/)) {
    const h = String(raw || '').trim().toLowerCase().replace(/\.$/, '');
    if (h && HOST_RE.test(h) && !out.includes(h)) out.push(h);
  }
  return out.slice(0, MAX_HOSTS);
}

// The address the user typed -> { base, endpoint, zone } or { error }. base: what n8n's own links start with
// (http://127.0.0.1:5678 or https://n8n.example.org/sub); endpoint: base + /mcp-server/http.
//   'invalid'  not an http(s) address, or a name and password in it
//   'binds-all'  0.0.0.0 or :: (that is every interface, not an address)
//   'own'  an address of StarkLLM itself (its page, its engine, the phone link)
//   'not-local'  on the internet and not in the user's list of hosts
//   'needs-https'  in the user's list, but on the internet without https (the token would travel readable)
function checkAddress(text, { hosts = [], ownPorts = [] } = {}) {
  let u;
  try { u = new URL(String(text || '').trim() || DEFAULT_URL); } catch { return { error: 'invalid' }; }
  if ((u.protocol !== 'http:' && u.protocol !== 'https:') || u.username || u.password || u.search || u.hash) return { error: 'invalid' };
  const host = hostOf(u.href);
  if (['0.0.0.0', '::', '0:0:0:0:0:0:0:0'].includes(host)) return { error: 'binds-all' };
  const zone = classify(host);
  if (zone === 'this_pc' && isOwnAddress(u.origin, ownPorts)) return { error: 'own' };
  if (zone === 'internet') {
    if (!cleanHosts(hosts).includes(String(host).toLowerCase())) return { error: 'not-local' };
    if (u.protocol !== 'https:') return { error: 'needs-https' };
  }
  let p = u.pathname.replace(/\/+$/, '');
  if (p.endsWith(MCP_PATH)) p = p.slice(0, -MCP_PATH.length);
  const base = `${u.origin}${p}`;
  return { base, endpoint: `${base}${MCP_PATH}`, zone: zone === 'internet' ? 'added' : zone };
}

// n8n's "Connect a client" shows a JSON like {"mcpServers":{"n8n-mcp":{"type":"http","url":"…/mcp-server/http",
// "headers":{"Authorization":"Bearer …"}}}}. Pasted into the address or token field, take the address and the token
// from it. null = not JSON; { error: 'bad-json' } = JSON without an address.
function fromPasted(text) {
  const s = String(text || '').trim();
  if (!s.startsWith('{')) return null;
  let j;
  try { if (s.length > 20000) throw new Error('long'); j = JSON.parse(s); } catch { return { error: 'bad-json' }; }
  const box = j && typeof j === 'object' ? (j.mcpServers || j.servers || { one: j }) : {};
  const found = [];
  for (const e of Object.values(box && typeof box === 'object' ? box : {})) {
    if (!e || typeof e !== 'object' || typeof e.url !== 'string' || !e.url.trim()) continue;
    const h = e.headers && typeof e.headers === 'object' ? e.headers : {};
    const auth = Object.keys(h).find((k) => k.toLowerCase() === 'authorization');
    const m = /^\s*Bearer\s+(\S+)\s*$/i.exec(String(auth ? h[auth] : ''));
    found.push({ url: e.url.trim(), token: m ? m[1] : '' });
  }
  if (!found.length) return { error: 'bad-json' };
  return found.find((f) => f.url.includes(MCP_PATH)) || found[0];
}

// ── what n8n's MCP server answers ──
// a tools/call result -> { error } or { data } (structured content, else the JSON of the text, else the text)
// n8n's second gate (besides the scopes): a protected instance refuses every tool that is not read-only with
// "This instance is protected. Use read-only operations or production workflow executions" (n8n 2.49.9)
const PROTECTED_RE = /instance is protected/i;
const PROTECTED_LINE = 'n8n refused: this n8n instance is protected (it allows only read-only operations and production runs). Nothing was created or changed. Tell the user this plainly; the n8n admin can lift the protection in n8n.';

function parseResult(r) {
  const parts = r && Array.isArray(r.content) ? r.content : [];
  const text = parts.filter((p) => p && p.type === 'text').map((p) => String(p.text || '')).join('\n');
  let data = r && r.structuredContent !== undefined ? r.structuredContent : undefined;
  if (data === undefined && text) {
    try { data = JSON.parse(text); } catch { data = text; }
  }
  if (r && r.isError) return { error: cleanText(text || 'n8n reported an error', 600) };
  if (data && typeof data === 'object' && !Array.isArray(data) && typeof data.error === 'string' && data.success !== true && !data.workflowId) {
    return { error: cleanText([data.error, data.hint].filter(Boolean).join(' '), 1200) };
  }
  if (data && typeof data === 'object' && data.success === false) return { error: cleanText(data.error || data.reason || 'n8n did not do it', 600), data };
  return { data: data === undefined ? null : data };
}

const ID_RE = /^[A-Za-z0-9_-]{1,64}$/;
// a workflow name that may be looked up (letters of any language, digits, spaces and plain punctuation; no paths)
const NAME_RE = /^(?!.*\.\.)[\p{L}\p{N}][\p{L}\p{N} _.,:()&'+-]{0,127}$/u;
const shortType = (type) => String(type || '').replace(/^n8n-nodes-base\./, '').replace(/^@n8n\/n8n-nodes-langchain\./, 'langchain.');
const nodeNames = (wf) => ((wf && wf.nodes) || []).map((n) => String(n.name || '')).sort();
const isArchivedError = (msg) => /archiv/i.test(String(msg || ''));
const isNotFoundError = (msg) => /not found|does not exist|no workflow/i.test(String(msg || ''));

// a workflow as text for the model: what it does, not every parameter. Text of n8n is cleaned (it is data).
function describeWorkflow(wf, { base = '' } = {}) {
  if (!wf) return '';
  const lines = [];
  lines.push(`Workflow "${cleanText(wf.name, 120)}" (id ${cleanText(wf.id, 64)})`);
  const pub = wf.publicationStatus && wf.publicationStatus.status;
  lines.push(`Active (published): ${wf.active ? 'yes' : 'no'}${pub ? ` (${cleanText(pub, 40)})` : ''}`);
  if (wf.updatedAt) lines.push(`Last changed: ${cleanText(wf.updatedAt, 40)}`);
  if (base && wf.id) lines.push(`Open in n8n: ${base}/workflow/${encodeURIComponent(wf.id)}`);
  const nodes = wf.nodes || [];
  lines.push(`Nodes (${nodes.length}):`);
  let budget = 6000;
  for (const n of nodes.slice(0, 60)) {
    let params = '';
    try { params = JSON.stringify(n.parameters || {}); } catch { params = ''; }
    if (params === '{}') params = '';
    params = params.length > 400 ? `${params.slice(0, 400)}…` : params;
    if (budget <= 0) params = '';
    budget -= params.length;
    lines.push(`- ${cleanText(n.name, 120)} [${cleanText(shortType(n.type), 80)}]${n.disabled ? ' (disabled)' : ''}${params ? ` ${cleanText(params, 420)}` : ''}`);
  }
  const conn = [];
  for (const [from, outs] of Object.entries(wf.connections || {})) {
    for (const [kind, groups] of Object.entries(outs || {})) {
      for (const group of Array.isArray(groups) ? groups : []) {
        for (const c of Array.isArray(group) ? group : []) {
          if (c && c.node) conn.push(`${cleanText(from, 120)} → ${cleanText(c.node, 120)}${kind !== 'main' ? ` (${cleanText(kind, 40)})` : ''}`);
        }
      }
    }
  }
  if (conn.length) lines.push(`Connections:\n${conn.slice(0, 80).map((c) => `- ${c}`).join('\n')}`);
  return lines.join('\n');
}

// ── backups: <dir>/<workflow id>/<time>-<action>.json, the workflow JSON as n8n gave it ──
function createBackups({ dir, keep = KEEP, now = () => new Date(), fsImpl = fs } = {}) {
  const safe = (id) => ID_RE.test(String(id || ''));
  const stamp = () => now().toISOString().replace(/[:.]/g, '-');
  function listAll() {
    const out = [];
    let folders = [];
    try { folders = fsImpl.readdirSync(dir); } catch { return out; }
    for (const wid of folders) {
      if (!safe(wid)) continue;
      let files = [];
      try { files = fsImpl.readdirSync(path.join(dir, wid)); } catch { continue; }
      for (const f of files) {
        const m = f.match(/^([0-9TZ-]+)-(edit|delete|restore|create)\.json$/);
        if (m) out.push({ id: `${wid}/${f.slice(0, -5)}`, workflowId: wid, time: m[1], action: m[2], file: path.join(dir, wid, f) });
      }
    }
    return out.sort((a, b) => (a.time < b.time ? 1 : a.time > b.time ? -1 : 0));
  }
  function prune() {
    const all = listAll();
    const perWorkflow = new Map();
    let kept = 0;
    for (const b of all) {
      const n = (perWorkflow.get(b.workflowId) || 0) + 1;
      perWorkflow.set(b.workflowId, n);
      if (n > keep || kept >= MAX_BACKUPS) {
        try { fsImpl.unlinkSync(b.file); } catch { /* gone already */ }
      } else {
        kept += 1;
      }
    }
  }
  // the workflow as n8n gave it (get_workflow_details) -> the backup's id
  function save(workflow, action) {
    if (!workflow || !safe(workflow.id)) throw new Error('no workflow to back up');
    const folder = path.join(dir, workflow.id);
    fsImpl.mkdirSync(folder, { recursive: true });
    const t = stamp();
    let name = `${t}-${action}`;
    for (let k = 1; fsImpl.existsSync(path.join(folder, `${name}.json`)); k++) name = `${t}-${k}-${action}`; // two in the same millisecond
    const file = path.join(folder, `${name}.json`);
    const body = {
      starkllmBackup: 1, action, time: now().toISOString(), workflowId: workflow.id, name: workflow.name || '', versionId: workflow.versionId || null,
      active: Boolean(workflow.active),
      // importable in n8n (paste it on an empty canvas, or Import from file)
      workflow: { name: workflow.name, nodes: workflow.nodes || [], connections: workflow.connections || {}, settings: workflow.settings || {}, id: workflow.id, versionId: workflow.versionId || null },
    };
    fsImpl.writeFileSync(`${file}.tmp`, JSON.stringify(body, null, 1));
    fsImpl.renameSync(`${file}.tmp`, file);
    prune();
    return { id: `${workflow.id}/${name}`, file };
  }
  function read(id) {
    const m = String(id || '').match(/^([A-Za-z0-9_-]{1,64})\/([0-9TZ-]+-(edit|delete|restore|create))$/);
    if (!m) return null;
    const file = path.join(dir, m[1], `${m[2]}.json`);
    try {
      const b = JSON.parse(fsImpl.readFileSync(file, 'utf8'));
      return b && b.starkllmBackup === 1 && b.workflowId === m[1] ? { ...b, id: String(id), file } : null;
    } catch {
      return null;
    }
  }
  return { save, read, list: (workflowId) => listAll().filter((b) => !workflowId || b.workflowId === workflowId), dir };
}

// "2026-12-08T12-00-00-000Z" (a backup's file name) -> "2026-12-08T12:00:00.000Z"
function isoOf(stamp) {
  const m = /^(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z/.exec(String(stamp || ''));
  return m ? `${m[1]}T${m[2]}:${m[3]}:${m[4]}.${m[5]}Z` : '';
}

// the backups for Settings: one entry per workflow (its name from the newest backup), newest first. live: the ids n8n
// lists now (a Set), or null when n8n was not asked; then `inN8n` is null.
function backupGroups(store, { live = null, max = 100 } = {}) {
  const groups = new Map();
  for (const b of store.list()) {
    let g = groups.get(b.workflowId);
    if (!g) {
      if (groups.size >= max) continue;
      const full = store.read(b.id);
      g = { workflowId: b.workflowId, name: cleanText((full && full.name) || '', 120), inN8n: live ? live.has(b.workflowId) : null, backups: [] };
      groups.set(b.workflowId, g);
    }
    g.backups.push({ id: b.id, action: b.action, time: isoOf(b.time) });
  }
  return [...groups.values()];
}

// a name or a guessed id without the words a model adds to it ("news_workflow_id", "the-news-workflow" -> "news")
const loose = (x) => String(x || '').toLowerCase().replace(/[_\s-]+/g, ' ').replace(/\b(the|my|workflow|wf|id)\b/g, ' ').replace(/\s+/g, ' ').trim();
// a workflowId that a model made up from a name rather than copied from n8n
const GUESSED_ID_RE = /(^|[_\s-])(workflow|wf)([_\s-]|$)|[_\s-]id$|^(the|my)[_\s-]/i;

const { likeness } = paths;

// ── the tools the assistant gets ──
// auto: runs without a question; confirm: the user's yes in the chat first. needs: the tools of n8n it uses (an older n8n
// without them does not offer it). tier: what the tool card shows (read, write, exec).
const OPS = ['updateNodeParameters', 'setNodeParameter', 'addNode', 'removeNode', 'renameNode', 'addConnection', 'removeConnection', 'setNodeCredential',
  'setNodePosition', 'setNodeDisabled', 'setNodeNotes', 'setNodeSettings', 'setWorkflowMetadata', 'setWorkflowSettings', 'addTags', 'removeTags'];
const WF = { workflowId: { type: 'string', description: 'The id of the workflow (from list_workflows)' } };
const TOOLS = [
  { name: 'list_workflows', tier: 'read', mode: 'auto', needs: ['search_workflows'],
    description: 'List the workflows in the user\'s own n8n (id, name, active or not). Optional query filters by name.',
    parameters: { type: 'object', properties: { query: { type: 'string', description: 'Part of the name (optional)' }, limit: { type: 'integer', description: 'At most this many (default 50)' } } } },
  { name: 'get_workflow', tier: 'read', mode: 'auto', needs: ['get_workflow_details'],
    description: 'Read one n8n workflow: its nodes, their settings and connections. Use it to explain a workflow or before you change one.',
    parameters: { type: 'object', properties: { ...WF }, required: ['workflowId'] } },
  { name: 'workflow_sdk_reference', tier: 'read', mode: 'auto', needs: ['get_workflow_sdk_reference'], passthrough: 'get_workflow_sdk_reference',
    description: 'How to write n8n workflow code (the n8n Workflow SDK), for create_workflow. Read section "patterns" first.' },
  { name: 'search_nodes', tier: 'read', mode: 'auto', needs: ['search_nodes'], passthrough: 'search_nodes',
    description: 'Find n8n node types by service or purpose (e.g. "gmail", "schedule trigger", "if").' },
  { name: 'get_node_types', tier: 'read', mode: 'auto', needs: ['get_node_types'], passthrough: 'get_node_types',
    description: 'The exact parameters of n8n node types (ids from search_nodes), before you use them in a workflow.' },
  { name: 'validate_workflow', tier: 'read', mode: 'auto', needs: ['validate_workflow'], passthrough: 'validate_workflow',
    description: 'Check n8n workflow code before create_workflow. Changes nothing.' },
  // first in the list: small local models cannot write SDK code (Topol, 12 Dec 2026), so they get steps and templates
  { name: 'create_workflow_simple', tier: 'write', mode: 'auto', needs: ['create_workflow_from_code', 'get_workflow_details'],
    description: simple.DESCRIPTION, parameters: simple.PARAMETERS },
  { name: 'create_workflow', tier: 'write', mode: 'auto', needs: ['create_workflow_from_code', 'get_workflow_details'],
    description: 'Create a new workflow from n8n Workflow SDK code (no import line; checked with validate_workflow first). It is created switched off. StarkLLM reads it back and reports what n8n saved.',
    parameters: { type: 'object', properties: { code: { type: 'string', description: 'Full workflow code (n8n Workflow SDK), with the export' }, name: { type: 'string', description: 'Name of the workflow' }, description: { type: 'string' } }, required: ['code'] } },
  { name: 'update_workflow', tier: 'write', mode: 'auto', needs: ['update_workflow', 'get_workflow_details'],
    description: 'Change an existing n8n workflow with a list of operations (all or nothing). Read it with get_workflow first and use its node names exactly as shown. A path is the parameter\'s place in the node\'s parameters ("rule.interval[0].triggerAtHour"); for a schedule\'s time use set_workflow_schedule. StarkLLM backs the workflow up first, then reads it back.',
    parameters: { type: 'object', properties: { ...WF,
      operations: { type: 'array', minItems: 1, maxItems: 100, description: 'Operations in order. Examples: {"type":"setNodeParameter","nodeName":"Hello","path":"amount","value":42}; {"type":"renameNode","oldName":"A","newName":"B"}; {"type":"addNode","node":{"name":"Wait","type":"n8n-nodes-base.wait","typeVersion":1.1,"parameters":{}}}; {"type":"addConnection","source":"A","target":"Wait"}; {"type":"removeNode","nodeName":"B"}',
        items: { type: 'object', properties: { type: { type: 'string', enum: OPS }, nodeName: { type: 'string' }, node: { type: 'object' }, parameters: { type: 'object' }, path: { type: 'string' }, value: {}, oldName: { type: 'string' }, newName: { type: 'string' }, source: { type: 'string' }, target: { type: 'string' }, disabled: { type: 'boolean' }, settings: { type: 'object' }, name: { type: 'string' }, names: { type: 'array', items: { type: 'string' } } }, required: ['type'] } } },
    required: ['workflowId', 'operations'] } },
  { name: 'set_workflow_schedule', tier: 'write', mode: 'auto', needs: ['update_workflow', 'get_workflow_details'],
    description: 'Change the time of day a workflow\'s Schedule Trigger runs at, e.g. from 8:00 to 7:30: {"workflowId":"…","time":"07:30"}. Use it instead of update_workflow for a schedule\'s time. StarkLLM sets the hour and minute on the trigger, backs the workflow up first and reads it back.',
    parameters: { type: 'object', properties: { ...WF, time: { type: 'string', description: 'The new time, 24-hour "HH:MM" (e.g. "07:30")' }, nodeName: { type: 'string', description: 'The Schedule Trigger node (only when the workflow has more than one)' } }, required: ['workflowId', 'time'] } },
  { name: 'test_workflow', tier: 'write', mode: 'confirm', needs: ['test_workflow', 'prepare_workflow_pin_data'],
    description: 'Test-run a workflow with test data: triggers, nodes with credentials and HTTP requests get test data instead of reaching outside services. Without pinData StarkLLM prepares it; when n8n needs sample data, you get its shape and call again with pinData. The user confirms each test run in the chat.',
    parameters: { type: 'object', properties: { ...WF, pinData: { type: 'object', description: 'Node name -> [{"json":{...}}] (optional)' }, triggerNodeName: { type: 'string' } }, required: ['workflowId'] } },
  { name: 'run_workflow', tier: 'write', mode: 'confirm', needs: ['execute_workflow', 'get_workflow_execution'],
    description: 'Run a workflow once by hand (manual run, the current draft), with real services. For a run without outside services use test_workflow. Returns how the run ended and the output of its last step, to show the user. The user confirms each run in the chat.',
    parameters: { type: 'object', properties: { ...WF, triggerNodeName: { type: 'string' }, inputs: { type: 'object', description: 'Input of the trigger, if it needs one' } }, required: ['workflowId'] } },
  { name: 'get_execution', tier: 'read', mode: 'auto', needs: ['get_workflow_execution'], passthrough: 'get_workflow_execution',
    description: 'How a run of a workflow went (status; with includeData the output of the nodes).' },
  results.TOOL,
  { name: 'activate_workflow', tier: 'exec', mode: 'confirm', needs: ['publish_workflow', 'get_workflow_details'],
    description: 'Switch a workflow on (publish it): from then on it runs by itself on its trigger. The user confirms in the chat first.',
    parameters: { type: 'object', properties: { ...WF }, required: ['workflowId'] } },
  { name: 'deactivate_workflow', tier: 'write', mode: 'auto', needs: ['unpublish_workflow', 'get_workflow_details'],
    description: 'Switch a workflow off (unpublish it): it no longer runs by itself.',
    parameters: { type: 'object', properties: { ...WF }, required: ['workflowId'] } },
  { name: 'delete_workflow', tier: 'exec', mode: 'confirm', needs: ['archive_workflow', 'get_workflow_details'],
    description: 'Delete a workflow (n8n moves it to its archive). StarkLLM backs it up first. The user confirms in the chat first.',
    parameters: { type: 'object', properties: { ...WF }, required: ['workflowId'] } },
  { name: 'list_backups', tier: 'read', mode: 'auto', needs: [],
    description: 'The backups StarkLLM made before changes in n8n (newest first), for restore_backup.',
    parameters: { type: 'object', properties: { workflowId: { type: 'string', description: 'Only this workflow (optional): its id or its name, also of a deleted one' } } } },
  { name: 'restore_backup', tier: 'write', mode: 'auto', needs: ['restore_workflow_version', 'get_workflow_details'],
    description: 'Put a workflow back to a backup StarkLLM made before a change (backupId from the result of that change or from list_backups). A deleted workflow is created again from the backup as a new workflow, switched off.',
    parameters: { type: 'object', properties: { backupId: { type: 'string' } }, required: ['backupId'] } },
];
const toolByName = (name) => TOOLS.find((t) => t.name === name) || null;

// the tools this n8n can serve, with their schemas (a pass-through tool takes n8n's own schema, cleaned and in size)
function toolsFor(serverTools) {
  const have = new Map((serverTools || []).map((t) => [t.name, t]));
  const out = [];
  for (const t of TOOLS) {
    if (!t.needs.every((n) => have.has(n))) continue;
    let parameters = t.parameters;
    if (t.passthrough) {
      const c = cleanTool(have.get(t.passthrough));
      parameters = c && c.parameters && JSON.stringify(c.parameters).length <= 2800 ? c.parameters : { type: 'object', properties: {} };
      if (parameters.$schema) { parameters = { ...parameters }; delete parameters.$schema; }
    }
    out.push({ name: t.name, description: t.description, parameters, tier: t.tier, mode: t.mode });
  }
  return out;
}

// the tools of ours this n8n does not serve that change it, and what n8n lacks for them (n8n-steer.js)
const missingWrites = (serverTools) => steer.missingWrites(serverTools, TOOLS);

// ── the connector: one call of a tool above -> { text, verified, backupId?, workflowId? } ──
// conn: an MCP connection (mcp-client.js HttpConnection) after connect(); backups: createBackups(); base: the n8n address
function createConnector({ conn, backups, base = '', sleep = (ms) => new Promise((r) => setTimeout(r, ms)), pollTries = 20, pollMs = 1500 }) {
  async function call(tool, args, seconds = 60) {
    const r = await conn.request('tools/call', { name: tool, arguments: args || {} }, seconds);
    return parseResult(r);
  }
  async function details(workflowId) {
    const r = await call('get_workflow_details', { workflowId, detailLevel: 'full' });
    if (r.error) return { error: r.error, archived: isArchivedError(r.error) };
    const wf = r.data && r.data.workflow;
    if (!wf || wf.id !== workflowId) return { error: 'n8n did not return this workflow' };
    return { wf, triggerInfo: r.data.triggerInfo || '' };
  }
  const link = (id) => (base && id ? `${base}/workflow/${encodeURIComponent(id)}` : '');
  const fail = (text, extra = {}) => ({ text: `Error: ${text}`, verified: false, error: true, ...extra });
  const checkId = (id) => ID_RE.test(String(id || ''));

  // a run until it ended (or the time is over)
  async function waitForRun(workflowId, executionId) {
    let last = null;
    for (let k = 0; k < pollTries; k++) {
      const r = await call('get_workflow_execution', { workflowId, executionId: String(executionId), includeData: false });
      if (r.error) return { error: r.error };
      const ex = (r.data && (r.data.execution || r.data)) || {};
      last = ex;
      const status = String(ex.status || '');
      if (status && !['new', 'running', 'waiting', 'started'].includes(status)) return { execution: ex };
      await sleep(pollMs);
    }
    return { execution: last, unfinished: true };
  }
  const runText = (label, workflowId, executionId, w) => {
    if (w.error) return { text: `${label} started (execution ${executionId}), but reading the run back failed: ${w.error}`, verified: false, workflowId };
    const ex = w.execution || {};
    const status = cleanText(ex.status || 'unknown', 40);
    const err = ex.error || (ex.data && ex.data.resultData && ex.data.resultData.error);
    const errText = err ? `\nError of the run: ${cleanText(typeof err === 'string' ? err : err.message || JSON.stringify(err), 600)}` : '';
    const how = w.unfinished ? `still ${status} after waiting; ask again later with get_execution` : `ended: ${status}`;
    return { text: `${label} of workflow ${workflowId}: execution ${executionId} ${how} (read back from n8n).${errText}`, verified: !w.unfinished, workflowId, executionId: String(executionId), status };
  };

  // validate, create, read back. simple: the plan of create_workflow_simple (its node count must match, it must be off,
  // and its read-back is kept as a "create" record in the backups folder)
  async function createFromCode(code, name, description, { simple: plan = null } = {}) {
    const v = await call('validate_workflow', { code });
    if (!v.error && v.data && v.data.valid === false) {
      return fail(`n8n found problems in the code, nothing was created:\n${cleanText((v.data.errors || []).join('\n'), 2000)}`);
    }
    const args = { code };
    if (name) args.name = String(name).slice(0, 128);
    if (description) args.description = String(description).slice(0, 255);
    const r = await call('create_workflow_from_code', args, 120);
    if (r.error) return fail(`n8n did not create the workflow: ${r.error}`);
    const id = r.data && r.data.workflowId;
    if (!checkId(id)) return fail('n8n answered without the id of a new workflow: nothing is known to be saved');
    // the read-back: only what n8n returns now counts
    const d = await details(id);
    if (d.error) return fail(`n8n said it created workflow ${id}, but reading it back failed: ${d.error}. It is NOT verified as saved.`, { workflowId: id });
    const count = (d.wf.nodes || []).length;
    const expected = plan ? plan.nodes.length : Number(r.data.nodeCount);
    const okCount = !Number.isFinite(expected) || count === expected;
    const off = !d.wf.active;
    let record = '';
    if (plan) {
      try { record = `\nA copy of the new workflow is kept: ${backups.save(d.wf, 'create').id}.`; } catch { record = ''; }
    }
    const warn = plan && plan.warnings.length ? `\nWarning: ${plan.warnings.join(' ')}` : '';
    return {
      text: `${okCount && off ? 'Created and read back from n8n' : 'Created, but the read-back differs'}: workflow "${cleanText(d.wf.name, 120)}" (id ${id}), ${count} nodes, ${off ? 'switched off' : 'NOT switched off'}.${okCount ? '' : ` Expected ${expected} nodes.`}`
        + `${plan ? ` ${tools.SWITCH_ON}` : ''}${warn}${record}\n${link(id) ? `Open it: ${link(id)}\n` : ''}${describeWorkflow(d.wf)}`,
      verified: okCount && off, workflowId: id, nodes: (d.wf.nodes || []).map((n) => ({ name: cleanText(n.name, 80), type: cleanText(shortType(n.type), 60) })),
    };
  }

  // a deleted workflow -> a new workflow written from its backup (n8n-import.js): validate, create, read back. Verified only
  // when n8n reads back the backup's nodes and connections, switched off. Restored before (a workflow of the same name
  // with the same nodes and connections is in n8n)? Then nothing is created twice.
  async function reimport(b, archived) {
    const wid = b.workflowId;
    const where = archived ? `workflow ${wid} is in n8n's archive` : `workflow ${wid} is no longer in n8n`;
    const byHand = `In n8n you can also import the backup file ${b.file}${archived ? `, or unarchive "${cleanText(b.name, 120)}" in n8n's list of archived workflows` : ''}.`;
    const conv = importer.toCode(b.workflow, { name: b.name });
    if (conv.error) return fail(`${where}, and StarkLLM cannot create it again from the backup: ${conv.error}. ${byHand}`, { workflowId: wid });
    const s = await call('search_workflows', { query: conv.name, limit: 50 });
    for (const w of (!s.error && s.data && s.data.data) || []) {
      if (String(w.name || '') !== conv.name || !checkId(w.id) || w.id === wid) continue;
      const d = await details(w.id);
      if (!d.error && importer.sameGraph(d.wf, b.workflow)) {
        return { text: `Already restored: workflow "${cleanText(d.wf.name, 120)}" (id ${w.id}) in n8n has the nodes and connections of this backup (read back from n8n). Nothing was created again.`, verified: true, workflowId: w.id };
      }
    }
    const v = await call('validate_workflow', { code: conv.code });
    if (!v.error && v.data && v.data.valid === false) {
      return fail(`${where}. n8n refused the workflow StarkLLM wrote from the backup, nothing was created:\n${cleanText((v.data.errors || []).join('\n'), 1500)}\n${byHand}`, { workflowId: wid });
    }
    const r = await call('create_workflow_from_code', { code: conv.code, name: conv.name }, 120);
    if (r.error) return fail(`${where}. n8n did not create it again: ${r.error}. ${byHand}`, { workflowId: wid });
    const id = r.data && r.data.workflowId;
    if (!checkId(id)) return fail(`${where}. n8n answered without the id of a new workflow: nothing is known to be saved. ${byHand}`, { workflowId: wid });
    const d = await details(id);
    if (d.error) return fail(`n8n said it created workflow ${id} from the backup, but reading it back failed: ${d.error}. It is NOT verified.`, { workflowId: id });
    const same = importer.sameGraph(d.wf, b.workflow);
    const off = !d.wf.active;
    let record = '';
    try { record = backups.save(d.wf, 'create').id; } catch { record = ''; }
    const verified = same && off;
    return {
      text: `${verified ? 'Restored as a new workflow and read back from n8n' : 'NOT verified: the read-back of the new workflow differs from the backup'}: "${cleanText(d.wf.name, 120)}" (new id ${id}), ${(d.wf.nodes || []).length} nodes, ${off ? 'switched off' : 'NOT switched off'}.`
        + ` It was made from the backup of ${cleanText(b.time, 40)}; ${where} and stays as it is. Credentials are linked as in the backup; check them in n8n. ${tools.SWITCH_ON}`
        + `${record ? ` A copy of the new workflow is kept: ${record}.` : ''}\n${link(id) ? `Open it: ${link(id)}\n` : ''}${describeWorkflow(d.wf)}`,
      verified, workflowId: id, restoredFrom: wid,
    };
  }

  // the names of workflows closest to a name or id n8n does not know (Topol, 12 Dec 2026: "workflow not found" left the
  // model guessing). Names of n8n are data: cleaned.
  async function closest(given, max = 3) {
    const r = await call('search_workflows', { limit: 200 });
    if (r.error) return [];
    const items = ((r.data && r.data.data) || []).filter((w) => w && checkId(w.id));
    return items.map((w) => ({ id: w.id, name: String(w.name || ''), score: Math.max(likeness(w.name, given), likeness(w.id, given), loose(given) ? likeness(loose(w.name), loose(given)) : 0) }))
      .filter((w) => w.score >= 0.4).sort((a, b) => b.score - a.score).slice(0, max)
      .map((w) => ({ id: w.id, name: cleanText(w.name, 120) }));
  }
  const closestText = (list) => (list.length
    ? `\nClosest workflows in n8n: ${list.map((w) => `"${w.name}" (id ${w.id})`).join(', ')}. Never guess an id: if the user clearly meant one of these, use its id; otherwise ask the user which one.`
    : '\nNo workflow in n8n has a similar name; list_workflows shows them all.');

  const handlers = {
    async list_workflows({ query, limit } = {}) {
      const args = { limit: Math.min(Math.max(Number(limit) || 50, 1), 200) };
      if (query) args.query = String(query).slice(0, 200);
      const r = await call('search_workflows', args);
      if (r.error) return fail(r.error);
      const items = (r.data && r.data.data) || [];
      if (!items.length) return { text: 'No workflows found. n8n shows the assistant only workflows that are available in MCP (in n8n: the workflow\'s settings › "Available in MCP"; new ones made here are). Tell the user this kindly; nothing is wrong.', verified: true };
      const lines = items.map((w) => `- ${cleanText(w.name, 120)} (id ${cleanText(w.id, 64)}) — ${w.active ? 'active' : 'off'}${w.updatedAt ? `, changed ${cleanText(w.updatedAt, 30)}` : ''}`);
      return { text: `Workflows in n8n (${items.length}${r.data.count > items.length ? ` of ${r.data.count}` : ''}):\n${lines.join('\n')}`, verified: true };
    },

    async get_workflow({ workflowId } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      const d = await details(workflowId);
      if (d.error) return fail(d.archived ? `workflow ${workflowId} is deleted (in n8n's archive).` : d.error);
      return { text: describeWorkflow(d.wf, { base }), verified: true, workflowId };
    },

    async create_workflow({ code, name, description } = {}) {
      if (!code || typeof code !== 'string') return fail('code is missing (n8n Workflow SDK code; see workflow_sdk_reference)');
      return createFromCode(code, name, description);
    },

    // plain steps or a template -> SDK code written by StarkLLM (n8n-simple.js) -> the same path as create_workflow
    // (the arguments are made forgiving first: n8n-simple.js normalize; a failed or unconfirmed create says so in its
    // first line, "NOT CREATED" / "NOT VERIFIED", so the model cannot tell the user it was created)
    // ctx.asked: the user's latest message; what the call left out is filled from it (n8n-fill.js)
    async create_workflow_simple(args = {}, ctx = {}) {
      const f = fill.complete(simple.TEMPLATES, simple.normalize(args), ctx.asked);
      if (f.ask) return { text: simple.failText(f.ask), verified: false, error: true, needsInput: true };
      const b = simple.build(f.args);
      if (b.error) return { text: `${simple.failText(b.error)}${fill.filledLine(f.filled)}`, verified: false, error: true };
      const a = f.args;
      const out = simple.resultText(await createFromCode(b.code, b.name, a && a.description, { simple: b }), b, `${b.name} ${(a && a.description) || ''}`);
      return { ...out, text: `${out.text}${fill.filledLine(f.filled)}`, filled: f.filled };
    },

    async update_workflow({ workflowId, operations } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      if (!Array.isArray(operations) || !operations.length) return fail('operations is missing (a list of operations)');
      const before = await details(workflowId);
      if (before.error) return fail(before.archived ? `workflow ${workflowId} is deleted (in n8n's archive).` : before.error);
      // node names the workflow does not have: the real names go back to the model, nothing goes to n8n
      const named = paths.checkNodeNames(operations.slice(0, 100), before.wf);
      if (named.error) return fail(named.error, { workflowId });
      // the paths of setNodeParameter as n8n takes them (JSON Pointers; an index set by StarkLLM, n8n-paths.js)
      const prepared = paths.prepare(named.operations, before.wf);
      if (prepared.error) return fail(`${prepared.error} Nothing was changed.`, { workflowId });
      const backup = backups.save(before.wf, 'edit');
      const r = await call('update_workflow', { workflowId, operations: prepared.operations }, 120);
      if (r.error) {
        const unknown = /node '([^']*)' not found/.test(r.error) ? ` The workflow's nodes are: ${nodeNames(before.wf).slice(0, 40).map((n) => `"${cleanText(n, 80)}"`).join(', ')}.` : '';
        return fail(`n8n did not change the workflow (nothing was saved): ${r.error}${unknown}`, { workflowId });
      }
      const after = await details(workflowId);
      if (after.error) return fail(`n8n reported the change, but reading the workflow back failed: ${after.error}. It is NOT verified. Backup: ${backup.id}`, { workflowId, backupId: backup.id });
      const changed = after.wf.versionId !== before.wf.versionId || after.wf.updatedAt !== before.wf.updatedAt;
      const expected = Number(r.data && r.data.nodeCount);
      const okCount = !Number.isFinite(expected) || (after.wf.nodes || []).length === expected;
      const b = nodeNames(before.wf);
      const a = nodeNames(after.wf);
      const added = a.filter((n) => !b.includes(n));
      const removed = b.filter((n) => !a.includes(n));
      const warn = r.data && Array.isArray(r.data.validationWarnings) && r.data.validationWarnings.length ? `\nn8n's warnings: ${cleanText(JSON.stringify(r.data.validationWarnings), 800)}` : '';
      const skipped = r.data && Array.isArray(r.data.skippedOperations) && r.data.skippedOperations.length ? `\nSkipped by n8n: ${cleanText(JSON.stringify(r.data.skippedOperations), 600)}` : '';
      const verified = changed && okCount;
      return {
        text: `${verified ? 'Changed and read back from n8n' : 'NOT verified: the read-back does not show the change'}: workflow "${cleanText(after.wf.name, 120)}" (id ${workflowId}), now ${a.length} nodes.`
          + `${added.length ? `\nAdded: ${cleanText(added.join(', '), 600)}` : ''}${removed.length ? `\nRemoved: ${cleanText(removed.join(', '), 600)}` : ''}${warn}${skipped}`
          + `\nBackup of the version before: ${backup.id} (restore_backup puts it back).`,
        verified, workflowId, backupId: backup.id,
      };
    },

    // the time of day of a Schedule Trigger (n8n-schedule.js): set on the node, read back, compared
    set_workflow_schedule: (args) => schedule.setSchedule({ details, call, backups, fail, checkId, shortType }, args),

    async test_workflow({ workflowId, pinData, triggerNodeName } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      const given = pinData && typeof pinData === 'object' && !Array.isArray(pinData) ? pinData : {};
      // StarkLLM's own test data always goes on the nodes n8n names; data from the call fills the samples n8n asks for
      const p = await call('prepare_workflow_pin_data', { workflowId });
      if (p.error) return fail(p.error);
      const toGenerate = (p.data && p.data.nodeSchemasToGenerate) || {};
      const missing = Object.keys(toGenerate).filter((n) => !Array.isArray(given[n]) || !given[n].length);
      if (missing.length) {
        return { text: `This test needs sample data for: ${cleanText(missing.join(', '), 600)}. Call test_workflow again with pinData: node name -> [{"json":{...}}] in these shapes:\n${cleanText(JSON.stringify(Object.fromEntries(missing.map((n) => [n, toGenerate[n]]))), 3000)}`, verified: false, workflowId, needsInput: true };
      }
      const pins = Object.fromEntries(Object.entries(given).filter(([, rows]) => Array.isArray(rows) && rows.length));
      for (const n of (p.data && p.data.nodesWithoutSchema) || []) pins[String(n)] = [{ json: {} }];
      const args = { workflowId, pinData: pins };
      if (triggerNodeName) args.triggerNodeName = String(triggerNodeName);
      const r = await call('test_workflow', args, 180);
      if (r.error) return fail(`the test did not run: ${r.error}`, { workflowId });
      const executionId = r.data && r.data.executionId;
      if (!executionId) return fail('n8n started no test run', { workflowId });
      return runText('Test run (with test data)', workflowId, executionId, await waitForRun(workflowId, executionId));
    },

    async run_workflow({ workflowId, triggerNodeName, inputs } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      // always a manual run of the draft: never the live ("production") version
      const args = { workflowId, executionMode: 'manual' };
      if (triggerNodeName) args.triggerNodeName = String(triggerNodeName);
      if (inputs && typeof inputs === 'object') args.inputs = inputs;
      const r = await call('execute_workflow', args, 120);
      if (r.error) return fail(`the run did not start: ${r.error}`, { workflowId });
      const executionId = r.data && r.data.executionId;
      if (!executionId) return fail('n8n started no run', { workflowId });
      const out = runText('Manual run', workflowId, executionId, await waitForRun(workflowId, executionId));
      // what the run gave, for the chat (demo 17 Dec 2026: the headlines were never shown)
      return out.status === 'success' ? { ...out, text: `${out.text}${await results.outputLines(call, workflowId, executionId)}` } : out;
    },
    show_workflow_result: (args) => results.showResult({ call, fail, checkId }, args),

    async activate_workflow({ workflowId } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      const r = await call('publish_workflow', { workflowId });
      if (r.error) return fail(`n8n did not switch it on: ${r.error}`, { workflowId });
      for (let k = 0; k < pollTries; k++) {
        const d = await details(workflowId);
        if (d.error) return fail(`reading it back failed: ${d.error}. It is NOT verified as on.`, { workflowId });
        const st = d.wf.publicationStatus && d.wf.publicationStatus.status;
        if (st === 'in_progress') { await sleep(pollMs); continue; }
        const on = Boolean(d.wf.active) || st === 'published';
        const why = d.wf.publicationStatus && d.wf.publicationStatus.errorMessage;
        return { text: on ? `Switched on and read back from n8n: workflow "${cleanText(d.wf.name, 120)}" (id ${workflowId}) is active and runs on its trigger.` : `NOT on: n8n reads back workflow ${workflowId} as switched off.${why ? ` ${cleanText(why, 400)}` : ''}`, verified: on, workflowId };
      }
      return { text: `n8n is still switching workflow ${workflowId} on; it is not verified yet.`, verified: false, workflowId };
    },

    async deactivate_workflow({ workflowId } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      const r = await call('unpublish_workflow', { workflowId });
      if (r.error) return fail(`n8n did not switch it off: ${r.error}`, { workflowId });
      // n8n switches on and off in the background ("in_progress"): read back until it is done
      let d = null;
      for (let k = 0; k < pollTries; k++) {
        d = await details(workflowId);
        if (d.error) return fail(`reading it back failed: ${d.error}. It is NOT verified as off.`, { workflowId });
        const st = d.wf.publicationStatus && d.wf.publicationStatus.status;
        if (!d.wf.active && st !== 'in_progress') break;
        await sleep(pollMs);
      }
      const off = !d.wf.active;
      return { text: off ? `Switched off and read back from n8n: workflow "${cleanText(d.wf.name, 120)}" (id ${workflowId}) no longer runs by itself.` : `NOT off: n8n still reads back workflow ${workflowId} as active.`, verified: off, workflowId };
    },

    async delete_workflow({ workflowId } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      const before = await details(workflowId);
      if (before.error) return fail(before.archived ? `workflow ${workflowId} is already deleted (in n8n's archive).` : before.error);
      const backup = backups.save(before.wf, 'delete');
      const r = await call('archive_workflow', { workflowId });
      if (r.error) return fail(`n8n did not delete it: ${r.error}`, { workflowId, backupId: backup.id });
      const after = await details(workflowId);
      const gone = Boolean(after.archived) || Boolean(after.wf && after.wf.isArchived);
      return {
        text: gone
          ? `Deleted and read back from n8n: workflow "${cleanText(before.wf.name, 120)}" (id ${workflowId}) is in n8n's archive. Backup: ${backup.id} (file ${backup.file}). In n8n it can be brought back from the archive; the backup file can also be imported in n8n.`
          : `NOT verified: n8n still reads back workflow ${workflowId} as not deleted.${after.error ? ` (${after.error})` : ''} Backup: ${backup.id}.`,
        verified: gone, workflowId, backupId: backup.id,
      };
    },

    async list_backups({ workflowId } = {}) {
      const given = typeof workflowId === 'string' ? workflowId.trim() : '';
      const list = backupsOf(given).slice(0, 30);
      if (!list.length) {
        if (!given) return { text: 'No backups yet. StarkLLM makes one before every change, deletion or restore in n8n.', verified: true };
        const names = backupGroups(backups, { max: 500 }).map((g) => g.name).filter(Boolean);
        return { text: `No backups of "${cleanText(given, 120)}".${names.length ? ` Backups exist of: ${names.slice(0, 15).map((n) => `"${n}"`).join(', ')}.` : ' There are no backups yet.'}`, verified: true };
      }
      // which of these workflows n8n still lists (a deleted one is in n8n's archive or gone); unknown when n8n fails
      const s = await call('search_workflows', { limit: 200 });
      const live = s.error ? null : new Set(((s.data && s.data.data) || []).filter((w) => !w.isArchived).map((w) => w.id));
      const lines = list.map((b) => {
        const full = backups.read(b.id);
        const gone = live && !live.has(b.workflowId) ? ', deleted in n8n (restore_backup creates it again)' : '';
        return `- ${b.id}: ${b.action === 'create' ? 'copy after create' : `before ${b.action}`}${full && full.name ? ` of "${cleanText(full.name, 120)}"` : ''} (workflow ${b.workflowId}${gone}), ${b.time}`;
      });
      return { text: `Backups (newest first):\n${lines.join('\n')}\nThey are in ${backups.dir}.`, verified: true };
    },

    async restore_backup({ backupId } = {}) {
      let b = backups.read(backupId);
      let picked = '';
      // a workflow's id or name instead of a backup id (the model had no backup id): its newest backup
      if (!b && typeof backupId === 'string' && !backupId.includes('/')) {
        const newest = backupsOf(backupId.trim())[0];
        b = newest ? backups.read(newest.id) : null;
        if (b) picked = `Used the newest backup of "${cleanText(b.name, 120)}": ${b.id}. `;
      }
      if (!b) return fail('no backup with this id (see list_backups)');
      if (picked) {
        const out = await restoreFrom(b);
        return { ...out, text: `${picked}${out.text}` };
      }
      return restoreFrom(b);
    },
  };

  // the backups of a workflow, given by its id or by its name as the backups keep it: a deleted workflow is no longer
  // in n8n's list (real n8n, 16 Dec 2026: list_backups for "TEST-de-1" after its deletion said "No backups yet",
  // while Settings showed three). Exact names first (case does not count), else nothing.
  function backupsOf(given) {
    const s = String(given || '').trim();
    if (!s) return backups.list('');
    const byId = checkId(s) ? backups.list(s) : [];
    if (byId.length) return byId;
    const want = s.toLowerCase();
    const ids = new Set(backupGroups(backups, { max: 500 }).filter((g) => g.name.trim().toLowerCase() === want).map((g) => g.workflowId));
    return ids.size ? backups.list('').filter((b) => ids.has(b.workflowId)) : [];
  }

  const restorers = {
    async restoreFrom(b) {
      const wid = b.workflowId;
      const now = await details(wid);
      if (now.error) {
        // deleted (in n8n's archive, or gone from n8n): created again from the backup as a new workflow
        if (now.archived || isNotFoundError(now.error)) return reimport(b, Boolean(now.archived));
        return fail(now.error, { workflowId: wid });
      }
      if (!b.versionId) return fail(`the backup has no version of n8n to go back to; import the file ${b.file} in n8n instead.`, { workflowId: wid });
      if (now.wf.versionId === b.versionId) return { text: `Workflow "${cleanText(now.wf.name, 120)}" (id ${wid}) is already at the version of this backup (read back from n8n).`, verified: true, workflowId: wid };
      const safety = backups.save(now.wf, 'restore');
      const r = await call('restore_workflow_version', { workflowId: wid, versionId: b.versionId });
      if (r.error) return fail(`n8n did not restore it: ${r.error}. You can import the backup file ${b.file} in n8n.`, { workflowId: wid, backupId: safety.id });
      const after = await details(wid);
      if (after.error) return fail(`reading it back failed: ${after.error}. It is NOT verified.`, { workflowId: wid, backupId: safety.id });
      const same = JSON.stringify(nodeNames(after.wf)) === JSON.stringify(nodeNames(b.workflow)) && JSON.stringify(after.wf.connections || {}) === JSON.stringify(b.workflow.connections || {});
      return {
        text: same
          ? `Restored and read back from n8n: workflow "${cleanText(after.wf.name, 120)}" (id ${wid}) has the nodes and connections of the backup again. The version before the restore is backup ${safety.id}.`
          : `NOT verified: after the restore n8n reads back other nodes or connections than the backup has. Backup of the version before the restore: ${safety.id}.`,
        verified: same, workflowId: wid, backupId: safety.id,
      };
    },
  };
  const restoreFrom = restorers.restoreFrom;

  // A model sometimes passes the workflow's NAME as workflowId (Topol, 11 Dec 2026, qwen3:14b: "B5-throwaway-delete-me"
  // -> n8n "not found"). An exact, unique name of a workflow n8n lists is turned into its id; anything else stays as it
  // was, so a wrong or ambiguous name still fails, and the confirmation in the chat showed the same name.
  async function resolveId(given) {
    const s = typeof given === 'string' ? given.trim() : '';
    if (!s || !NAME_RE.test(s)) return given;
    const named = (items) => items.filter((w) => String(w.name || '').trim().toLowerCase() === s.toLowerCase());
    let r = await call('search_workflows', { query: s, limit: 50 });
    if (r.error) return given;
    let items = (r.data && r.data.data) || [];
    if (items.some((w) => w.id === s)) return s;
    // n8n's search may match case-sensitively: a name that cannot be an id gets one look at the whole list
    if (!named(items).length && !checkId(s)) {
      r = await call('search_workflows', { limit: 200 });
      if (r.error) return given;
      items = (r.data && r.data.data) || [];
      if (items.some((w) => w.id === s)) return s;
    }
    let same = named(items);
    // a guessed id ("news_workflow_id"): the one workflow whose name is the same without the added words
    // (Topol, 16 Dec 2026); two or more such names: nothing is chosen, the model gets the closest names to ask about
    if (!same.length && GUESSED_ID_RE.test(s) && loose(s)) {
      if (items.length >= 50 || !items.length) {
        const all = await call('search_workflows', { limit: 200 });
        if (!all.error) items = (all.data && all.data.data) || [];
      }
      same = items.filter((w) => loose(w.name) === loose(s));
    }
    return same.length === 1 && checkId(same[0].id) ? same[0].id : given;
  }

  async function run(name, args, ctx = {}) {
    const tool = toolByName(name);
    if (!tool) return { ...fail(steerText(name, TOOLS.map((t) => t.name))), steer: true };
    let a = args && typeof args === 'object' && !Array.isArray(args) ? args : {};
    if (name !== 'list_backups' && typeof a.workflowId === 'string' && tool.parameters && tool.parameters.properties && tool.parameters.properties.workflowId) {
      const id = await resolveId(a.workflowId);
      if (id !== a.workflowId) a = { ...a, workflowId: id };
    }
    if (tool.passthrough) {
      const r = await call(tool.passthrough, a);
      if (r.error) return fail(r.error);
      const text = typeof r.data === 'string' ? r.data : JSON.stringify(r.data, null, 1);
      return { text: cleanText(text, 20000), verified: true };
    }
    const out = withUnverified(tool, tools.plain(await handlers[name](a, ctx)));
    // n8n does not know this workflow: the model gets the closest names instead of guessing
    // (only for something that can be a name or an id: '../x' and the like never lead to a search in n8n)
    const given = typeof a.workflowId === 'string' ? a.workflowId.trim() : '';
    if (out && out.error && given && (NAME_RE.test(given) || checkId(given)) && /not found|does not exist|not an n8n id/i.test(out.text)) {
      return { ...out, text: `${out.text}${closestText(await closest(given))}` };
    }
    return out;
  }

  // what a confirmation card shows about the workflow a call is for (activate, delete; restore_backup when it asks
  // after content of other sources): its name as n8n reads it now (or as the backup has it), and whether n8n still has
  // it. Reads only; nothing reaches the model.
  // withNodes: also the workflow's nodes, for the card's list of node types and hosts (n8n.js keeps them from the card)
  async function target(name, args, { withNodes = false } = {}) {
    const a = args && typeof args === 'object' && !Array.isArray(args) ? args : {};
    if (name === 'restore_backup') {
      const b = backups.read(a.backupId);
      if (!b) return { missing: true };
      const d = await details(b.workflowId);
      const deleted = Boolean(d.error) && (Boolean(d.archived) || isNotFoundError(d.error));
      return { workflowId: b.workflowId, name: cleanText((d.wf && d.wf.name) || b.name, 120), backupTime: cleanText(b.time, 40), action: b.action, deleted };
    }
    if (typeof a.workflowId !== 'string' || !a.workflowId.trim()) return { missing: true };
    const id = await resolveId(a.workflowId);
    if (!checkId(id)) return { missing: true, given: cleanText(a.workflowId, 120), closest: NAME_RE.test(a.workflowId.trim()) ? await closest(a.workflowId.trim()) : [] };
    const d = await details(id);
    if (d.error) return { missing: true, archived: Boolean(d.archived), given: cleanText(a.workflowId, 120), closest: d.archived ? [] : await closest(a.workflowId) };
    const out = { workflowId: id, name: cleanText(d.wf.name, 120), active: Boolean(d.wf.active) };
    return withNodes ? { ...out, nodes: Array.isArray(d.wf.nodes) ? d.wf.nodes.slice(0, 200) : [] } : out;
  }

  return { run, target, closest };
}

module.exports = {
  PROTECTED_RE, PROTECTED_LINE,
  SERVER_ID, DEFAULT_URL, MCP_PATH, KEEP, TOOLS, steerText, UNVERIFIED_LINE, cleanHosts, checkAddress, fromPasted, parseResult, describeWorkflow, createBackups, toolsFor, missingWrites, READ_ONLY_NOTE, toolByName, createConnector,
  backupGroups, isoOf, likeness, checkNodeNames: paths.checkNodeNames,
};

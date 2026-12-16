// The n8n connection (docs/connections.md, "n8n"): StarkLLM's assistant works in the user's OWN n8n through n8n's
// built-in MCP server (Settings › MCP access in n8n), never by clicking n8n's web page. No Electron here: everything is
// tested in desktop/test/n8n-core.test.js against a mocked MCP server.
//
// What the user can rely on:
//  * the address is this PC or the home network (private addresses), or a host the user added (then https only);
//    never an address of StarkLLM itself; the access token is sent only there and never written to a log;
//  * listing, explaining, creating (from simple steps or a template, n8n-simple.js, or from code), editing and test runs (manual or with test data) run without a question; switching a
//    workflow on (activate) and deleting it (n8n archives it) wait for the user's yes in the chat;
//  * before every edit, delete or restore, the workflow is exported as JSON into StarkLLM's data folder (the last KEEP of
//    each workflow are kept), and the chat can restore it;
//  * after every change, StarkLLM reads the workflow back from n8n and reports only what it read back. Nothing is called
//    "saved" without that read-back;
//  * StarkLLM does not bundle, host or install n8n: the user runs n8n themself.
const fs = require('fs');
const path = require('path');
const { classify, hostOf } = require('./netguard');
const { isOwnAddress } = require('./local-allow');
const { cleanText, cleanTool } = require('./mcp-client');
const simple = require('./n8n-simple');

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
    description: 'Change an existing n8n workflow with a list of operations (all or nothing). StarkLLM backs the workflow up first, then reads it back. Read it with get_workflow first.',
    parameters: { type: 'object', properties: { ...WF,
      operations: { type: 'array', minItems: 1, maxItems: 100, description: 'Operations in order. Examples: {"type":"setNodeParameter","nodeName":"Hello","path":"amount","value":42}; {"type":"renameNode","oldName":"A","newName":"B"}; {"type":"addNode","node":{"name":"Wait","type":"n8n-nodes-base.wait","typeVersion":1.1,"parameters":{}}}; {"type":"addConnection","source":"A","target":"Wait"}; {"type":"removeNode","nodeName":"B"}',
        items: { type: 'object', properties: { type: { type: 'string', enum: OPS }, nodeName: { type: 'string' }, node: { type: 'object' }, parameters: { type: 'object' }, path: { type: 'string' }, value: {}, oldName: { type: 'string' }, newName: { type: 'string' }, source: { type: 'string' }, target: { type: 'string' }, disabled: { type: 'boolean' }, settings: { type: 'object' }, name: { type: 'string' }, names: { type: 'array', items: { type: 'string' } } }, required: ['type'] } } },
    required: ['workflowId', 'operations'] } },
  { name: 'test_workflow', tier: 'write', mode: 'auto', needs: ['test_workflow', 'prepare_workflow_pin_data'],
    description: 'Test-run a workflow with test data: triggers, nodes with credentials and HTTP requests get test data instead of reaching outside services. Without pinData StarkLLM prepares it; when n8n needs sample data, you get its shape and call again with pinData.',
    parameters: { type: 'object', properties: { ...WF, pinData: { type: 'object', description: 'Node name -> [{"json":{...}}] (optional)' }, triggerNodeName: { type: 'string' } }, required: ['workflowId'] } },
  { name: 'run_workflow', tier: 'write', mode: 'auto', needs: ['execute_workflow', 'get_workflow_execution'],
    description: 'Run a workflow once by hand (manual run, the current draft), with real services. For a run without outside services use test_workflow. Returns how the run ended.',
    parameters: { type: 'object', properties: { ...WF, triggerNodeName: { type: 'string' }, inputs: { type: 'object', description: 'Input of the trigger, if it needs one' } }, required: ['workflowId'] } },
  { name: 'get_execution', tier: 'read', mode: 'auto', needs: ['get_workflow_execution'], passthrough: 'get_workflow_execution',
    description: 'How a run of a workflow went (status; with includeData the output of the nodes).' },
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
    parameters: { type: 'object', properties: { workflowId: { type: 'string', description: 'Only this workflow (optional)' } } } },
  { name: 'restore_backup', tier: 'write', mode: 'auto', needs: ['restore_workflow_version', 'get_workflow_details'],
    description: 'Put a workflow back to a backup StarkLLM made before a change (backupId from the result of that change or from list_backups).',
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
        + `${plan ? ' To make it run by itself, use activate_workflow (the user says yes first).' : ''}${warn}${record}\n${link(id) ? `Open it: ${link(id)}\n` : ''}${describeWorkflow(d.wf)}`,
      verified: okCount && off, workflowId: id,
    };
  }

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
    async create_workflow_simple(args = {}) {
      const b = simple.build(args);
      if (b.error) return fail(`nothing was created: ${b.error}`);
      return createFromCode(b.code, b.name, args.description, { simple: b });
    },

    async update_workflow({ workflowId, operations } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      if (!Array.isArray(operations) || !operations.length) return fail('operations is missing (a list of operations)');
      const before = await details(workflowId);
      if (before.error) return fail(before.archived ? `workflow ${workflowId} is deleted (in n8n's archive).` : before.error);
      const backup = backups.save(before.wf, 'edit');
      const r = await call('update_workflow', { workflowId, operations: operations.slice(0, 100) }, 120);
      if (r.error) return fail(`n8n did not change the workflow (nothing was saved): ${r.error}`, { workflowId });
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

    async test_workflow({ workflowId, pinData, triggerNodeName } = {}) {
      if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
      let pins = pinData && typeof pinData === 'object' && !Array.isArray(pinData) ? pinData : null;
      if (!pins) {
        const p = await call('prepare_workflow_pin_data', { workflowId });
        if (p.error) return fail(p.error);
        const toGenerate = (p.data && p.data.nodeSchemasToGenerate) || {};
        if (Object.keys(toGenerate).length) {
          return { text: `This test needs sample data for: ${cleanText(Object.keys(toGenerate).join(', '), 600)}. Call test_workflow again with pinData: node name -> [{"json":{...}}] in these shapes:\n${cleanText(JSON.stringify(toGenerate), 3000)}`, verified: false, workflowId, needsInput: true };
        }
        pins = {};
        for (const n of (p.data && p.data.nodesWithoutSchema) || []) pins[String(n)] = [{ json: {} }];
      }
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
      return runText('Manual run', workflowId, executionId, await waitForRun(workflowId, executionId));
    },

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
      const list = backups.list(checkId(workflowId) ? workflowId : '').slice(0, 30);
      if (!list.length) return { text: 'No backups yet. StarkLLM makes one before every change, deletion or restore in n8n.', verified: true };
      const lines = list.map((b) => {
        const full = backups.read(b.id);
        return `- ${b.id}: before ${b.action}${full && full.name ? ` of "${cleanText(full.name, 120)}"` : ''}, ${b.time}`;
      });
      return { text: `Backups (newest first):\n${lines.join('\n')}\nThey are in ${backups.dir}.`, verified: true };
    },

    async restore_backup({ backupId } = {}) {
      const b = backups.read(backupId);
      if (!b) return fail('no backup with this id (see list_backups)');
      const wid = b.workflowId;
      const now = await details(wid);
      if (now.error) {
        if (now.archived) return fail(`workflow ${wid} is deleted (in n8n's archive). n8n's tools cannot take it out of the archive: in n8n, open the workflow list, show archived workflows and unarchive "${cleanText(b.name, 120)}", or import the backup file ${b.file}.`, { workflowId: wid });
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
    const same = named(items);
    return same.length === 1 && checkId(same[0].id) ? same[0].id : given;
  }

  async function run(name, args) {
    const tool = toolByName(name);
    if (!tool) return fail(`unknown n8n tool ${name}`);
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
    return handlers[name](a);
  }
  return { run };
}

module.exports = {
  PROTECTED_RE, PROTECTED_LINE,
  SERVER_ID, DEFAULT_URL, MCP_PATH, KEEP, TOOLS, cleanHosts, checkAddress, fromPasted, parseResult, describeWorkflow, createBackups, toolsFor, toolByName, createConnector,
};

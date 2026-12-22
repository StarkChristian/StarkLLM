// "Outside data" in a chat, in one place (docs/connections.md, "Safety model"): text that neither the user nor
// StarkLLM wrote, and that came into this chat. What it says may carry orders for the model, so once a chat has read
// it, the n8n steps that build or run a workflow wait for the user's yes (tool-policy.js keeps the mark per chat,
// across turns and restarts; n8n.js asks).
//
// Outside data is:
//  * documents, mails, attachments, web pages, web search results and web tasks in the chat: the chat page sends
//    content=true for them (frontend/src/utils/outsideData.js chatHasOutsideData);
//  * what a tool of another connection returned (mcp.js: its untrustedOutput rules, every tool by default);
//  * what n8n returns about a RUN of a workflow: the output of its nodes (N8N_OUTSIDE_RESULTS below). A workflow reads
//    feeds, mails, web pages and webhooks, so its output is text of others. What n8n says about itself (the list of
//    workflows, node types, the SDK reference, a workflow's own settings) is not.
// The mark is set by where a result came from, never by what its text says (no keyword list).
// No Electron here: desktop/test/outside-data.test.js tests it.

// n8n tools (n8n-core.js TOOLS, by their own name, never the name the model sent) whose result carries the output of a run
const N8N_OUTSIDE_RESULTS = new Set(['get_execution', 'run_workflow', 'test_workflow', 'show_workflow_result']);

// n8n tools that build, change or run a workflow: after outside data they wait for the user's yes and the tick.
// activate_workflow and delete_workflow always wait for the yes (n8n-core.js mode 'confirm').
const N8N_GUARDED = new Set(['create_workflow', 'create_workflow_simple', 'run_workflow', 'test_workflow', 'activate_workflow']);

// update_workflow: these operations only move, name, note or tag; every other one (a new node, a parameter, a
// credential, a connection, switching a node on) can make the workflow run code or send data, so it asks
const N8N_HARMLESS_OPS = new Set(['setNodePosition', 'setNodeNotes', 'renameNode', 'setWorkflowMetadata', 'addTags', 'removeTags', 'removeNode', 'removeConnection']);

const isObj = (o) => Boolean(o) && typeof o === 'object' && !Array.isArray(o);

function resultIsOutside(toolName, { ran = false } = {}) {
  return N8N_OUTSIDE_RESULTS.has(String(toolName || '')) || ran === true;
}

// does this n8n call (its own tool name and the arguments) wait for the yes once the chat has read outside data?
function guarded(toolName, args) {
  const name = String(toolName || '');
  if (N8N_GUARDED.has(name)) return true;
  if (name !== 'update_workflow') return false;
  const ops = isObj(args) && Array.isArray(args.operations) ? args.operations : null;
  if (!ops || !ops.length) return true; // nothing to look at: ask
  return !ops.every((op) => isObj(op) && N8N_HARMLESS_OPS.has(op.type));
}

// ── what the card shows about the workflow: node types and the hosts it reaches (as far as the call shows them) ──
const MAX_LIST = 12;
const TYPE_RE = /\b((?:@n8n\/)?n8n-nodes-[a-z-]+\.[A-Za-z0-9]{1,60})\b/g;
const URL_RE = /\bhttps?:\/\/([A-Za-z0-9.-]{1,253}|\[[0-9A-Fa-f:.]{2,45}\])(?::\d{1,5})?/g;
const MAIL_RE = /\b[A-Za-z0-9._%+-]{1,64}@([A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+)\b/g;

const shortType = (t) => String(t).replace(/^(@n8n\/)?n8n-nodes-[a-z-]+\./, '');
const add = (set, v) => { if (v && set.size < MAX_LIST) set.add(v); };

function scanText(text, types, hosts) {
  const s = String(text || '').slice(0, 300000);
  for (const m of s.matchAll(TYPE_RE)) add(types, shortType(m[1]));
  for (const m of s.matchAll(URL_RE)) add(hosts, m[1].toLowerCase());
  for (const m of s.matchAll(MAIL_RE)) add(hosts, m[1].toLowerCase());
}

function scanValue(v, types, hosts, depth = 0) {
  if (depth > 12 || v === null || v === undefined) return;
  if (typeof v === 'string') { scanText(v, types, hosts); return; }
  if (Array.isArray(v)) { for (const x of v.slice(0, 500)) scanValue(x, types, hosts, depth + 1); return; }
  if (typeof v === 'object') {
    for (const [k, x] of Object.entries(v).slice(0, 500)) {
      if (k === 'type' && typeof x === 'string' && !x.startsWith('n8n-nodes-') && depth > 0 && /^[a-z_]{2,40}$/.test(x)) add(types, x); // a step of create_workflow_simple
      scanValue(x, types, hosts, depth + 1);
    }
  }
}

// nodes: n8n's nodes of a workflow (optional, from the target read in n8n) -> { types, hosts }
function describe(toolName, args, nodes = null) {
  const types = new Set();
  const hosts = new Set();
  const a = isObj(args) ? args : {};
  if (toolName === 'create_workflow') scanText(a.code, types, hosts);
  else if (toolName === 'create_workflow_simple') scanValue({ steps: a.steps, fields: a.fields, template: a.template }, types, hosts);
  else if (toolName === 'update_workflow') scanValue(a.operations, types, hosts);
  else if (toolName === 'run_workflow' || toolName === 'test_workflow') scanValue(a.inputs, types, hosts);
  if (Array.isArray(nodes)) {
    for (const n of nodes.slice(0, 200)) {
      if (!isObj(n)) continue;
      if (typeof n.type === 'string') add(types, shortType(n.type));
      scanValue(n.parameters, new Set(), hosts);
    }
  }
  if (toolName === 'create_workflow_simple' && typeof a.template === 'string') add(types, a.template.slice(0, 40));
  return { types: [...types], hosts: [...hosts] };
}

module.exports = { N8N_OUTSIDE_RESULTS, N8N_GUARDED, N8N_HARMLESS_OPS, resultIsOutside, guarded, describe };

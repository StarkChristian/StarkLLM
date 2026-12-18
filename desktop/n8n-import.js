// Bring a deleted n8n workflow back from StarkLLM's backup (docs/connections.md, "n8n", "Backups"; #577 item 3).
// n8n's MCP tools cannot take a workflow out of n8n's archive, and its SDK interpreter does not offer
// `workflow.fromJSON` (only the allow-listed builders and methods of @n8n/workflow-sdk's ast-interpreter/validators.ts).
// So StarkLLM writes the backup as Workflow SDK code itself: one `const` per node (node(), trigger() or sticky()), every
// node added with `.add(…)`, every connection of the backup with `.connect(source, output, target, input)`, and n8n
// creates it as a new workflow, switched off. Every value goes through JSON.stringify: nothing of the backup becomes
// code. No Electron: tested in desktop/test/n8n-import.test.js.
//
// Only "main" connections can be written this way. A workflow with AI sub-nodes (connections such as ai_languageModel)
// is refused with the reason; the backup file can still be imported in n8n by hand.

const MAX_NODES = 200;
const MAX_CODE = 290000; // n8n takes up to 300 000 characters of code (mcp.config.ts maxWorkflowCodeLength)
const CHAIN = 40; // calls per statement: the interpreter stops at an evaluation depth of 500
// the parts of a node the SDK's NodeConfig takes (types/base.ts); the rest is n8n's own
const CONFIG_KEYS = ['id', 'parameters', 'credentials', 'position', 'webhookId', 'disabled', 'notes', 'notesInFlow', 'executeOnce', 'retryOnFail',
  'maxTries', 'waitBetweenTries', 'alwaysOutputData', 'onError'];
const STICKY = 'n8n-nodes-base.stickyNote';
const TRIGGER_RE = /(Trigger$|^n8n-nodes-base\.webhook$|^n8n-nodes-base\.formTrigger$)/i;
const isObj = (o) => Boolean(o) && typeof o === 'object' && !Array.isArray(o);

// n8n's connections -> a sorted list of "from|output|to|input" (main only); other kinds in `other`
function edgesOf(connections) {
  const edges = [];
  const other = [];
  for (const [from, outs] of Object.entries(isObj(connections) ? connections : {})) {
    for (const [kind, groups] of Object.entries(isObj(outs) ? outs : {})) {
      (Array.isArray(groups) ? groups : []).forEach((group, out) => {
        for (const c of Array.isArray(group) ? group : []) {
          if (!c || typeof c.node !== 'string') continue;
          const input = Number.isInteger(c.index) ? c.index : 0;
          if (kind === 'main') edges.push({ from, out, to: c.node, input });
          else other.push(kind);
        }
      });
    }
  }
  const key = (e) => `${e.from}\u0000${e.out}\u0000${e.to}\u0000${e.input}`;
  const seen = new Set();
  const unique = edges.filter((e) => (seen.has(key(e)) ? false : seen.add(key(e))));
  unique.sort((a, b) => (key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : 0));
  return { edges: unique, other: [...new Set(other)] };
}

// the same nodes (by name and type) and the same connections? (what n8n read back against the backup)
function sameGraph(a, b) {
  const nodes = (wf) => ((wf && wf.nodes) || []).map((n) => `${n.name}\u0000${n.type}`).sort().join('\n');
  const edges = (wf) => JSON.stringify(edgesOf(wf && wf.connections).edges);
  return nodes(a) === nodes(b) && edges(a) === edges(b);
}

// the workflow of a backup ({ name, nodes, connections, settings }) -> { code, nodes, edges } or { error }
function toCode(workflow, { name } = {}) {
  const wf = isObj(workflow) ? workflow : {};
  const nodes = Array.isArray(wf.nodes) ? wf.nodes : [];
  if (!nodes.length) return { error: 'the backup has no nodes' };
  if (nodes.length > MAX_NODES) return { error: `the backup has more than ${MAX_NODES} nodes` };
  const vars = new Map();
  const lines = [];
  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i];
    if (!isObj(n) || typeof n.name !== 'string' || !n.name || typeof n.type !== 'string' || !n.type) return { error: `node ${i + 1} of the backup has no name or type` };
    if (vars.has(n.name)) return { error: `the backup has two nodes named "${n.name.slice(0, 60)}"` };
    const v = `n${i + 1}`;
    vars.set(n.name, v);
    if (n.type === STICKY) {
      const p = isObj(n.parameters) ? n.parameters : {};
      const config = { name: n.name };
      if (n.id) config.id = String(n.id);
      if (Array.isArray(n.position)) config.position = n.position;
      for (const k of ['color', 'width', 'height']) if (Number.isFinite(p[k])) config[k] = p[k];
      lines.push(`const ${v} = sticky(${JSON.stringify(String(p.content || ''))}, [], ${JSON.stringify(config)});`);
      continue;
    }
    const version = Number(n.typeVersion);
    if (!Number.isFinite(version) || version <= 0) return { error: `node "${n.name.slice(0, 60)}" has no type version` };
    const config = { name: n.name };
    for (const k of CONFIG_KEYS) if (n[k] !== undefined && n[k] !== null) config[k] = n[k];
    if (!isObj(config.parameters)) config.parameters = {};
    const fn = TRIGGER_RE.test(n.type) ? 'trigger' : 'node';
    lines.push(`const ${v} = ${fn}(${JSON.stringify({ type: n.type, version, config })});`);
  }
  const { edges, other } = edgesOf(wf.connections);
  if (other.length) return { error: `the backup has AI sub-node connections (${other.slice(0, 3).join(', ')}), which n8n's tools cannot write` };
  for (const e of edges) {
    if (!vars.has(e.from) || !vars.has(e.to)) return { error: `a connection of the backup names a node it does not have ("${(vars.has(e.from) ? e.to : e.from).slice(0, 60)}")` };
  }
  const title = String(name || wf.name || 'Restored workflow').replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, 128) || 'Restored workflow';
  const calls = [...nodes.map((n) => `.add(${vars.get(n.name)})`), ...edges.map((e) => `.connect(${vars.get(e.from)}, ${e.out}, ${vars.get(e.to)}, ${e.input})`)];
  const parts = [];
  for (let k = 0; k < calls.length; k += CHAIN) {
    const head = k === 0 ? `workflow("starkllm-restore", ${JSON.stringify(title)})` : `w${parts.length}`;
    parts.push(`const w${parts.length + 1} = ${head}\n  ${calls.slice(k, k + CHAIN).join('\n  ')};`);
  }
  const code = `${lines.join('\n')}\n\n${parts.join('\n')}\n\nexport default w${parts.length};\n`;
  if (code.length > MAX_CODE) return { error: 'the backup is too large to write as code for n8n' };
  return { code, name: title, nodes: nodes.length, edges: edges.length };
}

module.exports = { toCode, edgesOf, sameGraph, MAX_NODES };

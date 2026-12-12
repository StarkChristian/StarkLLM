// A stand-in for n8n's built-in MCP server (streamable HTTP, answers as server-sent events, Bearer token), for
// test/n8n-core.test.js and test/n8n-chat.test.js. It keeps workflows in memory with versions and an archive, and
// answers in the shapes n8n 3.5 answered on 8 Dec 2026 (search_workflows, get_workflow_details, create_workflow_from_code,
// update_workflow, test_workflow, execute_workflow, get_workflow_execution, publish/unpublish/archive,
// restore_workflow_version; SDK code as n8n-simple.js writes it). `faults` makes it misbehave: { createLies, updateLies, readBackFails, publishFails }.
const http = require('http');

const TOOL_NAMES = ['search_workflows', 'get_workflow_details', 'get_workflow_sdk_reference', 'search_nodes', 'get_node_types', 'validate_workflow',
  'create_workflow_from_code', 'update_workflow', 'prepare_workflow_pin_data', 'test_workflow', 'execute_workflow', 'get_workflow_execution',
  'publish_workflow', 'unpublish_workflow', 'archive_workflow', 'restore_workflow_version', 'get_workflow_history'];

function createFakeN8n({ token = 'test-token-abc', tools = TOOL_NAMES } = {}) {
  const workflows = new Map(); // id -> { wf, versions: [{ versionId, nodes, connections }] }
  const executions = new Map();
  const calls = [];
  const faults = {};
  let nextId = 1;
  let nextVersion = 1;
  let nextExec = 1;
  const auth = [];

  const text = (obj) => ({ content: [{ type: 'text', text: JSON.stringify(obj, null, 2) }], structuredContent: obj });
  const errorText = (msg) => ({ content: [{ type: 'text', text: msg }], isError: true });
  const newVersion = (entry) => {
    const versionId = `v-${nextVersion++}`;
    entry.wf.versionId = versionId;
    entry.wf.updatedAt = new Date(Date.UTC(2026, 11, 8, 12, 0, nextVersion)).toISOString();
    entry.versions.push({ versionId, nodes: JSON.parse(JSON.stringify(entry.wf.nodes)), connections: JSON.parse(JSON.stringify(entry.wf.connections)) });
  };
  // SDK code as n8n-simple.js writes it (one `const sN = trigger|node|ifElse({ type, version, config: { name, parameters } });`
  // per line): its nodes with their parameters, chained in order (an IF on its true output). Like n8n, no import line.
  const SDK_LINE = /^const (s\d+) = (trigger|node|ifElse)\(\{ (?:type: ("[^"]+"), )?version: ([\d.]+), config: \{ name: ("(?:[^"\\]|\\.)*"), parameters: (.*) \} \}\);$/;
  const sdkNodes = (code) => {
    const nodes = [];
    for (const line of String(code).split('\n')) {
      const m = SDK_LINE.exec(line);
      if (!m) continue;
      nodes.push({ id: m[1], name: JSON.parse(m[5]), type: m[3] ? JSON.parse(m[3]) : 'n8n-nodes-base.if', typeVersion: Number(m[4]), position: [nodes.length * 200, 0], parameters: JSON.parse(m[6]) });
    }
    const connections = {};
    for (let k = 0; k + 1 < nodes.length; k++) connections[nodes[k].name] = { main: [[{ node: nodes[k + 1].name, type: 'main', index: 0 }]] };
    return { nodes, connections };
  };
  const badSdk = (code) => (/^\s*import\s/m.test(code) ? 'Import declarations are not allowed in SDK code' : /export default workflow\(/.test(code) && !sdkNodes(code).nodes.length ? 'no nodes' : '');
  // the code of a test: "nodes: A,B,C" makes a chain A -> B -> C
  const nodesOf = (code) => {
    if (/export default workflow\(/.test(code)) return sdkNodes(code);
    const m = String(code).match(/nodes:\s*([\w ,]+)/);
    const names = m ? m[1].split(',').map((s) => s.trim()).filter(Boolean) : ['Start'];
    const nodes = names.map((n, k) => ({ id: `n${k}`, name: n, type: k === 0 ? 'n8n-nodes-base.manualTrigger' : 'n8n-nodes-base.set', typeVersion: 1, position: [k * 200, 0], parameters: {} }));
    const connections = {};
    for (let k = 0; k + 1 < names.length; k++) connections[names[k]] = { main: [[{ node: names[k + 1], type: 'main', index: 0 }]] };
    return { nodes, connections };
  };

  function tool(name, a) {
    calls.push({ name, args: a });
    const entry = a && a.workflowId ? workflows.get(a.workflowId) : null;
    const needWf = () => {
      if (!entry) return errorText(`Workflow '${a && a.workflowId}' not found.`);
      if (entry.wf.isArchived) return errorText(`Workflow '${a.workflowId}' is archived and cannot be accessed.`);
      return null;
    };
    switch (name) {
      case 'search_workflows': {
        const data = [...workflows.values()].filter((e) => !e.wf.isArchived && (!a.query || e.wf.name.includes(a.query)))
          .map((e) => ({ id: e.wf.id, name: e.wf.name, active: e.wf.active, updatedAt: e.wf.updatedAt, availableInMCP: true, tags: [] }));
        return text({ data: data.slice(0, a.limit || 50), count: data.length });
      }
      case 'get_workflow_details': {
        const bad = needWf(); if (bad) return bad;
        if (faults.readBackFails) return errorText('internal error while reading');
        return text({ workflow: JSON.parse(JSON.stringify(entry.wf)), triggerInfo: 'This workflow has the following trigger(s):\n' });
      }
      case 'get_workflow_sdk_reference': return text({ reference: 'use workflow(), trigger(), node()' });
      case 'search_nodes': return text({ results: [{ nodeId: 'n8n-nodes-base.set' }] });
      case 'get_node_types': return text({ nodes: [] });
      case 'validate_workflow': {
        const why = /INVALID/.test(a.code) ? 'Syntax error at 1:1' : badSdk(a.code);
        return text(why ? { valid: false, errors: [why] } : { valid: true, nodeCount: nodesOf(a.code).nodes.length });
      }
      case 'create_workflow_from_code': {
        if (/INVALID/.test(a.code) || badSdk(a.code)) return text({ error: 'Failed to parse', hint: 'read the reference' });
        const id = `wf${String(nextId++).padStart(4, '0')}`;
        const { nodes, connections } = nodesOf(a.code);
        if (faults.createLies) return text({ workflowId: id, name: a.name || 'My workflow', nodeCount: nodes.length }); // says so, saves nothing
        const e = { wf: { id, name: a.name || 'My workflow', active: false, isArchived: false, nodes, connections, settings: { availableInMCP: true }, publicationStatus: { status: 'not_published' } }, versions: [] };
        newVersion(e);
        workflows.set(id, e);
        return text({ workflowId: id, name: e.wf.name, nodeCount: nodes.length, url: `http://localhost:5678/workflow/${id}` });
      }
      case 'update_workflow': {
        const bad = needWf(); if (bad) return bad;
        if (faults.updateLies) return text({ workflowId: a.workflowId, name: entry.wf.name, nodeCount: entry.wf.nodes.length, appliedOperations: a.operations.length, validationWarnings: [] });
        for (const op of a.operations) {
          if (op.type === 'renameNode') {
            const n = entry.wf.nodes.find((x) => x.name === op.oldName);
            if (!n) return text({ error: `Node "${op.oldName}" not found` });
            n.name = op.newName;
            const c = {};
            for (const [from, outs] of Object.entries(entry.wf.connections)) {
              c[from === op.oldName ? op.newName : from] = { main: outs.main.map((g) => g.map((x) => ({ ...x, node: x.node === op.oldName ? op.newName : x.node }))) };
            }
            entry.wf.connections = c;
          } else if (op.type === 'addNode') {
            entry.wf.nodes.push({ id: `n${entry.wf.nodes.length}`, ...op.node });
          } else if (op.type === 'removeNode') {
            entry.wf.nodes = entry.wf.nodes.filter((x) => x.name !== op.nodeName);
          } else {
            return text({ error: `Unsupported operation ${op.type}` });
          }
        }
        newVersion(entry);
        return text({ workflowId: a.workflowId, name: entry.wf.name, nodeCount: entry.wf.nodes.length, appliedOperations: a.operations.length, validationWarnings: [] });
      }
      case 'prepare_workflow_pin_data': {
        const bad = needWf(); if (bad) return bad;
        const http = entry.wf.nodes.filter((n) => /httpRequest/.test(n.type)).map((n) => n.name);
        const schemas = {};
        for (const n of http) schemas[n] = { type: 'object', properties: { body: { type: 'string' } } };
        return text({ nodeSchemasToGenerate: schemas, nodesWithoutSchema: [entry.wf.nodes[0].name], nodesSkipped: [] });
      }
      case 'test_workflow':
      case 'execute_workflow': {
        const bad = needWf(); if (bad) return bad;
        const id = String(nextExec++);
        executions.set(id, { workflowId: a.workflowId, polls: 0, mode: a.executionMode || 'test' });
        return text({ executionId: id, status: name === 'test_workflow' ? 'success' : 'started' });
      }
      case 'get_workflow_execution': {
        const ex = executions.get(String(a.executionId));
        if (!ex || ex.workflowId !== a.workflowId) return errorText('Execution not found');
        ex.polls += 1;
        return text({ execution: { id: a.executionId, status: ex.polls < 2 ? 'running' : 'success', mode: ex.mode } });
      }
      case 'publish_workflow': {
        const bad = needWf(); if (bad) return bad;
        if (faults.publishFails) return text({ success: false, workflowId: a.workflowId, error: 'Workflow cannot be activated because it has no trigger node.' });
        entry.wf.active = true;
        entry.wf.publicationStatus = { status: 'published' };
        return text({ success: true, workflowId: a.workflowId, activeVersionId: entry.wf.versionId });
      }
      case 'unpublish_workflow': {
        const bad = needWf(); if (bad) return bad;
        entry.wf.active = false;
        entry.wf.publicationStatus = { status: 'not_published' };
        return text({ success: true, workflowId: a.workflowId });
      }
      case 'archive_workflow': {
        const bad = needWf(); if (bad) return bad;
        entry.wf.isArchived = true;
        entry.wf.active = false;
        return text({ archived: true, workflowId: a.workflowId, name: entry.wf.name });
      }
      case 'restore_workflow_version': {
        const bad = needWf(); if (bad) return bad;
        const v = entry.versions.find((x) => x.versionId === a.versionId);
        if (!v) return errorText('Version not found');
        entry.wf.nodes = JSON.parse(JSON.stringify(v.nodes));
        entry.wf.connections = JSON.parse(JSON.stringify(v.connections));
        newVersion(entry);
        return text({ success: true, workflowId: a.workflowId, versionId: entry.wf.versionId });
      }
      case 'get_workflow_history': {
        const bad = needWf(); if (bad) return bad;
        return text({ success: true, versions: [...entry.versions].reverse().map((v) => ({ versionId: v.versionId })) });
      }
      default: return errorText(`Unknown tool ${name}`);
    }
  }

  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (b) => { body += b; });
    req.on('end', () => {
      auth.push(req.headers.authorization || '');
      if (req.url !== '/mcp-server/http' || req.method !== 'POST') { res.writeHead(404); res.end('Not found'); return; }
      if (req.headers.authorization !== `Bearer ${token}`) { res.writeHead(401, { 'Content-Type': 'application/json' }); res.end('{"message":"Unauthorized"}'); return; }
      let msg;
      try { msg = JSON.parse(body); } catch (e) { res.writeHead(400); res.end(); return; }
      if (msg.id === undefined) { res.writeHead(202); res.end(); return; } // a notification
      let result;
      if (msg.method === 'initialize') result = { protocolVersion: '2025-06-18', capabilities: { tools: {} }, serverInfo: { name: 'n8n MCP Server', version: '1.2.0' } };
      else if (msg.method === 'tools/list') result = { tools: tools.map((n) => ({ name: n, description: `n8n tool ${n}`, inputSchema: { type: 'object', $schema: 'https://json-schema.org/draft/2020-12/schema', properties: { workflowId: { type: 'string' } } } })) };
      else if (msg.method === 'tools/call') result = tool(msg.params.name, msg.params.arguments || {});
      else { res.writeHead(200, { 'Content-Type': 'text/event-stream' }); res.end(`event: message\ndata: ${JSON.stringify({ jsonrpc: '2.0', id: msg.id, error: { code: -32601, message: 'Method not found' } })}\n\n`); return; }
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      res.end(`event: message\ndata: ${JSON.stringify({ jsonrpc: '2.0', id: msg.id, result })}\n\n`);
    });
  });
  return {
    workflows, executions, calls, faults, auth, token,
    listen: () => new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${server.address().port}`))),
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}

module.exports = { createFakeN8n, TOOL_NAMES };

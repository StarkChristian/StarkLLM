// A stand-in for n8n's built-in MCP server (streamable HTTP, answers as server-sent events, Bearer token), for
// test/n8n-core.test.js and test/n8n-chat.test.js. It keeps workflows in memory with versions and an archive, and
// answers in the shapes n8n 3.5 answered on 8 Dec 2026 (search_workflows, get_workflow_details, create_workflow_from_code,
// update_workflow, test_workflow, execute_workflow, get_workflow_execution, publish/unpublish/archive,
// restore_workflow_version; SDK code as n8n-simple.js writes it). `faults` makes it misbehave: { createLies, updateLies,
// readBackFails, publishFails, refreshRefused }.
// OAuth as n8n 2.49.9 publishes it (public metadata only): discovery, dynamic registration, authorize (the test plays
// the browser's approval with approve()), token with PKCE S256 and refresh rotation, revoke, and restart(), which
// makes every access token (and the static token) invalid but keeps the refresh tokens, as n8n does.
// oauth: { registration: 'open' | 'refused', issuer: '<origin n8n names>' , endpointOrigin: '<origin of the endpoints>' }
const http = require('http');
const crypto = require('crypto');

const TOOL_NAMES = ['search_workflows', 'get_workflow_details', 'get_workflow_sdk_reference', 'search_nodes', 'get_node_types', 'validate_workflow',
  'create_workflow_from_code', 'update_workflow', 'prepare_workflow_pin_data', 'test_workflow', 'execute_workflow', 'get_workflow_execution', 'search_workflow_executions',
  'publish_workflow', 'unpublish_workflow', 'archive_workflow', 'restore_workflow_version', 'get_workflow_history'];

// n8n 2.49.9 (dist/modules/mcp/mcp-scopes.js TOOLS_BY_SCOPE): the scope of each tool; with OAuth, tools/list shows
// only the tools of granted scopes (mcp.service.js getAllowedToolNames)
const SCOPE_OF_TOOL = {
  search_workflows: 'workflow:read', get_workflow_details: 'workflow:read', search_nodes: 'workflow:read', get_node_types: 'workflow:read',
  get_workflow_sdk_reference: 'workflow:read', validate_workflow: 'workflow:read', prepare_workflow_pin_data: 'workflow:read', get_workflow_history: 'workflow:read',
  create_workflow_from_code: 'workflow:write', update_workflow: 'workflow:write', archive_workflow: 'workflow:write', restore_workflow_version: 'workflow:write',
  publish_workflow: 'workflow:write', unpublish_workflow: 'workflow:write', execute_workflow: 'workflow:execute', test_workflow: 'workflow:execute',
  get_workflow_execution: 'execution:read', search_workflow_executions: 'execution:read',
};
const N8N_SCOPES = ['workflow:read', 'workflow:write', 'workflow:execute', 'execution:read', 'credential:read', 'project:read', 'agent:read'];

function createFakeN8n({ token = 'test-token-abc', tools = TOOL_NAMES, oauth = {} } = {}) {
  const workflows = new Map(); // id -> { wf, versions: [{ versionId, nodes, connections }] }
  const executions = new Map();
  const calls = [];
  const faults = {};
  let nextId = 1;
  let nextVersion = 1;
  let nextExec = 1;
  const auth = [];
  const o = { clients: new Map(), codes: new Map(), access: new Set(), granted: new Map(), refresh: new Map(), revoked: [], pending: [], requests: [], issued: [], staticToken: token, registration: oauth.registration || 'open', n: 1 };
  const rnd = (prefix) => `${prefix}-${crypto.randomBytes(12).toString('hex')}`;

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
  // SDK code as n8n-import.js writes it from a backup: `const nN = node|trigger(<JSON>);`, `const nN = sticky("…", [], <JSON>);`,
  // `.add(nN)` and `.connect(nA, out, nB, in)`; nodes keep their names, types, versions, parameters and credentials
  const importNodes = (code) => {
    const nodes = [];
    const byVar = new Map();
    for (const line of String(code).split('\n')) {
      let m = /^const (n\d+) = (node|trigger)\((\{.*\})\);$/.exec(line);
      if (m) {
        const j = JSON.parse(m[3]);
        const n = { id: j.config.id || `${m[1]}`, name: j.config.name, type: j.type, typeVersion: j.version, position: j.config.position || [0, 0], parameters: j.config.parameters || {} };
        if (j.config.credentials) n.credentials = j.config.credentials;
        nodes.push(n); byVar.set(m[1], n); continue;
      }
      m = /^const (n\d+) = sticky\(("(?:[^"\\]|\\.)*"), \[\], (\{.*\})\);$/.exec(line);
      if (m) {
        const c = JSON.parse(m[3]);
        const n = { id: c.id || m[1], name: c.name, type: 'n8n-nodes-base.stickyNote', typeVersion: 1, position: c.position || [0, 0], parameters: { content: JSON.parse(m[2]) } };
        nodes.push(n); byVar.set(m[1], n);
      }
    }
    const connections = {};
    for (const m of String(code).matchAll(/\.connect\((n\d+), (\d+), (n\d+), (\d+)\)/g)) {
      const from = byVar.get(m[1]).name;
      const out = Number(m[2]);
      connections[from] = connections[from] || { main: [] };
      while (connections[from].main.length <= out) connections[from].main.push([]);
      connections[from].main[out].push({ node: byVar.get(m[3]).name, type: 'main', index: Number(m[4]) });
    }
    return { nodes, connections };
  };
  const badSdk = (code) => (/^\s*import\s/m.test(code) ? 'Import declarations are not allowed in SDK code' : /export default workflow\(/.test(code) && !sdkNodes(code).nodes.length ? 'no nodes' : '');
  // the code of a test: "nodes: A,B,C" makes a chain A -> B -> C
  const nodesOf = (code) => {
    if (/export default workflow\(/.test(code)) return sdkNodes(code);
    if (/workflow\("starkllm-restore"/.test(code)) return importNodes(code);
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
        // like n8n 2.49.9 (workflow-operations.js): all or nothing, on a copy; an error is "Operation <i> failed: <why>"
        const work = JSON.parse(JSON.stringify(entry.wf));
        const UNSAFE_SEG = new Set(['__proto__', 'constructor', 'prototype']);
        const apply = (op) => {
          const byName = (n) => work.nodes.find((x) => x.name === n);
          if (op.type === 'renameNode') {
            const n = byName(op.oldName);
            if (!n) return `node '${op.oldName}' not found`;
            if (byName(op.newName)) return `a node named '${op.newName}' already exists`;
            n.name = op.newName;
            const c = {};
            for (const [from, outs] of Object.entries(work.connections)) {
              c[from === op.oldName ? op.newName : from] = { main: outs.main.map((g) => g.map((x) => ({ ...x, node: x.node === op.oldName ? op.newName : x.node }))) };
            }
            work.connections = c;
          } else if (op.type === 'addNode') {
            if (byName(op.node.name)) return `a node named '${op.node.name}' already exists`;
            work.nodes.push({ id: `n${work.nodes.length}`, ...op.node });
          } else if (op.type === 'setNodeParameter') {
            const n = byName(op.nodeName);
            if (!n) return `node '${op.nodeName}' not found`;
            // n8n 2.49.9 parseJsonPointer: a JSON Pointer only ("/rule/interval/0/triggerAtHour"); "rule" or a dotted
            // path is refused like an unsafe one
            const p = String(op.path || '');
            const segs = p.startsWith('/') && p.length > 1 ? p.slice(1).split('/').map((x) => x.replace(/~1/g, '/').replace(/~0/g, '~')) : null;
            if (!segs || segs.some((x) => !x || UNSAFE_SEG.has(x))) return `path '${op.path}' is invalid or contains unsafe segments`;
            let cur = (n.parameters = n.parameters || {});
            for (let i = 0; i < segs.length - 1; i++) {
              const k = segs[i];
              if (Array.isArray(cur)) {
                if (!/^(0|[1-9]\d*)$/.test(k) || Number(k) >= cur.length) return `array index ${k} out of bounds at '/${segs.slice(0, i).join('/')}'`;
                cur = cur[Number(k)];
              } else {
                cur = cur[k] = cur[k] && typeof cur[k] === 'object' ? cur[k] : {};
              }
            }
            const last = segs[segs.length - 1];
            if (Array.isArray(cur)) {
              if (!/^(0|[1-9]\d*)$/.test(last) || Number(last) >= cur.length) return `array index ${last} out of bounds`;
              cur[Number(last)] = op.value;
            } else cur[last] = op.value;
          } else if (op.type === 'removeNode') {
            if (!byName(op.nodeName)) return `node '${op.nodeName}' not found`;
            work.nodes = work.nodes.filter((x) => x.name !== op.nodeName);
          } else if (op.type === 'addConnection') {
            if (!byName(op.source)) return `source node '${op.source}' not found`;
            if (!byName(op.target)) return `target node '${op.target}' not found`;
            const outs = (work.connections[op.source] = work.connections[op.source] || { main: [] });
            const at = op.sourceIndex || 0;
            while (outs.main.length <= at) outs.main.push([]);
            if (!outs.main[at].some((x) => x.node === op.target)) outs.main[at].push({ node: op.target, type: 'main', index: op.targetIndex || 0 });
          } else {
            return `Unsupported operation ${op.type}`;
          }
          return null;
        };
        for (const [i, op] of a.operations.entries()) {
          const why = apply(op);
          if (why) return text({ error: `Operation ${i} failed: ${why}` });
        }
        entry.wf.nodes = work.nodes;
        entry.wf.connections = work.connections;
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
        if (name === 'execute_workflow' && faults.executeFails) return errorText('Workflow could not be started');
        const id = String(nextExec++);
        executions.set(id, { workflowId: a.workflowId, polls: 0, mode: a.executionMode || 'test', startedAt: new Date(Date.now() + Number(id)).toISOString() });
        return text({ executionId: id, status: name === 'test_workflow' ? 'success' : 'started' });
      }
      case 'get_workflow_execution': {
        const ex = executions.get(String(a.executionId));
        if (!ex || ex.workflowId !== a.workflowId) return errorText('Execution not found');
        ex.polls += 1;
        const status = ex.polls < 2 && !a.includeData ? 'running' : 'success';
        const out = { execution: { id: a.executionId, workflowId: ex.workflowId, status, mode: ex.mode, startedAt: ex.startedAt } };
        // includeData: n8n's run data; the last node of the workflow gave faults.runOutput (default: two headlines)
        if (a.includeData) {
          const nodes = (workflows.get(ex.workflowId) || { wf: { nodes: [] } }).wf.nodes;
          const last = nodes.length ? nodes[nodes.length - 1].name : 'Start';
          const items = (faults.runOutput || [{ json: { headlines: '- First headline\n  https://news.test/1\n- Second headline\n  https://news.test/2' } }]).slice(0, a.truncateData || undefined);
          out.data = { resultData: { lastNodeExecuted: last, runData: { [last]: [{ data: { main: [items] } }] } } };
        }
        return text(out);
      }
      case 'search_workflow_executions': {
        const data = [...executions.entries()].filter(([, e]) => !a.workflowId || e.workflowId === a.workflowId)
          .map(([id, e]) => ({ id, workflowId: e.workflowId, status: e.polls >= 2 || e.mode === 'trigger' ? 'success' : 'running', mode: e.mode, startedAt: e.startedAt, stoppedAt: null }));
        return text({ data: data.slice(0, a.limit || 100), count: data.length, estimated: false });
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

  const json = (res, status, obj) => { res.writeHead(status, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
  // the OAuth endpoints -> true when the request was one of them
  function oauthRoute(req, res, body) {
    const u = new URL(req.url, 'http://x');
    const origin = `http://${req.headers.host}`;
    const issuer = oauth.issuer || origin;
    const at = oauth.endpointOrigin || issuer;
    o.requests.push({ method: req.method, path: u.pathname });
    if (u.pathname === '/.well-known/oauth-authorization-server' && req.method === 'GET') {
      json(res, 200, {
        issuer, authorization_endpoint: `${at}/mcp-oauth/authorize`, token_endpoint: `${at}/mcp-oauth/token`, registration_endpoint: `${at}/mcp-oauth/register`,
        revocation_endpoint: `${at}/mcp-oauth/revoke`, response_types_supported: ['code'], grant_types_supported: ['authorization_code', 'refresh_token'],
        code_challenge_methods_supported: ['S256'], token_endpoint_auth_methods_supported: ['none', 'client_secret_post', 'client_secret_basic'],
        scopes_supported: oauth.scopesSupported || N8N_SCOPES,
      });
      return true;
    }
    if (/^\/\.well-known\/oauth-protected-resource(\/mcp-server\/http)?$/.test(u.pathname) && req.method === 'GET') {
      json(res, 200, { resource: `${issuer}/mcp-server/http`, authorization_servers: [issuer], bearer_methods_supported: ['header'] });
      return true;
    }
    if (u.pathname === '/mcp-oauth/register' && req.method === 'POST') {
      if (o.registration === 'refused') { json(res, 401, { message: 'Unauthorized' }); return true; }
      let m = {};
      try { m = JSON.parse(body); } catch { json(res, 400, { error: 'invalid_client_metadata' }); return true; }
      const id = `client-${o.n++}`;
      o.clients.set(id, m);
      json(res, 201, { client_id: id, client_name: m.client_name, redirect_uris: m.redirect_uris, token_endpoint_auth_method: m.token_endpoint_auth_method });
      return true;
    }
    if (u.pathname === '/mcp-oauth/authorize' && req.method === 'GET') {
      const q = Object.fromEntries(u.searchParams);
      const c = o.clients.get(q.client_id);
      if (!c || !(c.redirect_uris || []).includes(q.redirect_uri) || q.code_challenge_method !== 'S256') { res.writeHead(400); res.end('bad request'); return true; }
      o.pending.push(q);
      res.writeHead(200, { 'Content-Type': 'text/html' });
      res.end('<p>Allow StarkLLM?</p>');
      return true;
    }
    if (u.pathname === '/mcp-oauth/token' && req.method === 'POST') {
      const f = Object.fromEntries(new URLSearchParams(body));
      // n8n grants only the scopes it knows (of those asked for); oauth.grant: only these of them (an admin's choice)
      const issue = (clientId, asked) => {
        const known = oauth.scopesSupported || N8N_SCOPES;
        const scope = String(asked || '').split(' ').filter((s) => known.includes(s) && (!Array.isArray(oauth.grant) || oauth.grant.includes(s))).join(' ');
        const access = rnd('acc'); const refresh = rnd('ref');
        o.access.add(access);
        o.granted.set(access, scope.split(' ').filter(Boolean));
        o.issued.push(access, refresh);
        o.refresh.set(refresh, { clientId, scope });
        json(res, 200, { access_token: access, token_type: 'Bearer', expires_in: 3600, refresh_token: refresh, scope });
      };
      if (f.grant_type === 'authorization_code') {
        const c = o.codes.get(f.code);
        o.codes.delete(f.code);
        const challenge = crypto.createHash('sha256').update(String(f.code_verifier || '')).digest('base64url');
        if (!c || c.client_id !== f.client_id || c.redirect_uri !== f.redirect_uri || c.code_challenge !== challenge) { json(res, 400, { error: 'invalid_grant' }); return true; }
        issue(c.client_id, c.scope);
        return true;
      }
      if (f.grant_type === 'refresh_token') {
        const r = o.refresh.get(f.refresh_token);
        if (faults.refreshRefused || !r || r.clientId !== f.client_id) { json(res, 400, { error: 'invalid_grant' }); return true; }
        o.refresh.delete(f.refresh_token); // rotation: the old one is used up
        issue(r.clientId, r.scope);
        return true;
      }
      json(res, 400, { error: 'unsupported_grant_type' });
      return true;
    }
    if (u.pathname === '/mcp-oauth/revoke' && req.method === 'POST') {
      const f = Object.fromEntries(new URLSearchParams(body));
      o.revoked.push(f.token);
      o.refresh.delete(f.token);
      o.access.delete(f.token);
      res.writeHead(200); res.end();
      return true;
    }
    return false;
  }
  // with an OAuth token: only the tools of its granted scopes (the static token sees all, like n8n's own MCP token)
  const listed = (h) => {
    const g = String(h || '').startsWith('Bearer ') ? o.granted.get(h.slice(7)) : null;
    return g ? tools.filter((n) => g.includes(SCOPE_OF_TOOL[n])) : tools;
  };
  const READ_ONLY = new Set(tools.filter((n) => SCOPE_OF_TOOL[n] === 'workflow:read' || SCOPE_OF_TOOL[n] === 'execution:read'));
  const bearerOk = (h) => h === `Bearer ${o.staticToken}` || (String(h || '').startsWith('Bearer ') && o.access.has(h.slice(7)));

  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (b) => { body += b; });
    req.on('end', () => {
      auth.push(req.headers.authorization || '');
      if (oauthRoute(req, res, body)) return;
      // n8n's public settings (faults.noAccount: nobody has set it up yet) and the MCP address without a token (faults.mcpOff)
      if (req.url === '/rest/settings' && req.method === 'GET') { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ data: { settingsMode: 'public', userManagement: { authenticationMethod: 'email', showSetupOnFirstLoad: Boolean(faults.noAccount) } } })); return; }
      if (req.url === '/mcp-server/http' && faults.mcpOff) { res.writeHead(404, { 'Content-Type': 'application/json' }); res.end('{"message":"MCP access is disabled"}'); return; }
      if (req.url === '/mcp-server/http' && req.method === 'HEAD') { res.writeHead(401, { 'WWW-Authenticate': 'Bearer realm="n8n MCP Server"' }); res.end(); return; }
      if (req.url !== '/mcp-server/http' || req.method !== 'POST') { res.writeHead(404); res.end('Not found'); return; }
      if (!bearerOk(req.headers.authorization)) { res.writeHead(401, { 'Content-Type': 'application/json' }); res.end('{"message":"Unauthorized"}'); return; }
      let msg;
      try { msg = JSON.parse(body); } catch { res.writeHead(400); res.end(); return; }
      if (msg.id === undefined) { res.writeHead(202); res.end(); return; } // a notification
      let result;
      if (msg.method === 'initialize') result = { protocolVersion: '2025-06-18', capabilities: { tools: {} }, serverInfo: { name: 'n8n MCP Server', version: '1.2.0' } };
      else if (msg.method === 'tools/list') result = { tools: listed(req.headers.authorization).map((n) => ({ name: n, description: `n8n tool ${n}`, inputSchema: { type: 'object', $schema: 'https://json-schema.org/draft/2020-12/schema', properties: { workflowId: { type: 'string' } } } })) };
      else if (msg.method === 'tools/call' && faults.protected && !READ_ONLY.has(msg.params.name)) result = { isError: true, content: [{ type: 'text', text: 'This instance is protected. Use read-only operations or production workflow executions' }] };
      else if (msg.method === 'tools/call') result = tool(msg.params.name, msg.params.arguments || {});
      else { res.writeHead(200, { 'Content-Type': 'text/event-stream' }); res.end(`event: message\ndata: ${JSON.stringify({ jsonrpc: '2.0', id: msg.id, error: { code: -32601, message: 'Method not found' } })}\n\n`); return; }
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      res.end(`event: message\ndata: ${JSON.stringify({ jsonrpc: '2.0', id: msg.id, result })}\n\n`);
    });
  });
  // the user's approval in n8n's page: n8n sends the browser to the redirect address with a code and the state
  async function approve({ state, deny = false } = {}) {
    const q = o.pending.shift();
    if (!q) throw new Error('no sign-in is waiting');
    const back = new URL(q.redirect_uri);
    if (deny) back.searchParams.set('error', 'access_denied');
    else {
      const code = rnd('code');
      o.codes.set(code, q);
      o.issued.push(code);
      back.searchParams.set('code', code);
    }
    back.searchParams.set('state', state === undefined ? q.state : state);
    const r = await fetch(back.href);
    return { status: r.status, text: await r.text(), type: r.headers.get('content-type') || '' };
  }
  // n8n restarts: new signing keys, so every access token and the static token stop working; refresh tokens stay
  function restart() {
    o.access.clear();
    o.staticToken = `${token}-after-restart`;
  }
  // n8n deleted a workflow for good (not only archived): it is not found any more
  const purge = (id) => workflows.delete(id);
  return {
    workflows, executions, calls, faults, auth, token, oauth: o, approve, restart, purge,
    listen: () => new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${server.address().port}`))),
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}

module.exports = { createFakeN8n, TOOL_NAMES };

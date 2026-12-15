// A stand-in for n8n's built-in MCP server (streamable HTTP, answers as server-sent events, Bearer token), for
// test/n8n-core.test.js and test/n8n-chat.test.js. It keeps workflows in memory with versions and an archive, and
// answers in the shapes n8n 3.5 answered on 8 Dec 2026 (search_workflows, get_workflow_details, create_workflow_from_code,
// update_workflow, test_workflow, execute_workflow, get_workflow_execution, publish/unpublish/archive,
// restore_workflow_version). `faults` makes it misbehave: { createLies, updateLies, readBackFails, publishFails }.
// With { oauth: true } it also signs in like n8n's MCP OAuth server (#577): RFC 9728 and RFC 8414 metadata, dynamic
// registration, /mcp-oauth/authorize (the user's consent is played: `consent` 'allow' or 'deny'), PKCE S256, refresh
// tokens that rotate, revocation. restart() forgets the access tokens (n8n's signing keys are new after a restart) but
// keeps clients and refresh tokens (rows of n8n's database). `oauthFaults`: { foreignToken, noS256, noRefresh, wrongIss }.
const crypto = require('crypto');
const http = require('http');

const TOOL_NAMES = ['search_workflows', 'get_workflow_details', 'get_workflow_sdk_reference', 'search_nodes', 'get_node_types', 'validate_workflow',
  'create_workflow_from_code', 'update_workflow', 'prepare_workflow_pin_data', 'test_workflow', 'execute_workflow', 'get_workflow_execution',
  'publish_workflow', 'unpublish_workflow', 'archive_workflow', 'restore_workflow_version', 'get_workflow_history'];

function createFakeN8n({ token = 'test-token-abc', tools = TOOL_NAMES, oauth = false, expiresIn = 3600 } = {}) {
  const clients = new Map(); // client_id -> { redirectUris }
  const codes = new Map(); // code -> { clientId, redirectUri, challenge, resource }
  const accessTokens = new Set();
  const refreshTokens = new Map(); // refresh token -> client_id
  const oauthLog = []; // { path, form } of every OAuth request
  const oauthFaults = {};
  const play = { consent: 'allow' };
  let seq = 1;
  const b64url = (buf) => buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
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
  // the code of a test: "nodes: A,B,C" makes a chain A -> B -> C
  const nodesOf = (code) => {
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
      case 'validate_workflow': return text(/INVALID/.test(a.code) ? { valid: false, errors: ['Syntax error at 1:1'] } : { valid: true, nodeCount: nodesOf(a.code).nodes.length });
      case 'create_workflow_from_code': {
        if (/INVALID/.test(a.code)) return text({ error: 'Failed to parse', hint: 'read the reference' });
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

  // ── the OAuth server of n8n, played ──
  function oauthRoute(req, res, body) {
    const base = `http://${req.headers.host}`;
    const u = new URL(req.url, base);
    const json = (status, obj) => { res.writeHead(status, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    const form = Object.fromEntries(new URLSearchParams(req.headers['content-type'] === 'application/x-www-form-urlencoded' ? body : ''));
    oauthLog.push({ path: u.pathname, method: req.method, form });
    if (req.method === 'GET' && u.pathname === '/.well-known/oauth-protected-resource/mcp-server/http') {
      return json(200, { resource: `${base}/mcp-server/http`, authorization_servers: [base], bearer_methods_supported: ['header'],
        scopes_supported: ['workflow:read', 'workflow:write', 'workflow:execute', 'execution:read', 'credential:read', 'dataTable:write'] });
    }
    if (req.method === 'GET' && u.pathname === '/.well-known/oauth-authorization-server') {
      return json(200, {
        issuer: base, authorization_endpoint: `${base}/mcp-oauth/authorize`,
        token_endpoint: oauthFaults.foreignToken ? 'http://n8n-lookalike.example/mcp-oauth/token' : `${base}/mcp-oauth/token`,
        registration_endpoint: `${base}/mcp-oauth/register`, revocation_endpoint: `${base}/mcp-oauth/revoke`,
        response_types_supported: ['code'], grant_types_supported: ['authorization_code', 'refresh_token'],
        code_challenge_methods_supported: oauthFaults.noS256 ? ['plain'] : ['S256'], token_endpoint_auth_methods_supported: ['none'],
        authorization_response_iss_parameter_supported: true,
      });
    }
    if (req.method === 'POST' && u.pathname === '/mcp-oauth/register') {
      let j = {};
      try { j = JSON.parse(body); } catch (e) { return json(400, { error: 'invalid_client_metadata' }); }
      const id = `client-${seq++}`;
      clients.set(id, { redirectUris: j.redirect_uris || [], auth: j.token_endpoint_auth_method, scope: j.scope });
      return json(201, { client_id: id, redirect_uris: j.redirect_uris, token_endpoint_auth_method: 'none' });
    }
    if (req.method === 'GET' && u.pathname === '/mcp-oauth/authorize') {
      const q = u.searchParams;
      const c = clients.get(q.get('client_id'));
      // like the MCP SDK's handler: an unknown client or redirect gets an error page, no redirect
      if (!c || !c.redirectUris.includes(q.get('redirect_uri'))) return json(400, { error: 'invalid_request' });
      const back = new URL(q.get('redirect_uri'));
      back.searchParams.set('state', q.get('state') || '');
      back.searchParams.set('iss', oauthFaults.wrongIss ? 'http://other.example' : base);
      if (q.get('code_challenge_method') !== 'S256' || !q.get('code_challenge')) back.searchParams.set('error', 'invalid_request');
      else if (play.consent === 'deny') back.searchParams.set('error', 'access_denied');
      else {
        const code = `code-${seq++}`;
        codes.set(code, { clientId: q.get('client_id'), redirectUri: q.get('redirect_uri'), challenge: q.get('code_challenge'), resource: q.get('resource'), scope: q.get('scope') });
        back.searchParams.set('code', code);
      }
      res.writeHead(302, { Location: back.href });
      res.end();
      return undefined;
    }
    if (req.method === 'POST' && u.pathname === '/mcp-oauth/token') {
      const pair = (clientId) => {
        const access = `acc-${seq++}-${b64url(crypto.randomBytes(6))}`;
        const refresh = `ref-${seq++}-${b64url(crypto.randomBytes(6))}`;
        accessTokens.add(access);
        refreshTokens.set(refresh, clientId);
        return json(200, { access_token: access, token_type: 'Bearer', expires_in: expiresIn, ...(oauthFaults.noRefresh ? {} : { refresh_token: refresh }), scope: 'workflow:read workflow:write workflow:execute execution:read' });
      };
      if (form.grant_type === 'authorization_code') {
        const c = codes.get(form.code);
        codes.delete(form.code); // one use
        if (!c || c.clientId !== form.client_id || c.redirectUri !== form.redirect_uri) return json(400, { error: 'invalid_grant' });
        const challenge = b64url(crypto.createHash('sha256').update(String(form.code_verifier || '')).digest());
        if (challenge !== c.challenge) return json(400, { error: 'invalid_grant', error_description: 'PKCE' });
        return pair(c.clientId);
      }
      if (form.grant_type === 'refresh_token') {
        const owner = refreshTokens.get(form.refresh_token);
        if (!owner || owner !== form.client_id) return json(400, { error: 'invalid_grant' });
        refreshTokens.delete(form.refresh_token); // rotation: the old one is used up
        return pair(owner);
      }
      return json(400, { error: 'unsupported_grant_type' });
    }
    if (req.method === 'POST' && u.pathname === '/mcp-oauth/revoke') {
      refreshTokens.delete(form.token);
      return json(200, {});
    }
    res.writeHead(404);
    res.end('Not found');
    return undefined;
  }

  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (b) => { body += b; });
    req.on('end', () => {
      auth.push(req.headers.authorization || '');
      if (oauth && req.url !== '/mcp-server/http') { oauthRoute(req, res, body); return; }
      if (req.url !== '/mcp-server/http' || req.method !== 'POST') { res.writeHead(404); res.end('Not found'); return; }
      const bearer = String(req.headers.authorization || '').replace(/^Bearer /, '');
      if (req.headers.authorization !== `Bearer ${token}` && !(oauth && accessTokens.has(bearer))) { res.writeHead(401, { 'Content-Type': 'application/json' }); res.end('{"message":"Unauthorized"}'); return; }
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
    clients, refreshTokens, accessTokens, oauthLog, oauthFaults, play,
    // n8n restarted: its access tokens are no longer valid (new signing keys); clients and refresh tokens stay
    restart: () => accessTokens.clear(),
    listen: () => new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve(`http://127.0.0.1:${server.address().port}`))),
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}

module.exports = { createFakeN8n, TOOL_NAMES };

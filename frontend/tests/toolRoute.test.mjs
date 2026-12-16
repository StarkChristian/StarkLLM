// A tool call of a name that is no local tool (utils/toolRoute.js; real n8n, 16 Dec 2026: "create_workflow_simple"
// without its prefix got the card of a local read-only tool with "Confirm and run")
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { routeTool, unknownToolText, LOCAL_TOOLS } from '../src/utils/toolRoute.js';

test('a bare n8n name goes to n8n in the desktop app; local and outside tools stay; anything else is unknown', () => {
  assert.deepEqual(routeTool('create_workflow_simple', true), { name: 'ext__n8n__create_workflow_simple', routed: true, unknown: false });
  assert.deepEqual(routeTool('list_workflows', true), { name: 'ext__n8n__list_workflows', routed: true, unknown: false });
  assert.deepEqual(routeTool('ext__n8n__create_workflow_simple', true), { name: 'ext__n8n__create_workflow_simple', routed: false, unknown: false });
  assert.deepEqual(routeTool('ext__files__read_file', true).unknown, false);
  for (const n of LOCAL_TOOLS) assert.deepEqual(routeTool(n, true), { name: n, routed: false, unknown: false });
  assert.equal(routeTool('create_workflow_simple', false).unknown, true, 'in the browser: no n8n, no card');
  assert.equal(routeTool('send_email', true).unknown, true);
  assert.equal(routeTool('../../etc', true).unknown, true);
  assert.match(unknownToolText('send_email'), /not a tool StarkLLM has.*nothing was created or changed.*Do not say it ran/);
});

test('the card: no confirm for an unknown tool, the model is told; a steered n8n call shows no "read only" badge', () => {
  const card = readFileSync(new URL('../src/components/ToolCallCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /routeTool\(parsedCall\?\.name \|\| '', Boolean\(mcpBridge\(\)\)\)/);
  assert.match(card, /if \(unknown\) \{\s*return \(/);
  assert.match(card, /unknownToolText\(/);
  assert.match(card, /const tier = external && policy && !steer \? policy\.tier : ''/);
  assert.match(card, /isExternalTool\(toolName\) \|\| route\.unknown\) \{/, 'no pending call at the engine for an unknown tool');
  const panel = readFileSync(new URL('../src/components/N8nPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /state\.readOnly && \(/);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    for (const k of ['n8n allows only reading: creating or changing workflows is not available on this connection.',
      'The assistant asked for a tool that does not exist here ({tool}). Nothing ran; the assistant was told.',
      'Not available in your n8n now ({tool}): nothing runs in n8n; the assistant is told what is available.']) assert.ok(dict[k], `${lang}: ${k}`);
  }
});

// real n8n, 16 Dec 2026: connected with OAuth, the panel showed the token help "... not OAuth"
test('the n8n panel follows how the connection was made; "not OAuth" only when n8n offers no sign-in', () => {
  const panel = readFileSync(new URL('../src/components/N8nPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /const oauthMode = mode === 'oauth' \|\| Boolean\(state && state\.configured && state\.auth === 'oauth' && !\(chosen\.current && mode === 'token'\)\);/);
  const i = panel.indexOf('choose the access token (API key), not OAuth');
  assert.ok(i > 0 && panel.lastIndexOf('oauthOk', i) > panel.lastIndexOf('oauthMode', i), 'the "not OAuth" line sits behind oauthOk');
  const plain = 'In n8n, open Settings › AI › Instance level MCP and click Enable. Under “Connect a client”, choose the access token (API key) and copy it. n8n shows it only once.';
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    assert.ok(dict[plain] && !dict[plain].includes('OAuth'), lang);
  }
});

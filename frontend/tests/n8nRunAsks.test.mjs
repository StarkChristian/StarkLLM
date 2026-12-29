// n8n in 2.9.2 (owner, 26 Dec 2026: "always ask before running or testing a workflow"): the chat card says what a run
// and a test run do, in every language, and the n8n panel says that they wait for the yes (desktop/n8n-core.js TOOLS).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const RUN = 'This runs the workflow once in n8n with your real services: it can send, post, pay or change data there.';
const TEST = 'This test-runs the workflow in n8n with test data for triggers, sign-ins and web requests. Its other steps run for real.';
const PANEL = 'The assistant can list, explain, create, change and test your n8n workflows, through the MCP access of your own n8n. It does not click in n8n. Running or testing a workflow, switching one on and deleting one always wait for your yes in the chat. Before every change, StarkLLM saves a backup.';

test('the card has a line for a run and a test run, and the panel says they ask; every language has them', () => {
  const card = src('components/ToolCallCard.jsx');
  assert.ok(card.includes(`  run_workflow: (t) => t('${RUN}'),`));
  assert.ok(card.includes(`  test_workflow: (t) => t('${TEST}'),`));
  assert.ok(src('components/N8nPanel.jsx').includes(`{t('${PANEL}')}`));
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'pt', 'tr', 'zh']) {
    const dict = JSON.parse(src(`i18n/${lang}.json`));
    for (const key of [RUN, TEST, PANEL]) assert.ok(typeof dict[key] === 'string' && dict[key] && dict[key] !== key, `${lang}: ${key.slice(0, 40)}`);
  }
  const core = readFileSync(new URL('../../desktop/n8n-core.js', import.meta.url), 'utf8');
  for (const name of ['test_workflow', 'run_workflow']) assert.match(core, new RegExp(`\\{ name: '${name}', tier: 'write', mode: 'confirm'`));
});

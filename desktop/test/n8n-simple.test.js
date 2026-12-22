// Creating an n8n workflow from simple steps or a template (n8n-simple.js; docs/connections.md, "n8n"): the JSON of the
// model -> the n8n Workflow SDK code StarkLLM writes, every check of the input, and the whole way through the stand-in
// for n8n's MCP server (testdata/fake-n8n-mcp.js): created switched off, read back, a copy kept. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const simple = require('../n8n-simple');
const core = require('../n8n-core');
const client = require('../mcp-client');
const { createFakeN8n, TOOL_NAMES } = require('../testdata/fake-n8n-mcp');

// Runs the generated code with stand-ins for n8n's SDK functions (as n8n's interpreter gives them: no import) and
// returns the nodes and the connections the code makes. A syntax error or an unknown name throws here.
function runCode(code) {
  assert.doesNotMatch(code, /^\s*import\s/m, 'no import line (n8n refuses it)');
  assert.doesNotMatch(code, /export\s+(class|function|const)/, 'only export default');
  assert.strictEqual((code.match(/export default workflow\(/g) || []).length, 1);
  const nodes = [];
  const edges = [];
  const make = (kind) => (spec) => {
    const n = { kind, type: spec.type || (kind === 'ifElse' ? 'n8n-nodes-base.if' : undefined), version: spec.version, name: spec.config.name, parameters: spec.config.parameters };
    nodes.push(n);
    n.to = (t) => { edges.push([n.name, t.head.name, 'main']); return { head: n }; };
    n.onTrue = (t) => { edges.push([n.name, t.head.name, 'true']); return { head: n }; };
    n.head = n;
    return n;
  };
  let wf = null;
  const workflow = (id, name) => {
    wf = { id, name, last: null };
    const b = {
      add: (n) => { wf.last = n.head; return b; },
      to: (t) => { edges.push([wf.last.name, t.head.name, wf.last.kind === 'ifElse' ? 'true' : 'main']); wf.last = t.head; return b; },
    };
    return b;
  };
  // eslint-disable-next-line no-new-func
  new Function('trigger', 'node', 'ifElse', 'workflow', code.replace('export default ', 'return '))(make('trigger'), make('node'), make('ifElse'), workflow);
  return { wf, nodes, edges };
}

const TEMPLATE_INPUT = {
  daily_call_url: { time: '08:30', url: 'https://starkllm.test/ping' },
  every_minutes_call_url: { minutes: 15, url: 'http://192.168.1.5/health', method: 'post' },
  webhook_set_respond: { path: 'new-order', fields: { status: 'received', count: 1 } },
  manual_http_if: { url: 'https://starkllm.test/api', field: 'status', op: 'equals', value: 'ok' },
  manual_set: { fields: { hello: 'world' } },
  schedule_rss_text: { time: '07:00', url: 'https://starkllm.test/rss.xml' },
  schedule_rss_email: { time: '07:00', url: 'https://starkllm.test/rss.xml', to: 'me@starkllm.test' },
  schedule_rss_file: { time: '07:00', url: 'https://starkllm.test/rss.xml', path: '/home/node/.n8n-files/news.txt' },
  schedule_http_file: { time: '07:00', url: 'https://starkllm.test/data.json', path: '/home/node/.n8n-files/data.txt' },
};

test('every template becomes SDK code n8n accepts: its nodes in order, connected, values as given', () => {
  assert.ok(Object.keys(simple.TEMPLATES).length >= 3 && Object.keys(simple.TEMPLATES).length <= 9);
  assert.deepStrictEqual(Object.keys(TEMPLATE_INPUT).sort(), Object.keys(simple.TEMPLATES).sort(), 'each template is tested');
  const expect = {
    daily_call_url: ['n8n-nodes-base.scheduleTrigger', 'n8n-nodes-base.httpRequest'],
    every_minutes_call_url: ['n8n-nodes-base.scheduleTrigger', 'n8n-nodes-base.httpRequest'],
    webhook_set_respond: ['n8n-nodes-base.webhook', 'n8n-nodes-base.set', 'n8n-nodes-base.respondToWebhook'],
    manual_http_if: ['n8n-nodes-base.manualTrigger', 'n8n-nodes-base.httpRequest', 'n8n-nodes-base.if'],
    manual_set: ['n8n-nodes-base.manualTrigger', 'n8n-nodes-base.set'],
    schedule_rss_text: ['n8n-nodes-base.scheduleTrigger', 'n8n-nodes-base.rssFeedRead', 'n8n-nodes-base.aggregate', 'n8n-nodes-base.set'],
    schedule_rss_email: ['n8n-nodes-base.scheduleTrigger', 'n8n-nodes-base.rssFeedRead', 'n8n-nodes-base.aggregate', 'n8n-nodes-base.emailSend'],
    schedule_rss_file: ['n8n-nodes-base.scheduleTrigger', 'n8n-nodes-base.rssFeedRead', 'n8n-nodes-base.aggregate', 'n8n-nodes-base.set', 'n8n-nodes-base.convertToFile', 'n8n-nodes-base.readWriteFile'],
    schedule_http_file: ['n8n-nodes-base.scheduleTrigger', 'n8n-nodes-base.httpRequest', 'n8n-nodes-base.set', 'n8n-nodes-base.convertToFile', 'n8n-nodes-base.readWriteFile'],
  };
  for (const [id, fields] of Object.entries(TEMPLATE_INPUT)) {
    const b = simple.build({ template: id, fields });
    assert.ok(!b.error, `${id}: ${b.error}`);
    const r = runCode(b.code);
    assert.deepStrictEqual(r.nodes.map((n) => n.type), expect[id], id);
    assert.strictEqual(r.edges.length, r.nodes.length - 1, `${id}: a chain`);
    assert.strictEqual(r.wf.name, simple.TEMPLATES[id].title, `${id}: the default name`);
  }
  const daily = runCode(simple.build({ template: 'daily_call_url', fields: TEMPLATE_INPUT.daily_call_url }).code);
  assert.deepStrictEqual(daily.nodes[0].parameters.rule.interval[0], { field: 'days', daysInterval: 1, triggerAtHour: 8, triggerAtMinute: 30 });
  assert.deepStrictEqual(daily.nodes[1].parameters, { method: 'GET', url: 'https://starkllm.test/ping', options: {} });
  const every = runCode(simple.build({ template: 'every_minutes_call_url', fields: TEMPLATE_INPUT.every_minutes_call_url }).code);
  assert.deepStrictEqual(every.nodes[0].parameters.rule.interval[0], { field: 'minutes', minutesInterval: 15 });
  assert.strictEqual(every.nodes[1].parameters.method, 'POST');
  const hook = runCode(simple.build({ template: 'webhook_set_respond', fields: TEMPLATE_INPUT.webhook_set_respond }).code);
  assert.deepStrictEqual(hook.nodes[0].parameters, { httpMethod: 'POST', path: 'new-order', responseMode: 'responseNode', options: {} }, 'answered by the respond node');
  assert.deepStrictEqual(hook.nodes[1].parameters.assignments.assignments.map((a) => [a.name, a.value, a.type]), [['status', 'received', 'string'], ['count', 1, 'number']]);
  assert.strictEqual(hook.nodes[2].parameters.respondWith, 'firstIncomingItem');
  const check = runCode(simple.build({ template: 'manual_http_if', fields: TEMPLATE_INPUT.manual_http_if }).code);
  assert.deepStrictEqual(check.nodes[2].parameters.conditions.conditions[0], { leftValue: '={{ $json.status }}', operator: { type: 'string', operation: 'equals' }, rightValue: 'ok' });
  assert.strictEqual(check.nodes[2].kind, 'ifElse');
});

test('every step type: its n8n node, version and parameters; an IF passes to the next step on its true branch', () => {
  const steps = [
    { type: 'webhook_trigger', params: { path: 'in/hook', method: 'get' } },
    { type: 'set_fields', name: 'Mark', params: { fields: { seen: true, note: 'a "quoted" text', n: 2.5 } } },
    { type: 'http_request', params: { url: 'https://starkllm.test/x', method: 'POST', body: { a: 1 } } },
    { type: 'if', params: { field: 'body.count', op: 'greater', value: '3' } },
    { type: 'wait', params: { amount: 2, unit: 'hours' } },
    { type: 'send_email', params: { to: 'me@starkllm.test', from: 'n8n@starkllm.test', subject: 'Done', text: 'It ran.' } },
    { type: 'if', params: { field: 'ok', op: 'is_empty' } },
    { type: 'code', params: { js: 'return $input.all();' } },
    { type: 'respond_to_webhook', params: { text: 'thanks' } },
  ];
  const b = simple.build({ name: 'All steps', steps });
  assert.ok(!b.error, b.error);
  const r = runCode(b.code);
  assert.deepStrictEqual(r.nodes.map((n) => [n.type, n.version]), [
    ['n8n-nodes-base.webhook', 2.1], ['n8n-nodes-base.set', 3.4], ['n8n-nodes-base.httpRequest', 4.3], ['n8n-nodes-base.if', 2.2],
    ['n8n-nodes-base.wait', 1.1], ['n8n-nodes-base.emailSend', 2.1], ['n8n-nodes-base.if', 2.2], ['n8n-nodes-base.code', 2], ['n8n-nodes-base.respondToWebhook', 1.1],
  ]);
  assert.deepStrictEqual(r.nodes.map((n) => n.name), ['Webhook', 'Mark', 'HTTP Request', 'If', 'Wait', 'Send email', 'If 2', 'Code', 'Respond'], 'default names, numbered when used twice');
  const sorted = (list) => list.map((e) => e.join(' > ')).sort();
  assert.deepStrictEqual(sorted(r.edges), sorted([
    ['Webhook', 'Mark', 'main'], ['Mark', 'HTTP Request', 'main'], ['HTTP Request', 'If', 'main'], ['If', 'Wait', 'true'],
    ['Wait', 'Send email', 'main'], ['Send email', 'If 2', 'main'], ['If 2', 'Code', 'true'], ['Code', 'Respond', 'main'],
  ]));
  // the IF's next step hangs on onTrue (n8n: the true output), nested as in n8n's SDK reference
  assert.match(b.code, /\.to\(s4\.onTrue\(s5\.to\(s6\.to\(s7\.onTrue\(s8\.to\(s9\)\)\)\)\)\);\n$/);
  assert.ok(r.edges.some(([from, to, how]) => from === 'If' && to === 'Wait' && how === 'true'));
  assert.ok(r.edges.some(([from, to, how]) => from === 'If 2' && to === 'Code' && how === 'true'));
  const p = Object.fromEntries(r.nodes.map((n) => [n.name, n.parameters]));
  assert.deepStrictEqual(p.Webhook, { httpMethod: 'GET', path: 'in/hook', responseMode: 'responseNode', options: {} });
  assert.strictEqual(p.Mark.assignments.assignments[1].value, 'a "quoted" text');
  assert.deepStrictEqual(p['HTTP Request'], { method: 'POST', url: 'https://starkllm.test/x', options: {}, sendBody: true, contentType: 'json', specifyBody: 'json', jsonBody: '{"a":1}' });
  assert.deepStrictEqual(p.If.conditions.conditions[0], { leftValue: '={{ $json.body.count }}', operator: { type: 'number', operation: 'gt' }, rightValue: 3 });
  assert.deepStrictEqual(p['If 2'].conditions.conditions[0].operator, { type: 'string', operation: 'empty', singleValue: true });
  assert.deepStrictEqual(p.Wait, { resume: 'timeInterval', amount: 2, unit: 'hours' });
  assert.deepStrictEqual(p['Send email'], { fromEmail: 'n8n@starkllm.test', toEmail: 'me@starkllm.test', subject: 'Done', emailFormat: 'text', text: 'It ran.', options: {} });
  assert.ok(!('credentials' in r.nodes[5]), 'no credentials: the user picks the mail account in n8n');
  assert.deepStrictEqual(p.Code, { mode: 'runOnceForAllItems', language: 'javaScript', jsCode: 'return $input.all();' });
  assert.deepStrictEqual(p.Respond, { respondWith: 'text', responseBody: 'thanks', options: {} });
  assert.match(b.warnings.join(' '), /"Code" is a Code step/, 'the code step comes with a warning');

  // schedules by the hour and every few minutes; a webhook without a respond step answers at once
  const hourly = simple.build({ steps: [{ type: 'Schedule Trigger', params: { every: 'hours', minute: 5 } }, { type: 'http-request', params: { url: 'https://a.org' } }] });
  assert.deepStrictEqual(runCode(hourly.code).nodes[0].parameters.rule.interval[0], { field: 'hours', hoursInterval: 1, triggerAtMinute: 5 });
  assert.strictEqual(hourly.name, 'New workflow');
  const plain = simple.build({ steps: [{ type: 'webhook_trigger', params: { path: 'x' } }, { type: 'set_fields', params: { fields: { a: 1 } } }] });
  assert.strictEqual(runCode(plain.code).nodes[0].parameters.responseMode, 'onReceived');
  // an IF as the last step has no branch
  assert.match(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'if', params: { field: 'a', op: 'is_not_empty' } }] }).code, /\.add\(s1\)\n {2}\.to\(s2\);/);
});

test('every check: a bad input creates nothing and says what is wrong', () => {
  const bad = (input, re) => {
    const b = simple.build(input);
    assert.ok(b.error, `accepted: ${JSON.stringify(input).slice(0, 120)}`);
    assert.match(b.error, re);
    assert.ok(!b.code);
  };
  const trig = { type: 'manual_trigger' };
  const http = (url) => ({ steps: [trig, { type: 'http_request', params: { url } }] });
  bad({}, /steps is missing/);
  bad({ steps: [] }, /steps is missing/);
  bad({ steps: Array.from({ length: 21 }, (_, k) => (k ? { type: 'wait', params: { amount: 1 } } : trig)) }, /at most 20 steps/);
  assert.ok(!simple.build({ steps: Array.from({ length: 20 }, (_, k) => (k ? { type: 'wait', params: { amount: 1 } } : trig)) }).error, '20 is fine');
  bad({ steps: [{ type: 'Workflow' }] }, /type must be one of/);
  for (const type of ['constructor', '__proto__', 'toString', 'hasOwnProperty']) bad({ steps: [{ type }] }, /type must be one of/);
  bad({ template: 'constructor' }, /unknown template/);
  bad({ steps: [trig, { type: 'if', params: { field: 'a', op: 'constructor', value: 'x' } }] }, /op must be one of/);
  bad({ steps: [{ type: 'set_fields', params: { fields: { a: 1 } } }] }, /step 1 must be a trigger/);
  bad({ steps: [trig, { type: 'schedule_trigger' }] }, /only step 1 is a trigger/);
  bad({ steps: [trig, { type: 'respond_to_webhook' }] }, /needs webhook_trigger/);
  bad({ steps: [42] }, /must be an object/);
  bad({ steps: [{ ...trig, extra: 1 }] }, /only type, name and params/);
  bad({ steps: [trig, { type: 'wait', params: { amount: 1, sleep: true } }] }, /takes amount, unit; not sleep/);
  bad({ steps: [{ ...trig, params: { x: 1 } }] }, /takes no params/);
  bad({ steps: [trig, { type: 'wait', params: 'soon' }] }, /params must be an object/);
  // names
  bad({ name: 'a\nb', steps: [trig] }, /name must be one line/);
  bad({ name: 'x'.repeat(129), steps: [trig] }, /at most 128/);
  bad({ steps: [{ ...trig, name: 'Same' }, { type: 'wait', name: 'same', params: { amount: 1 } }] }, /used twice/);
  bad({ steps: [{ ...trig, name: 'x'.repeat(65) }] }, /at most 64/);
  bad({ steps: [{ ...trig, name: 'a\u2028b' }] }, /one line/);
  // URLs: http and https only, no name or password
  for (const u of ['ftp://starkllm.test/f', 'javascript:alert(1)', 'file:///C:/x', 'data:text/plain,hi', 'starkllm test', 'news.txt', '']) bad(http(u), /url/);
  bad(http('https://user:pw@starkllm.test'), /no name or password/);
  bad({ steps: [trig, { type: 'http_request', params: { url: 'https://a.org', method: 'TRACE' } }] }, /method must be one of/);
  bad({ steps: [trig, { type: 'http_request', params: { url: 'https://a.org', body: { a: 1 } } }] }, /GET or HEAD request has no body/);
  bad({ steps: [trig, { type: 'http_request', params: { url: 'https://a.org', method: 'POST', body: '[1]' } }] }, /body must be a JSON object/);
  // the other steps
  bad({ steps: [{ type: 'schedule_trigger', params: { every: 'day', at: '25:00' } }] }, /time like/);
  bad({ steps: [{ type: 'schedule_trigger', params: { every: 'minutes', minutes: 0 } }] }, /1 to 59/);
  bad({ steps: [{ type: 'schedule_trigger', params: { every: 'week' } }] }, /every must be/);
  bad({ steps: [{ type: 'webhook_trigger', params: { path: '../admin' } }] }, /path must be/);
  bad({ steps: [{ type: 'webhook_trigger', params: { path: 'a b' } }] }, /path must be/);
  bad({ steps: [trig, { type: 'set_fields', params: { fields: {} } }] }, /fields must be an object/);
  bad({ steps: [trig, { type: 'set_fields', params: { fields: { 'a b': 1 } } }] }, /field name/);
  bad({ steps: [trig, { type: 'set_fields', params: { fields: { a: { deep: 1 } } } }] }, /text, a number or true\/false/);
  bad({ steps: [trig, { type: 'set_fields', params: { fields: Object.fromEntries(Array.from({ length: 21 }, (_, k) => [`f${k}`, k])) } }] }, /at most 20 fields/);
  bad({ steps: [trig, { type: 'if', params: { field: '$json; evil()', op: 'equals', value: 'x' } }] }, /field must be the name of a field/);
  bad({ steps: [trig, { type: 'if', params: { field: 'a', op: 'matches', value: 'x' } }] }, /op must be one of/);
  bad({ steps: [trig, { type: 'if', params: { field: 'a', op: 'greater', value: 'many' } }] }, /value must be a number/);
  bad({ steps: [trig, { type: 'wait', params: { amount: -1 } }] }, /amount must be/);
  bad({ steps: [trig, { type: 'wait', params: { amount: 1, unit: 'weeks' } }] }, /unit must be/);
  bad({ steps: [trig, { type: 'send_email', params: { to: 'a@b.org, c@d.org', from: 'x@y.org', subject: 's', text: 't' } }] }, /to must be one email/);
  bad({ steps: [trig, { type: 'send_email', params: { to: 'a@b.org', from: 'x@y.org', subject: 's' } }] }, /text is missing/);
  bad({ steps: [trig, { type: 'send_email', params: { to: 'a@b.org', from: 'x@y.org', subject: 'a\nBcc: z@z.org', text: 't' } }] }, /subject must be one line/);
  bad({ steps: [trig, { type: 'code', params: { js: 'x'.repeat(5001) } }] }, /longer than 5000/);
  bad({ steps: [trig, { type: 'code', params: {} }] }, /js is missing/);
  // templates
  bad({ template: 'nope' }, /unknown template; one of: daily_call_url/);
  bad({ template: 'daily_call_url', steps: [{ type: 'Workflow' }] }, /type must be one of.*never both/);
  bad({ template: 'daily_call_url', fields: { url: 'https://a.org', hour: 8 } }, /missing the field time\. It takes time, url, method; not: hour/);
  bad({ template: 'daily_call_url', fields: { time: '08:00', url: 'ftp://a.org' } }, /http:\/\/ or https:\/\//);
});

test('text of the model never becomes code: quotes, backticks and ${} stay inside JSON strings', () => {
  const evil = '"); require("child_process").exec("calc"); ("';
  const b = simple.build({ name: `x${evil}`, steps: [{ type: 'manual_trigger', name: `n${evil}` }, { type: 'set_fields', name: '`${process.exit(1)}`', params: { fields: { a: `${evil}\`\${1}\`` } } }] });
  assert.ok(!b.error, b.error);
  const r = runCode(b.code); // throws if anything escaped its string
  assert.strictEqual(r.wf.name, `x${evil}`);
  assert.strictEqual(r.nodes[0].name, `n${evil}`);
  assert.strictEqual(r.nodes[1].name, '`${process.exit(1)}`');
  assert.strictEqual(r.nodes[1].parameters.assignments.assignments[0].value, `${evil}\`\${1}\``);
  assert.ok(!/\brequire\b/.test(b.code.replace(/"(?:[^"\\]|\\.)*"/g, '""')), 'require only inside strings');
});

test('the tool: offered first among the create tools; small models are steered away from the code tools', () => {
  const tools = core.toolsFor(TOOL_NAMES.map((name) => ({ name, inputSchema: { type: 'object', properties: {} } })));
  const names = tools.map((t) => t.name);
  assert.ok(names.indexOf('create_workflow_simple') >= 0 && names.indexOf('create_workflow_simple') < names.indexOf('create_workflow'));
  const t = tools.find((x) => x.name === 'create_workflow_simple');
  assert.strictEqual(t.mode, 'auto');
  assert.strictEqual(t.tier, 'write');
  assert.match(t.description, /WITHOUT code/);
  assert.match(t.description, /switched off/);
  assert.ok(JSON.stringify(t.parameters).length < 3000);
  assert.deepStrictEqual(t.parameters.properties.template.enum, Object.keys(simple.TEMPLATES));
  assert.deepStrictEqual(t.parameters.properties.steps.items.properties.type.enum, Object.keys(simple.STEP_TYPES));

  const desc = (billions, name) => simple.steer(tools, billions).find((x) => x.name === name).description;
  for (const b of [8, 9, 14, 14.8]) {
    assert.match(desc(b, 'create_workflow'), /^NOT for your model: use create_workflow_simple/, `${b}B`);
    assert.match(desc(b, 'workflow_sdk_reference'), /^NOT for your model/);
  }
  for (const b of [32, 70, null]) assert.match(desc(b, 'create_workflow'), /^Advanced, for large models; for simple workflows use create_workflow_simple/, `${b}`);
  assert.strictEqual(desc(8, 'create_workflow_simple'), t.description, 'the simple tool is never changed');
  assert.strictEqual(desc(8, 'list_workflows'), tools.find((x) => x.name === 'list_workflows').description);
  for (const b of [8, null]) for (const x of simple.steer(tools, b)) assert.ok(`${x.description} (tool of your n8n)`.length < 600, x.name);
});

// ── the whole way, against the stand-in for n8n ──
async function setup(t) {
  const fake = createFakeN8n();
  const base = await fake.listen();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-simple-'));
  const conn = new client.HttpConnection({ url: `${base}/mcp-server/http`, headers: { Authorization: `Bearer ${fake.token}` } });
  t.after(async () => { await fake.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  await client.connect(conn);
  const backups = core.createBackups({ dir });
  return { fake, base, backups, c: core.createConnector({ conn, backups, base, sleep: async () => {}, pollTries: 5 }) };
}

test('end to end: a template is validated, created switched off, read back, and a copy is kept', async (t) => {
  const s = await setup(t);
  const made = await s.c.run('create_workflow_simple', { template: 'daily_call_url', fields: { time: '07:15', url: 'https://starkllm.test/report' }, name: 'Morning report' });
  assert.strictEqual(made.verified, true, made.text);
  assert.strictEqual(made.workflowId, 'wf0001');
  assert.match(made.text, /^Created and read back from n8n: workflow "Morning report" \(id wf0001\), 2 nodes, switched off\./);
  assert.match(made.text, /the user switches it on: they say "activate it" \(for example "schalte ihn ein"\) and confirm the card in the chat \(for you: activate_workflow\)/);
  assert.match(made.text, /A copy of the new workflow is kept: wf0001\/[0-9TZ-]+-create\./);
  assert.ok(!('backupId' in made), 'no "restore the version before" for a new workflow');
  const names = s.fake.calls.map((x) => x.name);
  assert.ok(names.indexOf('validate_workflow') < names.indexOf('create_workflow_from_code'), 'validated first');
  assert.ok(names.lastIndexOf('get_workflow_details') > names.indexOf('create_workflow_from_code'), 'read back after');
  assert.ok(!names.includes('publish_workflow'), 'never switched on');
  const sent = s.fake.calls.find((x) => x.name === 'create_workflow_from_code').args;
  assert.strictEqual(sent.name, 'Morning report');
  assert.doesNotMatch(sent.code, /^\s*import/m);
  // what n8n keeps: the nodes with the parameters StarkLLM wrote, connected, inactive
  const wf = s.fake.workflows.get('wf0001').wf;
  assert.strictEqual(wf.active, false);
  assert.deepStrictEqual(wf.nodes.map((n) => [n.name, n.type]), [['Every day', 'n8n-nodes-base.scheduleTrigger'], ['Call URL', 'n8n-nodes-base.httpRequest']]);
  assert.deepStrictEqual(wf.nodes[0].parameters.rule.interval[0], { field: 'days', daysInterval: 1, triggerAtHour: 7, triggerAtMinute: 15 });
  assert.strictEqual(wf.nodes[1].parameters.url, 'https://starkllm.test/report');
  assert.deepStrictEqual(wf.connections, { 'Every day': { main: [[{ node: 'Call URL', type: 'main', index: 0 }]] } });
  const copies = s.backups.list('wf0001');
  assert.strictEqual(copies.length, 1);
  assert.strictEqual(copies[0].action, 'create');
  assert.strictEqual(s.backups.read(copies[0].id).workflow.nodes.length, 2, 'the copy is importable in n8n');
});

test('end to end: steps with an IF, a code step warns, a bad input never reaches n8n, a lying n8n is not verified', async (t) => {
  const s = await setup(t);
  const made = await s.c.run('create_workflow_simple', { name: 'Check', steps: [{ type: 'manual_trigger' }, { type: 'http_request', params: { url: 'http://127.0.0.1:9000/x' } }, { type: 'if', params: { field: 'ok', op: 'equals', value: 'yes' } }, { type: 'code', params: { js: 'return items;' } }] });
  assert.strictEqual(made.verified, true, made.text);
  assert.match(made.text, /4 nodes, switched off/);
  assert.match(made.text, /Warning: "Code" is a Code step/);
  assert.match(made.text, /- If \[if\]/);

  const n = s.fake.calls.length;
  const bad = await s.c.run('create_workflow_simple', { steps: [{ type: 'manual_trigger' }, { type: 'http_request', params: { url: 'ftp://x.org' } }] });
  assert.strictEqual(bad.verified, false);
  assert.match(bad.text, /^NOT CREATED: step 2: url must start with http:\/\/ or https:\/\//);
  assert.match(bad.text, /\nverified: false\. Nothing was created in n8n\..*Never say it was created\./);
  assert.strictEqual(s.fake.calls.length, n, 'nothing reached n8n');

  // code the way the small models wrote it is refused by n8n (the stand-in does the same)
  const old = await s.c.run('create_workflow', { code: "import { Workflow } from 'n8n-workflow';\nexport default workflow('a', 'b')" });
  assert.match(old.text, /n8n found problems in the code, nothing was created/);

  s.fake.faults.createLies = true;
  const lie = await s.c.run('create_workflow_simple', { template: 'manual_set', fields: { fields: { a: 1 } } });
  assert.strictEqual(lie.verified, false);
  assert.match(lie.text, /NOT verified as saved/);
  assert.match(lie.text, /^NOT VERIFIED: n8n may have saved workflow wf\d+, but StarkLLM could not confirm it\.\nverified: false\. Tell the user it is NOT confirmed as created/);
});

// ── forgiving input (Topol night test, 16 Dec 2026: qwen3:14b, 15 everyday scenarios) ──
test('template AND steps: the one that works is used, with a note; a copy of the template\'s steps -> the template', () => {
  const tpl = { template: 'daily_call_url', fields: { time: '08:00', url: 'https://starkllm.test/feed' } };
  // the steps copy the template (types in the same order): the template with its fields
  const copy = simple.build({ ...tpl, steps: [{ type: 'schedule_trigger' }, { type: 'http_request' }] });
  assert.ok(!copy.error, copy.error);
  assert.deepStrictEqual(copy.nodes.map((n) => n.key), ['schedule_trigger', 'http_request']);
  assert.strictEqual(copy.nodes[1].parameters.url, 'https://starkllm.test/feed');
  assert.match(copy.notes.join(' '), /the template daily_call_url was used\. Next time send either template or steps, never both\./);
  // steps with a template that does not fit them (manual_http_if without its fields): the steps
  const steps = [{ type: 'schedule_trigger', params: { every: 'day', at: '07:30' } }, { type: 'http_request', params: { url: 'https://starkllm.test/rss' } }];
  const own = simple.build({ template: 'manual_http_if', steps });
  assert.ok(!own.error, own.error);
  assert.strictEqual(own.nodes[0].parameters.rule.interval[0].triggerAtHour, 7);
  assert.match(own.notes.join(' '), /the steps were used/);
  // steps with a template name that does not exist: the steps
  const made = simple.build({ template: 'rss_daily', steps });
  assert.ok(!made.error, made.error);
  assert.match(made.notes.join(' '), /no template "rss_daily"; your steps were used/);
  // a template with an empty steps list (or null) is just the template, no note
  for (const s of [[], null, '']) {
    const r = simple.build({ ...tpl, steps: s });
    assert.ok(!r.error, r.error);
    assert.deepStrictEqual(r.notes, []);
  }
  // neither works: one error, the rule said once
  const bad = simple.build({ template: 'manual_http_if', steps: [{ type: 'if' }] });
  assert.match(bad.error, /never both\.$/);
  assert.strictEqual((bad.error.match(/never both/g) || []).length, 1);
});

test('a template with missing or wrong fields: the error lists them, names a closer template and a call to copy', () => {
  const miss = simple.build({ template: 'manual_http_if', fields: { url: 'https://starkllm.test/api' } });
  assert.match(miss.error, /^template manual_http_if is missing the field field\./);
  assert.match(simple.build({ template: 'manual_http_if', fields: { url: 'https://a.org', op: 'equals' } }).error, /^template manual_http_if is missing the fields field, value\./);
  assert.match(miss.error, /Send for example: \{"template":"manual_http_if","fields":\{"url":"https:\/\/example\.org\/api","field":"status","op":"equals","value":"ok"\}\}/);
  // an op without a value to compare needs no value
  assert.ok(!simple.build({ template: 'manual_http_if', fields: { url: 'https://a.org', field: 'x', op: 'is_empty' } }).error);
  // the fields of another template: that one is named, with its example
  const other = simple.build({ template: 'manual_http_if', fields: { time: '08:00', url: 'https://starkllm.test/feed' } });
  assert.match(other.error, /^template manual_http_if is missing the field field\. It takes url, method, field, op, value; not: time\. The template daily_call_url fits these fields better; or send steps\. Send for example: \{"template":"daily_call_url"/);
  const mins = simple.build({ template: 'daily_call_url', fields: { minutes: 10, url: 'https://a.org' } });
  assert.match(mins.error, /every_minutes_call_url fits these fields better/);
  assert.match(simple.build({ template: 'webhook_set_respond' }).error, /missing the field path\..*"path":"new-order"/);
  assert.match(simple.build({ template: 'daily_call_url', fields: { url: 'https://a.org' } }).error, /missing the field time\./);
  // a value that is wrong: said without "step 2", with the template's example
  assert.match(simple.build({ template: 'daily_call_url', fields: { time: '08:00', url: 'ftp://a.org' } }).error, /^template daily_call_url: url must start with http:\/\/ or https:\/\/\. Send for example/);
  // a step error carries a step to copy
  assert.match(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'wait', params: { amount: -1 } }] }).error, /amount must be a number above 0\. Send for example: \{"type":"wait","params":\{"amount":5,"unit":"minutes"\}\}/);
});

test('shape mistakes with one clear meaning are normalized; then everything is checked as before', () => {
  const ok = (input) => { const b = simple.build(input); assert.ok(!b.error, `${b.error} <- ${JSON.stringify(input)}`); return b; };
  // one step instead of a list; the list as JSON text; a step as a bare type name
  assert.strictEqual(ok({ steps: { type: 'manual_trigger' } }).nodes.length, 1);
  assert.strictEqual(ok({ steps: '[{"type":"manual_trigger"},{"type":"wait","params":{"amount":"5"}}]' }).nodes[1].parameters.amount, 5);
  assert.strictEqual(ok({ steps: ['manual_trigger', { type: 'set_fields', params: { fields: { a: 1 } } }] }).nodes[0].key, 'manual_trigger');
  // type names as a model writes them, n8n's own names, and short ones
  const keys = ok({ steps: [{ type: 'Schedule Trigger' }, { type: 'n8n-nodes-base.httpRequest', params: { url: 'https://a.org' } }, { type: 'IF', params: { field: 'a', op: '>', value: '3' } }, { type: 'delay', params: { amount: 1, unit: 'minute' } }] }).nodes;
  assert.deepStrictEqual(keys.map((n) => n.key), ['schedule_trigger', 'http_request', 'if', 'wait']);
  assert.strictEqual(keys[2].parameters.conditions.conditions[0].operator.operation, 'gt');
  assert.strictEqual(keys[3].parameters.unit, 'minutes');
  // "parameters" for params, params next to the type, other names for params
  const p = ok({ steps: [{ type: 'manual_trigger' }, { node: 'http_request', parameters: { link: 'https://a.org', http_method: 'post', payload: '{"x":1}' } }, { type: 'send_email', recipient: 'me@starkllm.test', from: 'bot@starkllm.test', subject: 'News', message: 'Hi' }] }).nodes;
  assert.strictEqual(p[1].parameters.url, 'https://a.org');
  assert.strictEqual(p[1].parameters.method, 'POST');
  assert.strictEqual(p[1].parameters.jsonBody, '{"x":1}');
  assert.deepStrictEqual([p[2].parameters.toEmail, p[2].parameters.subject, p[2].parameters.text], ['me@starkllm.test', 'News', 'Hi']);
  // times and numbers as text
  for (const [at, h, m] of [['8', 8, 0], ['8 Uhr', 8, 0], ['8.30', 8, 30], ['08:15:00', 8, 15], [7, 7, 0]]) {
    const iv = ok({ steps: [{ type: 'schedule_trigger', params: { every: 'daily', time: at } }] }).nodes[0].parameters.rule.interval[0];
    assert.deepStrictEqual([iv.triggerAtHour, iv.triggerAtMinute], [h, m], String(at));
  }
  assert.strictEqual(ok({ steps: [{ type: 'schedule_trigger', params: { every: 'minutes', minutes: '10' } }] }).nodes[0].parameters.rule.interval[0].minutesInterval, 10);
  // templates: a written-out name, the template as an object, field names of another spelling, fields as JSON text
  assert.strictEqual(ok({ template: 'Daily Call URL', fields: { at: '8', feed: 'https://starkllm.test/rss' } }).nodes[0].parameters.rule.interval[0].triggerAtHour, 8);
  assert.strictEqual(ok({ template: { id: 'every_minutes_call_url', fields: { minutes: '5', url: 'https://a.org' } } }).nodes[0].parameters.rule.interval[0].minutesInterval, 5);
  assert.strictEqual(ok({ templateId: 'manual_set', parameters: { fields: '{"a":1}' } }).nodes[1].parameters.assignments.assignments[0].value, 1);
  assert.strictEqual(ok({ template: 'daily_call_url', fields: '{"time":"09:00","url":"https://a.org"}' }).nodes[1].parameters.url, 'https://a.org');
  // normalize is idempotent and leaves a correct call as it is
  const right = { name: 'X', template: 'daily_call_url', fields: { time: '08:00', url: 'https://a.org' } };
  assert.deepStrictEqual(simple.normalize(right), right);
  const once = simple.normalize({ steps: { type: 'IF', parameters: { field: 'a', operator: '==' , value: 1 } } });
  assert.deepStrictEqual(simple.normalize(once), once);
  // still refused: what has no single meaning
  assert.ok(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'wait', params: { amount: 'soon' } }] }).error);
  assert.ok(simple.build({ steps: [{ type: 'manual_trigger', params: { url: 'https://a.org' } }] }).error, 'a param of another step is not moved');
});

test('a service that needs the user\'s account: never swapped, the model is told to ask the user', () => {
  for (const type of ['gmail', 'Telegram', 'slack_message', 'n8n-nodes-base.gmail']) {
    const b = simple.build({ steps: [{ type: 'schedule_trigger' }, { type, params: {} }] });
    assert.match(b.error, /needs the user's own \w+ account and is not a step of create_workflow_simple\. Do NOT replace it with another service\./, type);
    assert.match(b.error, /Credentials › Create credential/);
  }
  assert.match(simple.build({ template: 'telegram_daily' }).error, /^Telegram needs the user's own Telegram account/);
  assert.match(simple.DESCRIPTION, /never swap services/);
  assert.match(simple.DESCRIPTION, /never both/);
  assert.match(simple.DESCRIPTION, /Ask one question or name your default/);
  // send_email is the user's own SMTP account: the result says how to add it
  const mail = simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'send_email', params: { to: 'a@b.org', from: 'c@d.org', subject: 's', text: 't' } }] });
  assert.match(mail.notes.join(' '), /SMTP credential/);
});

test('result texts: a failed or unconfirmed create says so in its first line; a verified one keeps its words', () => {
  assert.match(simple.failText('x'), /^NOT CREATED: x\nverified: false\./);
  const p = { notes: ['n1'] };
  assert.strictEqual(simple.resultText({ text: 'Created and read back from n8n: …', verified: true }, p).text, 'Created and read back from n8n: …\nNote: n1');
  assert.match(simple.resultText({ text: 'Error: n8n did not create the workflow: boom', verified: false, error: true }, p).text, /^NOT CREATED: n8n did not create the workflow: boom\nverified: false/);
  assert.match(simple.resultText({ text: 'Created, but the read-back differs: …', verified: false, workflowId: 'wf9' }, p).text, /^NOT VERIFIED: n8n may have saved workflow wf9/);
  assert.doesNotMatch(simple.resultText({ text: 'Created, but the read-back differs', verified: false, workflowId: 'wf9' }, p).text, /^Created/);
});

test('end to end: a messy call is built; an unknown tool name steers; an unconfirmed change carries the hard line', async (t) => {
  const s = await setup(t);
  const made = await s.c.run('create_workflow_simple', { template: 'daily_call_url', fields: { at: '8 Uhr', feed: 'https://starkllm.test/rss' }, steps: [{ type: 'schedule_trigger' }, { type: 'http_request' }], name: 'News' });
  assert.strictEqual(made.verified, true, made.text);
  assert.match(made.text, /^Created and read back from n8n: workflow "News"/);
  assert.match(made.text, /\nNote: You sent both template and steps; the template daily_call_url was used/);
  const steer = await s.c.run('create_workflow_from_template', {});
  assert.strictEqual(steer.verified, false);
  assert.match(steer.text, /^Error: there is no n8n tool "create_workflow_from_template"\. To create a workflow call create_workflow_simple with \{"template"/);
  assert.match(core.steerText('ext__n8n__create_workflow_simple', ['list_workflows', 'create_workflow']), /not available in this n8n now\. Creating works only with create_workflow/);
  assert.match(core.steerText('create_workflow_simple', ['list_workflows']), /allows only reading.*Nothing was created.*never say it was created/);
  assert.match(core.steerText('frobnicate', ['list_workflows', 'get_workflow']), /Available: list_workflows, get_workflow/);
  s.fake.faults.updateLies = true;
  const ed = await s.c.run('update_workflow', { workflowId: made.workflowId, operations: [{ type: 'renameNode', oldName: 'Every day', newName: 'Morning' }] });
  assert.strictEqual(ed.verified, false);
  assert.ok(ed.text.endsWith(core.UNVERIFIED_LINE), ed.text);
  assert.strictEqual((ed.text.match(/verified: false/g) || []).length, 1);
});

// ── "every day at 8:00 bring me the news": RSS, one mail or one file ──
test('rss_read, combine_items and write_file: n8n nodes as n8n wants them; a file gets its text converted first', () => {
  const b = simple.build({ steps: [{ type: 'schedule_trigger', params: { every: 'day', at: '08:00' } }, { type: 'rss', params: { feed: 'https://starkllm.test/rss.xml' } }, { type: 'aggregate', params: { fields: 'title, link' } }, { type: 'save_file', params: { file: '/home/node/.n8n-files/news.txt', content: 'Hello', append: 'true' } }] });
  assert.ok(!b.error, b.error);
  const r = runCode(b.code);
  assert.deepStrictEqual(r.nodes.map((n) => [n.type, n.version]), [['n8n-nodes-base.scheduleTrigger', 1.3], ['n8n-nodes-base.rssFeedRead', 1.1], ['n8n-nodes-base.aggregate', 1], ['n8n-nodes-base.set', 3.4], ['n8n-nodes-base.convertToFile', 1.1], ['n8n-nodes-base.readWriteFile', 1]]);
  assert.strictEqual(r.edges.length, 5, 'one chain');
  assert.deepStrictEqual(r.nodes[1].parameters, { url: 'https://starkllm.test/rss.xml', options: {} });
  assert.deepStrictEqual(r.nodes[2].parameters.fieldsToAggregate.fieldToAggregate.map((x) => x.fieldToAggregate), ['title', 'link']);
  assert.strictEqual(r.nodes[3].parameters.assignments.assignments[0].value, 'Hello');
  assert.deepStrictEqual(r.nodes[4].parameters, { operation: 'toText', sourceProperty: 'fileText', binaryPropertyName: 'data', options: { fileName: 'news.txt' } });
  assert.deepStrictEqual(r.nodes[5].parameters, { operation: 'write', fileName: '/home/node/.n8n-files/news.txt', dataPropertyName: 'data', options: { append: true } });
  assert.deepStrictEqual(r.nodes.slice(3).map((n) => n.name), ['Write file (text)', 'Write file (file)', 'Write file']);
  // where the file lands, and n8n 2.x's files folder
  assert.match(b.notes.join(' '), /writes \/home\/node\/\.n8n-files\/news\.txt on the computer where n8n runs.*N8N_RESTRICT_FILE_ACCESS_TO.*Tell the user where the file lands/);
  // without text: all items as one JSON file
  const json = runCode(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'write_file', params: { path: 'C:\\n8n\\out.json' } }] }).code);
  assert.deepStrictEqual(json.nodes[1].parameters, { operation: 'toJson', mode: 'once', binaryPropertyName: 'data', options: { fileName: 'out.json' } });
  assert.deepStrictEqual(json.nodes[2].parameters.options, {});
  // refused paths and values
  for (const path of ['../etc/passwd', '/a/../b', 'a\nb', '={{ $json.x }}', '', 'x'.repeat(256)]) {
    assert.match(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'write_file', params: { path } }] }).error, /path must be a file path/, JSON.stringify(path));
  }
  assert.match(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'write_file', params: { path: 'a.txt', append: 'maybe' } }] }).error, /append must be true or false/);
  assert.match(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'rss_read', params: { url: 'file:///etc/x' } }] }).error, /http:\/\/ or https:\/\//);
  assert.match(simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'combine_items', params: { fields: ['a b'] } }] }).error, /fields must be a list of field names/);
});

test('templates schedule_rss_email and schedule_rss_file: the headline example in one call', () => {
  const mail = simple.build({ template: 'schedule_rss_email', fields: { time: '8 Uhr', feed: 'https://starkllm.test/rss.xml', recipient: 'me@starkllm.test' } });
  assert.ok(!mail.error, mail.error);
  const m = runCode(mail.code);
  assert.deepStrictEqual(m.nodes[0].parameters.rule.interval[0], { field: 'days', daysInterval: 1, triggerAtHour: 8, triggerAtMinute: 0 });
  assert.deepStrictEqual([m.nodes[3].parameters.toEmail, m.nodes[3].parameters.fromEmail, m.nodes[3].parameters.subject], ['me@starkllm.test', 'me@starkllm.test', 'News of the day']);
  assert.match(m.nodes[3].parameters.text, /^=\{\{ \$json\.title\.slice\(0, 20\)\.map\(.*\$json\.link\[i\]\)\.join\('\\n'\) \}\}$/);
  assert.match(mail.notes.join(' '), /SMTP credential/);
  assert.match(simple.build({ template: 'schedule_rss_email', description: 'per E-Mail', fields: { time: '08:00', url: 'https://starkllm.test/rss.xml' } }).error, /missing the field to\..*"template":"schedule_rss_email"/);
  const file = simple.build({ template: 'schedule_rss_file', fields: { time: '06:30', url: 'https://starkllm.test/rss.xml', filename: '/home/node/.n8n-files/news.txt' } });
  assert.ok(!file.error, file.error);
  const f = runCode(file.code);
  assert.strictEqual(f.nodes.length, 6);
  assert.deepStrictEqual(f.nodes[5].parameters.options, { append: true }, 'a daily file grows by default');
  assert.match(f.nodes[3].parameters.assignments.assignments[0].value, /\$now\.toFormat\('yyyy-MM-dd'\)/);
  assert.match(file.notes.join(' '), /writes \/home\/node\/\.n8n-files\/news\.txt/);
  assert.deepStrictEqual(runCode(simple.build({ template: 'schedule_rss_file', fields: { time: '06:30', url: 'https://starkllm.test/rss.xml', path: 'n.txt', append: 'false' } }).code).nodes[5].parameters.options, {});
  assert.match(simple.DESCRIPTION, /schedule_rss_email \(time, url, to\); schedule_rss_file \(time, url, path\)/);
  for (const b of [8, null]) for (const x of simple.steer(core.toolsFor(TOOL_NAMES.map((name) => ({ name, inputSchema: { type: 'object', properties: {} } }))), b)) assert.ok(`${x.description} (tool of your n8n)`.length < 590, x.name);
});

test('a template with fields it does not take: left out with a note when everything it needs is there', () => {
  const b = simple.build({ template: 'daily_call_url', fields: { time: '08:00', url: 'https://a.org', hour: 8, text: 'x' } });
  assert.ok(!b.error, b.error);
  assert.deepStrictEqual(b.notes, ['Template daily_call_url does not take hour, text; left out.']);
  assert.strictEqual(b.nodes[1].parameters.url, 'https://a.org');
  // the night-test case: manual_http_if with path/text and nothing it needs -> the error with a call to copy
  const bad = simple.build({ template: 'manual_http_if', fields: { path: 'x', text: 'y' } });
  assert.match(bad.error, /^template manual_http_if is missing the fields url, field\. It takes url, method, field, op, value; not: path, text\. The template webhook_set_respond fits these fields better; or send steps\. Send for example/);
});

test('end to end: the RSS file template is created and read back with all six nodes', async (t) => {
  const s = await setup(t);
  const made = await s.c.run('create_workflow_simple', { template: 'schedule_rss_file', fields: { time: '08:00', url: 'https://starkllm.test/rss.xml', path: '/home/node/.n8n-files/news.txt' } });
  assert.strictEqual(made.verified, true, made.text);
  assert.match(made.text, /^Created and read back from n8n: workflow "News of the day to a file" \(id wf\d+\), 6 nodes, switched off\./);
  assert.match(made.text, /\nNote: "Write the news" writes \/home\/node\/\.n8n-files\/news\.txt on the computer where n8n runs/);
});

// ── BEFORE table, 16 Dec 2026 (de/en/fa, qwen3:14b) ──
test('made-up values are refused: placeholders and keys in urls; the model is told to ask, and for news to use RSS', () => {
  const step = (params, type = 'http_request') => simple.build({ steps: [{ type: 'manual_trigger' }, { type, params }] });
  const s09 = step({ url: 'https://newsapi.org/v2/top-headlines?country=de&apiKey=YOUR_API_KEY' });
  assert.match(s09.error, /^step 2: the url carries a key or token .*Never put a key into a url and never invent one: ask the user.*For news: ask which news site the user wants, then use schedule_rss_text \(or schedule_rss_email, schedule_rss_file/);
  for (const url of ['https://api.starkllm.test/x?token=abc', 'https://a.org/?api_key=1']) assert.match(step({ url }).error, /carries a key or token/, url);
  for (const [params, type] of [[{ url: 'https://<your feed url>' }], [{ url: 'https://your-feed-url.org' }, 'rss_read'], [{ to: '<your email>', from: 'a@b.org', subject: 's', text: 't' }, 'send_email'],
    [{ to: 'a@b.org', from: 'a@b.org', subject: 's', text: 'Key: YOUR_API_KEY' }, 'send_email'], [{ fields: { token: '[insert token]' } }, 'set_fields'], [{ path: '/home/xxx/news.txt' }, 'write_file']]) {
    assert.match(step(params, type).error, /is a placeholder\. Do not invent values: ask the user for the real/, JSON.stringify(params));
  }
  // ordinary words are no placeholder
  assert.ok(!step({ to: 'a@b.org', from: 'c@d.org', subject: 'Your news', text: 'Thanks for your email. Your name is on the list.' }, 'send_email').error);
  assert.ok(!simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'code', params: { js: 'const xxx = 1; return items;' } }] }).error, 'code is not checked for words');
  assert.match(simple.PARAMETERS.properties.template.description, /News: schedule_rss_text \(shown in the chat: show, zeig, als Text, ohne E-Mail\)/);
});

test('mail: the result says to ask whether the account is set up in n8n; a named service is not silently SMTP', () => {
  const b = simple.build({ name: 'Gmail every minute', steps: [{ type: 'schedule_trigger', params: { every: 'minute' } }, { type: 'send_email', name: 'Send Gmail', params: { to: 'me@gmail.com', from: 'me@gmail.com', subject: 'Hi', text: 'Hello' } }] });
  assert.ok(!b.error, b.error);
  assert.match(b.notes.join(' '), /Ask the user whether that mail account is set up in n8n before it is switched on \(activate_workflow\)/);
  assert.match(b.notes.join(' '), /never say mails are being sent/);
  assert.match(b.notes.join(' '), /You named gmail for "Send Gmail", but this step sends by SMTP, not with n8n's gmail node\. Tell the user that and ask/);
  assert.ok(!simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'send_email', params: { to: 'me@gmail.com', from: 'a@b.org', subject: 'Hi', text: 'x' } }] }).notes.some((n) => /You named/.test(n)), 'a gmail.com address alone is fine');
});

test('every minute stays every minute: no silent default; "5 minutes" is read; out of range is said, not changed', () => {
  const iv = (params) => { const b = simple.build({ steps: [{ type: 'schedule_trigger', params }] }); assert.ok(!b.error, b.error); return b.nodes[0].parameters.rule.interval[0]; };
  assert.strictEqual(iv({ every: 'minute' }).minutesInterval, 1);
  assert.strictEqual(iv({ every: 'every minute' }).minutesInterval, 1);
  assert.strictEqual(iv({ every: 'minutely' }).minutesInterval, 1);
  assert.strictEqual(iv({ every: '5 minutes' }).minutesInterval, 5);
  assert.strictEqual(iv({ every: '1 min' }).minutesInterval, 1);
  assert.strictEqual(iv({ every: 'minutes', minutes: 1 }).minutesInterval, 1);
  assert.match(simple.build({ steps: [{ type: 'schedule_trigger', params: { every: 'minutes' } }] }).error, /minutes is missing: how many minutes between runs \(1 to 59\)\? Ask the user/);
  assert.match(simple.build({ steps: [{ type: 'schedule_trigger', params: { every: 'minutes', minutes: 90 } }] }).error, /1 to 59 \(n8n runs at most every minute; for every hour use every:"hour", for every N hours every:"hours" with hours:N\)/);
});

// Topol, real n8n, 16 Dec 2026 (S01-S17)
test('example addresses (example.org/.com/.net) are never sent to n8n: the model is told to ask', () => {
  for (const [step, key] of [
    [{ type: 'rss_read', params: { url: 'https://example.org/rss.xml' } }, 'url'],
    [{ type: 'http_request', params: { url: 'https://www.example.com/feed' } }, 'url'],
    [{ type: 'send_email', params: { to: 'me@example.org', from: 'bot@mine.de', subject: 's', text: 't' } }, 'to'],
    [{ type: 'send_email', params: { to: 'me@mine.de', from: 'n8n@example.net', subject: 's', text: 't' } }, 'from'],
  ]) {
    const b = simple.build({ steps: [{ type: 'manual_trigger' }, step] });
    assert.match(b.error, new RegExp(`^step 2: ${key} ".*" is an example address \\(example\\.org/example\\.com\\), not the user's\\. Never send it to n8n: ask the user`), JSON.stringify(step));
  }
  assert.match(simple.build({ template: 'schedule_rss_email', fields: { time: '08:00', url: 'https://example.org/rss.xml', to: 'me@mine.de' } }).error, /is an example address/);
  // names that only look alike pass
  assert.ok(!simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'http_request', params: { url: 'https://myexample.org/x' } }] }).error);
  assert.ok(!simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'http_request', params: { url: 'https://example.org.mine.de/x' } }] }).error);
});

test('http_request to a mail or chat service is refused: send_email or n8n\'s own node with the user\'s account', () => {
  for (const url of ['https://gmail.googleapis.com/gmail/v1/users/me/messages/send', 'https://mail.google.com/mail', 'https://api.telegram.org/bot1/sendMessage', 'https://smtp.gmail.com/', 'https://hooks.slack.com/services/x', 'https://graph.microsoft.com/v1.0/me/sendMail']) {
    const b = simple.build({ steps: [{ type: 'schedule_trigger' }, { type: 'http_request', params: { url, method: 'POST', body: { a: 1 } } }] });
    assert.match(b.error, /is a mail or chat service; http_request cannot send with it\. Sending mail or Telegram messages needs the user's own account in n8n: ask the user\..*send_email/, url);
  }
  assert.ok(!simple.build({ steps: [{ type: 'manual_trigger' }, { type: 'http_request', params: { url: 'https://www.google.com/search?q=n8n' } }] }).error);
});

test('a template that does not fit always proposes the matching steps; reminders get what n8n can do', () => {
  const miss = simple.build({ template: 'schedule_rss_email', description: 'mail me the news', fields: { time: '08:00', url: 'https://news.mine.de/rss' } }).error;
  assert.match(miss, /If no template fits, call create_workflow_simple again with exactly these arguments \(valid JSON; replace only a "<…>" value with the user's answer, change nothing else\): \{"steps":\[\{"type":"schedule_trigger".*"rss_read","name":"Read the feed","params":\{"url":"https:\/\/news\.mine\.de\/rss"\}.*"send_email","name":"Mail the news","params":\{"to":"<your to: ask the user>"/);
  // the proposed steps, copied as they are, are refused until the user answers
  const proposed = JSON.parse(miss.slice(miss.indexOf('{"steps"')));
  assert.match(simple.build(proposed).error, /placeholder.*ask the user/);
  const bad = simple.build({ template: 'daily_call_url', fields: { time: '25:99', url: 'https://a.mine.de' } }).error;
  assert.match(bad, /If no template fits, call create_workflow_simple again with exactly these arguments/);
  assert.match(simple.build({ template: 'nope' }).error, /If no template fits, send steps instead/);
  assert.match(simple.DESCRIPTION, /If no template fits, use steps, e\.g\./);
  assert.match(simple.DESCRIPTION, /schedule_http_file \(time, url, path\)/);
  for (const r of [simple.build({ template: 'deadline_reminder' }).error, simple.build({ steps: [{ type: 'schedule_trigger' }, { type: 'reminder' }] }).error, simple.build({ template: 'Fristen erinnern' }).error]) {
    assert.match(r, /For a reminder n8n runs a schedule_trigger.*send_email.*write_file.*Telegram.*ask: which dates, what time, and how to be reminded.*Never say n8n cannot remind/);
  }
  assert.ok(!/For a reminder/.test(simple.build({ template: 'nope' }).error));
});

test('the create result lists the steps n8n read back and names what was asked for but not built', () => {
  const nodes = [{ name: 'Every day', type: 'scheduleTrigger' }, { name: 'Call URL', type: 'httpRequest' }];
  const out = simple.resultText({ verified: true, text: 'Created and read back from n8n: workflow "X" (id wf1), 2 nodes, switched off.', nodes }, { notes: [] }, 'Price watch Fetch the page, extract the price and append it to a CSV file');
  assert.match(out.text, /\nSteps in n8n \(read back\): Every day \[scheduleTrigger\]; Call URL \[httpRequest\]\./);
  assert.match(out.text, /\nNOT BUILT \(named in the name or description, but no step does it\): write or append to a file, extract a field\. Tell the user plainly/);
  const full = simple.resultText({ verified: true, text: 'Created and read back from n8n: x', nodes: [...nodes, { name: 'Write', type: 'readWriteFile' }] }, { notes: [] }, 'append to a file');
  assert.ok(!/NOT BUILT/.test(full.text));
  assert.deepStrictEqual(simple.notBuilt('Daily news by mail', [{ type: 'scheduleTrigger' }, { type: 'rssFeedRead' }]), ['send a mail']);
  assert.deepStrictEqual(simple.notBuilt('Morning ping', nodes), []);
  // a failed create says nothing about steps
  assert.ok(!/Steps in n8n/.test(simple.resultText({ verified: false, text: 'Error: no' }, { notes: [] }, 'file').text));
});

// Topol, real n8n, 16 Dec 2026: S04/S05 (a refused schedule, then a broken retry) and DE S02 (the weather into a file
// got the mail template)
test('cron and other near-misses of a schedule are read: every 6 hours, a daily cron, 120 minutes', () => {
  const iv = (params) => { const b = simple.build({ steps: [{ type: 'schedule_trigger', params }, { type: 'http_request', params: { url: 'https://a.mine.de' } }] }); assert.ok(!b.error, b.error); return b.nodes[0].parameters.rule.interval[0]; };
  const hours6 = { field: 'hours', hoursInterval: 6, triggerAtMinute: 0 };
  assert.deepStrictEqual(iv({ cron: '0 */6 * * *' }), hours6);
  assert.deepStrictEqual(iv({ every: '0 */6 * * *' }), hours6);
  assert.deepStrictEqual(iv({ cronExpression: '0 0 */6 * * *' }), hours6);
  assert.deepStrictEqual(iv({ every: 'every 6 hours' }), hours6);
  assert.deepStrictEqual(iv({ every: 'hours', hours: '6' }), hours6);
  assert.deepStrictEqual(iv({ every: 'minutes', minutes: 360 }), hours6);
  assert.deepStrictEqual(iv({ at: '30 7 * * *' }), { field: 'days', daysInterval: 1, triggerAtHour: 7, triggerAtMinute: 30 });
  assert.deepStrictEqual(iv({ cron: '*/15 * * * *' }), { field: 'minutes', minutesInterval: 15 });
  assert.deepStrictEqual(iv({ cron: '15 * * * *' }), { field: 'hours', hoursInterval: 1, triggerAtMinute: 15 });
  assert.match(simple.build({ steps: [{ type: 'schedule_trigger', params: { cron: '0 8 * * 1-5' } }] }).error, /a cron expression is read only as a plain daily, hourly or minute schedule \(no weekdays\)/);
  assert.match(simple.build({ steps: [{ type: 'schedule_trigger', params: { every: 'hours', hours: 30 } }] }).error, /hours must be a whole number from 1 to 23/);
  // a template's time as cron
  const t = simple.build({ template: 'daily_call_url', fields: { time: '0 */6 * * *', url: 'https://a.mine.de/ping' } });
  assert.ok(!t.error, t.error);
  assert.strictEqual(t.nodes[0].name, 'Every few hours');
  assert.deepStrictEqual(t.nodes[0].parameters.rule.interval[0], hours6);
});

test('a refused template proposes a whole call that is valid JSON and builds once the user\'s answer is filled in', () => {
  const err = simple.build({ name: 'Weather by mail', template: 'schedule_rss_email', fields: { time: '07:00', url: 'https://wetter.mine.de/rss' } }).error;
  const call = JSON.parse(err.slice(err.indexOf('{"steps"')));
  assert.strictEqual(call.name, 'Weather by mail');
  assert.deepStrictEqual(call.steps.map((x) => x.type), ['schedule_trigger', 'rss_read', 'combine_items', 'send_email']);
  call.steps[3].params.to = 'me@mine.de';
  call.steps[3].params.from = 'me@mine.de';
  const b = simple.build(simple.normalize(call));
  assert.ok(!b.error, b.error);
  assert.strictEqual(b.name, 'Weather by mail');
});

test('template choice: a file and no mail never builds the mail template; an address that is no feed prefers schedule_http_file', () => {
  // the fields say file: the file template is built, with a note
  const withPath = simple.build({ template: 'schedule_rss_email', name: 'Morning weather', fields: { time: '07:00', url: 'https://wetter.mine.de/api/today', path: '/home/node/.n8n-files/weather.txt' } });
  assert.ok(!withPath.error, withPath.error);
  assert.deepStrictEqual(withPath.nodes.map((n) => n.key), ['schedule_trigger', 'http_request', 'set_fields', 'convert_to_file', 'write_file'].filter((k) => withPath.nodes.some((n) => n.key === k)));
  assert.ok(!withPath.nodes.some((n) => n.key === 'send_email' || n.key === 'rss_read'));
  assert.ok(withPath.notes.some((x) => /schedule_http_file/.test(x)));
  // the words say file (in any of the app's languages), no mail: refused with the file template's call
  for (const description of ['Jeden Morgen um 7 das Wetter holen und in eine Datei speichern', 'save the weather to a file', 'guardar en un archivo', 'enregistrer dans un fichier', 'dosyaya kaydet', '保存到文件', 'ファイルに保存', '\u062f\u0631 \u0641\u0627\u06cc\u0644 \u0630\u062e\u06cc\u0631\u0647 \u06a9\u0646', '\u0627\u062d\u0641\u0638 \u0641\u064a \u0645\u0644\u0641']) {
    const e = simple.build({ template: 'schedule_rss_email', name: 'Wetter', description, fields: { time: '07:00', url: 'https://wetter.mine.de/api/today' } }).error;
    assert.match(e, /^the request names a file and no mail: schedule_rss_email sends a mail\. Use schedule_http_file/, description);
  }
  // mail named, or an address to mail to: the mail template stays
  assert.ok(!simple.build({ template: 'schedule_rss_email', description: 'Datei und E-Mail', fields: { time: '07:00', url: 'https://n.mine.de/rss', to: 'me@mine.de' } }).error);
  // a feed goes to the RSS file template
  assert.match(simple.build({ template: 'schedule_rss_email', description: 'in eine Datei', fields: { time: '07:00', url: 'https://n.mine.de/rss.xml' } }).error, /Use schedule_rss_file/);
  assert.match(simple.PARAMETERS.properties.template.description, /schedule_rss_email ONLY when the user asks for a mail.*Datei.*schedule_http_file/);
});

test('NOT BUILT parts name the nodes to connect from, exactly', () => {
  const out = simple.resultText({ verified: true, text: 'Created and read back from n8n: x', nodes: [{ name: 'Every day', type: 'scheduleTrigger' }, { name: 'Summary', type: 'set' }] }, { notes: [] }, 'mail the summary');
  assert.match(out.text, /Add them with update_workflow \(connect from a node name exactly as listed here: "Every day", "Summary"\)/);
});

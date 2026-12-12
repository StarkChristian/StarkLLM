// Create an n8n workflow without writing code (docs/connections.md, "n8n", "Simple steps and templates"). Small local
// models (llama3.1:8b, qwen3.5:9b, qwen3:14b; Topol, 12 Dec 2026) could not write n8n Workflow SDK code: every one put
// `import { Workflow } from 'n8n-workflow'` or `export class …` in it, and n8n refused it. Here the model gives plain
// JSON (a template id with a few fields, or up to 20 steps in order) and StarkLLM writes the SDK code itself, from a
// small allow-list of node types, every value checked first and written with JSON.stringify (no text of the model ever
// becomes code). No Electron: tested in desktop/test/n8n-simple.test.js.
//
// The code follows n8n's own Workflow SDK reference (@n8n/workflow-sdk 1.5.3, prompts/sdk-reference): no import line
// (n8n's interpreter refuses imports; workflow, trigger, node and ifElse are given), one `const` per node, then
// `export default workflow(id, name).add(trigger).to(next)…`; an IF passes to the next step on its true branch with
// `.onTrue(…)`. n8n creates every workflow switched off; switching it on stays activate_workflow with the user's yes.

const MAX_STEPS = 20;
const MAX_TEXT = 2000;
const MAX_CODE = 5000;
const MAX_FIELDS = 20;

// the steps a model may use: n8n's node type, its version (as in n8n's SDK reference), the parameters allowed
const STEP_TYPES = {
  manual_trigger: { type: 'n8n-nodes-base.manualTrigger', version: 1, trigger: true, label: 'Start', params: [] },
  schedule_trigger: { type: 'n8n-nodes-base.scheduleTrigger', version: 1.3, trigger: true, label: 'Schedule', params: ['every', 'at', 'minutes', 'minute'] },
  webhook_trigger: { type: 'n8n-nodes-base.webhook', version: 2.1, trigger: true, label: 'Webhook', params: ['path', 'method'] },
  set_fields: { type: 'n8n-nodes-base.set', version: 3.4, label: 'Set fields', params: ['fields'] },
  http_request: { type: 'n8n-nodes-base.httpRequest', version: 4.3, label: 'HTTP Request', params: ['url', 'method', 'body'] },
  if: { type: 'n8n-nodes-base.if', version: 2.2, label: 'If', params: ['field', 'op', 'value'] },
  wait: { type: 'n8n-nodes-base.wait', version: 1.1, label: 'Wait', params: ['amount', 'unit'] },
  send_email: { type: 'n8n-nodes-base.emailSend', version: 2.1, label: 'Send email', params: ['to', 'from', 'subject', 'text'] },
  respond_to_webhook: { type: 'n8n-nodes-base.respondToWebhook', version: 1.1, label: 'Respond', params: ['text'] },
  code: { type: 'n8n-nodes-base.code', version: 2, label: 'Code', params: ['js'] },
};
const METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD'];
const UNITS = ['seconds', 'minutes', 'hours', 'days'];
// the IF operators: n8n's operator type and operation; single: no value to compare with
const OPS = {
  equals: { type: 'string', operation: 'equals' },
  not_equals: { type: 'string', operation: 'notEquals' },
  contains: { type: 'string', operation: 'contains' },
  greater: { type: 'number', operation: 'gt' },
  less: { type: 'number', operation: 'lt' },
  is_empty: { type: 'string', operation: 'empty', single: true },
  is_not_empty: { type: 'string', operation: 'notEmpty', single: true },
};
const CONTROL = /[\u0000-\u001f\u007f\u2028\u2029]/;
const FIELD_RE = /^[A-Za-z_][A-Za-z0-9_]{0,63}(\.[A-Za-z_][A-Za-z0-9_]{0,63}){0,4}$/;
const PATH_RE = /^(?!.*\.\.)[A-Za-z0-9_-]+(\/[A-Za-z0-9_-]+){0,4}$/;
const EMAIL_RE = /^[^\s@<>,;"]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;
const TIME_RE = /^([01]?\d|2[0-3]):([0-5]\d)$/;

// ── templates: an id and a few fields -> steps ──
const TEMPLATES = {
  daily_call_url: {
    title: 'Daily URL call', about: 'every day at HH:MM call a URL', fields: ['time', 'url', 'method'],
    steps: (f) => [{ type: 'schedule_trigger', name: 'Every day', params: { every: 'day', at: f.time } }, { type: 'http_request', name: 'Call URL', params: { url: f.url, method: f.method || 'GET' } }],
  },
  every_minutes_call_url: {
    title: 'URL call every few minutes', about: 'every N minutes call a URL', fields: ['minutes', 'url', 'method'],
    steps: (f) => [{ type: 'schedule_trigger', name: 'Every few minutes', params: { every: 'minutes', minutes: f.minutes } }, { type: 'http_request', name: 'Call URL', params: { url: f.url, method: f.method || 'GET' } }],
  },
  webhook_set_respond: {
    title: 'Webhook with an answer', about: 'a webhook sets fields and answers', fields: ['path', 'fields'],
    steps: (f) => [{ type: 'webhook_trigger', name: 'Webhook', params: { path: f.path, method: 'POST' } }, { type: 'set_fields', name: 'Set fields', params: { fields: f.fields || { received: true } } }, { type: 'respond_to_webhook', name: 'Respond', params: {} }],
  },
  manual_http_if: {
    title: 'Call a URL and check the answer', about: 'by hand: call a URL, then check a field of the answer', fields: ['url', 'method', 'field', 'op', 'value'],
    steps: (f) => [{ type: 'manual_trigger', name: 'Start', params: {} }, { type: 'http_request', name: 'Call URL', params: { url: f.url, method: f.method || 'GET' } }, { type: 'if', name: 'Check answer', params: { field: f.field, op: f.op || 'is_not_empty', value: f.value } }],
  },
  manual_set: {
    title: 'Set fields', about: 'by hand: set some fields', fields: ['fields'],
    steps: (f) => [{ type: 'manual_trigger', name: 'Start', params: {} }, { type: 'set_fields', name: 'Set fields', params: { fields: f.fields || { hello: 'world' } } }],
  },
};

// a step type as a model writes it: "Manual Trigger", "http-request", "IF" -> manual_trigger, http_request, if
const typeKey = (t) => String(t || '').trim().toLowerCase().replace(/[\s-]+/g, '_');
const isObj = (o) => Boolean(o) && typeof o === 'object' && !Array.isArray(o);
// a table entry by a name the model gave (never one of Object's own, like "constructor")
const own = (table, k) => (Object.prototype.hasOwnProperty.call(table, k) ? table[k] : null);
// names the model gave, shown back in an error: a few, short
const some = (list) => list.slice(0, 5).map((k) => String(k).slice(0, 40)).join(', ');

function checkUrl(u, where) {
  if (typeof u !== 'string' || !u.trim() || u.length > MAX_TEXT || CONTROL.test(u)) return `${where}: url is missing`;
  let p;
  try { p = new URL(u.trim()); } catch (e) { return `${where}: url is not a web address`; }
  if (p.protocol !== 'http:' && p.protocol !== 'https:') return `${where}: url must start with http:// or https://`;
  if (p.username || p.password) return `${where}: no name or password in the url (add a credential in n8n instead)`;
  return '';
}
const checkText = (v, where, max = MAX_TEXT, required = false) => {
  if (v === undefined || v === null || v === '') return required ? `${where} is missing` : '';
  if (typeof v !== 'string') return `${where} must be text`;
  if (v.length > max) return `${where} is longer than ${max} characters`;
  return '';
};

// one step -> its n8n parameters, or { error }
function paramsOf(key, p, where, ctx) {
  const e = (m) => ({ error: `${where}: ${m}` });
  switch (key) {
    case 'manual_trigger': return { parameters: {} };
    case 'schedule_trigger': {
      const every = String(p.every || 'day').toLowerCase().replace(/s$/, '');
      if (every === 'day') {
        const m = TIME_RE.exec(String(p.at || '09:00'));
        if (!m) return e('at must be a time like "08:30"');
        return { parameters: { rule: { interval: [{ field: 'days', daysInterval: 1, triggerAtHour: Number(m[1]), triggerAtMinute: Number(m[2]) }] } } };
      }
      if (every === 'hour') {
        const minute = p.minute === undefined ? 0 : Number(p.minute);
        if (!Number.isInteger(minute) || minute < 0 || minute > 59) return e('minute must be 0 to 59');
        return { parameters: { rule: { interval: [{ field: 'hours', hoursInterval: 1, triggerAtMinute: minute }] } } };
      }
      if (every === 'minute') {
        const n = Number(p.minutes === undefined ? 15 : p.minutes);
        if (!Number.isInteger(n) || n < 1 || n > 59) return e('minutes must be a whole number from 1 to 59');
        return { parameters: { rule: { interval: [{ field: 'minutes', minutesInterval: n }] } } };
      }
      return e('every must be "day", "hour" or "minutes"');
    }
    case 'webhook_trigger': {
      const path = String(p.path || '').trim().replace(/^\/+/, '');
      if (!PATH_RE.test(path) || path.length > 100) return e('path must be letters, digits, - and _ (like "new-order")');
      const method = String(p.method || 'POST').toUpperCase();
      if (!METHODS.includes(method)) return e(`method must be one of ${METHODS.join(', ')}`);
      return { parameters: { httpMethod: method, path, responseMode: ctx.responds ? 'responseNode' : 'onReceived', options: {} } };
    }
    case 'set_fields': {
      if (!isObj(p.fields) || !Object.keys(p.fields).length) return e('fields must be an object like {"status": "new"}');
      const keys = Object.keys(p.fields);
      if (keys.length > MAX_FIELDS) return e(`at most ${MAX_FIELDS} fields`);
      const assignments = [];
      for (let i = 0; i < keys.length; i++) {
        const k = keys[i];
        if (!FIELD_RE.test(k)) return e(`field name "${k.slice(0, 40)}" must be letters, digits and _`);
        const v = p.fields[k];
        const type = typeof v === 'number' ? 'number' : typeof v === 'boolean' ? 'boolean' : 'string';
        if (type === 'number' && !Number.isFinite(v)) return e(`field "${k}" is not a number`);
        if (type === 'string') {
          if (typeof v !== 'string') return e(`field "${k}" must be text, a number or true/false`);
          const bad = checkText(v, `field "${k}"`);
          if (bad) return e(bad);
        }
        assignments.push({ id: `field-${i + 1}`, name: k, value: v, type });
      }
      return { parameters: { mode: 'manual', includeOtherFields: true, assignments: { assignments }, options: {} } };
    }
    case 'http_request': {
      const bad = checkUrl(p.url, where);
      if (bad) return { error: bad };
      const method = String(p.method || 'GET').toUpperCase();
      if (!METHODS.includes(method)) return e(`method must be one of ${METHODS.join(', ')}`);
      const parameters = { method, url: p.url.trim(), options: {} };
      if (p.body !== undefined && p.body !== null && p.body !== '') {
        if (method === 'GET' || method === 'HEAD') return e('a GET or HEAD request has no body');
        if (!isObj(p.body)) return e('body must be a JSON object');
        let json;
        try { json = JSON.stringify(p.body); } catch (x) { return e('body is not JSON'); }
        if (json.length > MAX_TEXT) return e(`body is longer than ${MAX_TEXT} characters`);
        Object.assign(parameters, { sendBody: true, contentType: 'json', specifyBody: 'json', jsonBody: json });
      }
      return { parameters };
    }
    case 'if': {
      if (!FIELD_RE.test(String(p.field || ''))) return e('field must be the name of a field, like "status" or "body.count"');
      const op = own(OPS, String(p.op || 'equals').toLowerCase());
      if (!op) return e(`op must be one of ${Object.keys(OPS).join(', ')}`);
      const condition = { leftValue: `={{ $json.${p.field} }}`, operator: { type: op.type, operation: op.operation } };
      if (op.single) condition.operator.singleValue = true;
      else {
        const v = p.value;
        if (op.type === 'number' ? !Number.isFinite(Number(v)) || v === '' || v === null || typeof v === 'boolean' : (typeof v !== 'string' && typeof v !== 'number') || String(v).length > MAX_TEXT) {
          return e(op.type === 'number' ? 'value must be a number' : 'value must be text');
        }
        condition.rightValue = op.type === 'number' ? Number(v) : String(v);
      }
      return { parameters: { conditions: { options: { caseSensitive: true, leftValue: '', typeValidation: 'loose' }, conditions: [condition], combinator: 'and' }, options: {} } };
    }
    case 'wait': {
      const amount = Number(p.amount);
      if (!Number.isFinite(amount) || amount <= 0 || amount > 10000) return e('amount must be a number above 0');
      const unit = String(p.unit || 'minutes').toLowerCase();
      if (!UNITS.includes(unit)) return e(`unit must be one of ${UNITS.join(', ')}`);
      return { parameters: { resume: 'timeInterval', amount, unit } };
    }
    case 'send_email': {
      if (!EMAIL_RE.test(String(p.to || ''))) return e('to must be one email address');
      if (!EMAIL_RE.test(String(p.from || ''))) return e('from must be one email address (the sender of the mail account in n8n)');
      const bad = checkText(p.subject, `${where}: subject`, 200, true) || checkText(p.text, `${where}: text`, MAX_TEXT, true);
      if (bad) return { error: bad };
      if (CONTROL.test(p.subject)) return e('subject must be one line');
      return { parameters: { fromEmail: p.from, toEmail: p.to, subject: p.subject, emailFormat: 'text', text: p.text, options: {} } };
    }
    case 'respond_to_webhook': {
      const bad = checkText(p.text, `${where}: text`);
      if (bad) return { error: bad };
      return { parameters: p.text ? { respondWith: 'text', responseBody: p.text, options: {} } : { respondWith: 'firstIncomingItem', options: {} } };
    }
    case 'code': {
      const bad = checkText(p.js, `${where}: js`, MAX_CODE, true);
      if (bad) return { error: bad };
      return { parameters: { mode: 'runOnceForAllItems', language: 'javaScript', jsCode: p.js }, warning: true };
    }
    default: return e('unknown type');
  }
}

// { name, template?, fields?, steps? } -> { name, nodes: [{ key, type, version, trigger, name, parameters }], warnings } or { error }
function plan(input) {
  const a = isObj(input) ? input : {};
  let steps = a.steps;
  let name = a.name;
  if (a.template !== undefined && a.template !== null && a.template !== '') {
    if (steps !== undefined && steps !== null && !(Array.isArray(steps) && !steps.length)) return { error: 'give either template or steps, not both' };
    const t = own(TEMPLATES, String(a.template));
    if (!t) return { error: `unknown template; one of: ${Object.keys(TEMPLATES).join(', ')}` };
    const f = isObj(a.fields) ? a.fields : {};
    const extra = Object.keys(f).filter((k) => !t.fields.includes(k));
    if (extra.length) return { error: `template ${a.template} takes the fields ${t.fields.join(', ')}; not: ${some(extra)}` };
    steps = t.steps(f);
    if (!name) name = t.title;
  }
  if (!Array.isArray(steps) || !steps.length) return { error: 'steps is missing: give a template id with its fields, or a list of steps' };
  if (steps.length > MAX_STEPS) return { error: `at most ${MAX_STEPS} steps` };
  name = typeof name === 'string' ? name.trim() : '';
  if (!name) name = 'New workflow';
  if (name.length > 128 || CONTROL.test(name)) return { error: 'name must be one line of at most 128 characters' };

  const keys = steps.map((s) => (isObj(s) ? typeKey(s.type) : ''));
  const responds = keys.includes('respond_to_webhook');
  const nodes = [];
  const used = new Set();
  const warnings = [];
  for (let i = 0; i < steps.length; i++) {
    const s = steps[i];
    const where = `step ${i + 1}`;
    if (!isObj(s)) return { error: `${where} must be an object like {"type":"set_fields","params":{...}}` };
    const unknownKeys = Object.keys(s).filter((k) => !['type', 'name', 'params'].includes(k));
    if (unknownKeys.length) return { error: `${where}: only type, name and params; not ${some(unknownKeys)}` };
    const key = keys[i];
    const def = own(STEP_TYPES, key);
    if (!def) return { error: `${where}: type must be one of ${Object.keys(STEP_TYPES).join(', ')}` };
    if (i === 0 && !def.trigger) return { error: 'step 1 must be a trigger: manual_trigger, schedule_trigger or webhook_trigger' };
    if (i > 0 && def.trigger) return { error: `${where}: only step 1 is a trigger` };
    if (key === 'respond_to_webhook' && keys[0] !== 'webhook_trigger') return { error: `${where}: respond_to_webhook needs webhook_trigger as step 1` };
    const p = s.params === undefined || s.params === null ? {} : s.params;
    if (!isObj(p)) return { error: `${where}: params must be an object` };
    const unknownParams = Object.keys(p).filter((k) => !def.params.includes(k));
    if (unknownParams.length) return { error: `${where} (${key}) takes ${def.params.length ? def.params.join(', ') : 'no params'}; not ${some(unknownParams)}` };
    let nodeName = s.name === undefined || s.name === null || s.name === '' ? def.label : s.name;
    if (typeof nodeName !== 'string' || CONTROL.test(nodeName) || !nodeName.trim() || nodeName.length > 64) return { error: `${where}: name must be one line of at most 64 characters` };
    nodeName = nodeName.trim();
    if (s.name === undefined || s.name === null || s.name === '') {
      for (let k = 2; used.has(nodeName.toLowerCase()); k++) nodeName = `${def.label} ${k}`;
    } else if (used.has(nodeName.toLowerCase())) {
      return { error: `${where}: the name "${nodeName}" is used twice` };
    }
    used.add(nodeName.toLowerCase());
    const r = paramsOf(key, p, where, { responds });
    if (r.error) return { error: r.error };
    if (r.warning) warnings.push(`"${nodeName}" is a Code step: its JavaScript runs inside n8n. Check it in n8n before you switch the workflow on.`);
    nodes.push({ key, type: def.type, version: def.version, trigger: Boolean(def.trigger), name: nodeName, parameters: r.parameters });
  }
  return { name, nodes, warnings };
}

// the plan -> n8n Workflow SDK code. Every value of the model goes through JSON.stringify.
function toCode(p) {
  const v = (i) => `s${i + 1}`;
  const lines = p.nodes.map((n, i) => {
    const fn = n.trigger ? 'trigger' : n.key === 'if' ? 'ifElse' : 'node';
    const type = fn === 'ifElse' ? '' : `type: ${JSON.stringify(n.type)}, `;
    return `const ${v(i)} = ${fn}({ ${type}version: ${n.version}, config: { name: ${JSON.stringify(n.name)}, parameters: ${JSON.stringify(n.parameters)} } });`;
  });
  const last = p.nodes.length - 1;
  // from step i to the end, nested: an IF passes to the next step on its true branch
  const nested = (i) => (i === last ? v(i) : p.nodes[i].key === 'if' ? `${v(i)}.onTrue(${nested(i + 1)})` : `${v(i)}.to(${nested(i + 1)})`);
  let chain = `export default workflow("starkllm-simple", ${JSON.stringify(p.name)})\n  .add(${v(0)})`;
  for (let i = 1; i <= last; i++) {
    if (p.nodes[i].key === 'if' && i < last) { chain += `\n  .to(${nested(i)})`; break; }
    chain += `\n  .to(${v(i)})`;
  }
  return `${lines.join('\n')}\n\n${chain};\n`;
}

// the whole way: input -> { code, name, nodes, warnings } or { error }
function build(input) {
  const p = plan(input);
  if (p.error) return p;
  return { ...p, code: toCode(p) };
}

// ── what the model reads ──
const DESCRIPTION = 'Create a new n8n workflow WITHOUT code. Use this first: pick a template id with its fields, or give up to 20 steps in order (step 1 is the trigger). Each step runs after the one before; an "if" step goes on to the next step only when its condition is true. It is created switched off; StarkLLM reads it back.';
const PARAMETERS = {
  type: 'object',
  properties: {
    name: { type: 'string', description: 'Name of the workflow' },
    template: { type: 'string', enum: Object.keys(TEMPLATES), description: Object.entries(TEMPLATES).map(([id, t]) => `${id}: ${t.about} (fields: ${t.fields.join(', ')})`).join('; ') },
    fields: { type: 'object', description: 'The fields of the template, e.g. {"time":"08:30","url":"https://…"}' },
    steps: {
      type: 'array', maxItems: MAX_STEPS, description: 'Instead of a template: the steps in order',
      items: {
        type: 'object', required: ['type'],
        properties: {
          type: { type: 'string', enum: Object.keys(STEP_TYPES) },
          name: { type: 'string', description: 'Name of the node (optional)' },
          params: { type: 'object', description: 'schedule_trigger {every:"day"|"hour"|"minutes", at:"HH:MM", minutes:N}; webhook_trigger {path, method}; set_fields {fields:{name:value}}; http_request {url, method, body}; if {field, op:equals|not_equals|contains|greater|less|is_empty|is_not_empty, value}; wait {amount, unit:seconds|minutes|hours|days}; send_email {to, from, subject, text}; respond_to_webhook {text}; code {js} (advanced, last resort)' },
        },
      },
    },
    description: { type: 'string' },
  },
};

// for a local model of about 14B or less (Ollama's tag, e.g. "qwen3:14b"): the code tools say plainly that they are not
// for it. billions: the size in billions, or null when unknown (then both are described, the simple tool first).
const SMALL_AT_MOST = 15; // qwen3:14b is 14.8B
const isSmall = (billions) => billions != null && billions < SMALL_AT_MOST;
const CODE_TOOLS = ['create_workflow', 'workflow_sdk_reference', 'validate_workflow'];
function steer(tools, billions) {
  const small = isSmall(billions);
  return tools.map((t) => {
    if (!CODE_TOOLS.includes(t.name)) return t;
    const note = small ? 'NOT for your model: use create_workflow_simple instead. ' : 'Advanced, for large models; for simple workflows use create_workflow_simple. ';
    return { ...t, description: `${note}${t.description}` };
  });
}

module.exports = { STEP_TYPES, TEMPLATES, OPS, MAX_STEPS, DESCRIPTION, PARAMETERS, plan, toCode, build, steer, isSmall, typeKey };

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

const { cronSchedule } = require('./n8n-schedule');
const feeds = require('./n8n-news');
const values = require('./n8n-values');
const { placeholderIn, placeholderError } = require('./n8n-madeup');

const MAX_STEPS = 20;
const MAX_TEXT = 2000;
const MAX_CODE = 5000;
const MAX_FIELDS = 20;

// the steps a model may use: n8n's node type, its version (as in n8n's SDK reference), the parameters allowed
const STEP_TYPES = {
  manual_trigger: { type: 'n8n-nodes-base.manualTrigger', version: 1, trigger: true, label: 'Start', params: [] },
  schedule_trigger: { type: 'n8n-nodes-base.scheduleTrigger', version: 1.3, trigger: true, label: 'Schedule', params: ['every', 'at', 'minutes', 'minute', 'hours', 'days'] },
  webhook_trigger: { type: 'n8n-nodes-base.webhook', version: 2.1, trigger: true, label: 'Webhook', params: ['path', 'method'] },
  set_fields: { type: 'n8n-nodes-base.set', version: 3.4, label: 'Set fields', params: ['fields'] },
  http_request: { type: 'n8n-nodes-base.httpRequest', version: 4.3, label: 'HTTP Request', params: ['url', 'method', 'body'] },
  if: { type: 'n8n-nodes-base.if', version: 2.2, label: 'If', params: ['field', 'op', 'value'] },
  wait: { type: 'n8n-nodes-base.wait', version: 1.1, label: 'Wait', params: ['amount', 'unit'] },
  send_email: { type: 'n8n-nodes-base.emailSend', version: 2.1, label: 'Send email', params: ['to', 'from', 'subject', 'text'] },
  respond_to_webhook: { type: 'n8n-nodes-base.respondToWebhook', version: 1.1, label: 'Respond', params: ['text'] },
  code: { type: 'n8n-nodes-base.code', version: 2, label: 'Code', params: ['js'] },
  rss_read: { type: 'n8n-nodes-base.rssFeedRead', version: 1.1, label: 'Read RSS feed', params: ['url'] },
  // all items -> one item with lists of these fields (an RSS feed gives one item per article: one mail, not twenty)
  combine_items: { type: 'n8n-nodes-base.aggregate', version: 1, label: 'Combine', params: ['fields'] },
  // n8n writes files from binary data: StarkLLM puts "Set fields" (the text) and "Convert to File" before it
  write_file: { type: 'n8n-nodes-base.readWriteFile', version: 1, label: 'Write file', params: ['path', 'text', 'append'] },
};
const CONVERT_TO_FILE = { type: 'n8n-nodes-base.convertToFile', version: 1.1 };
const FILE_PATH_RE = /^(?!.*(^|[\\/])\.\.([\\/]|$))[^\u0000-\u001f\u007f<>|"?*]{1,255}$/;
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
// the headlines of a combined RSS feed (combine_items: lists title and link) as text, in an n8n expression
const NEWS_LIST = "$json.title.slice(0, 20).map((t, i) => '- ' + t + '\\n  ' + $json.link[i]).join('\\n')";
// a template's time -> its schedule step: "08:00" every day; a cron a model sent instead ("0 */6 * * *") as it says
const SCHED_NAMES = { day: 'Every day', hour: 'Every hour', hours: 'Every few hours', minutes: 'Every few minutes', minute: 'Every minute' };
const sched = (time) => { const c = cronSchedule(time); const params = c || { every: 'day', at: time }; return { type: 'schedule_trigger', name: SCHED_NAMES[params.every], params }; };
const RSS_STEPS = (f) => [sched(f.time), { type: 'rss_read', name: 'Read the feed', params: { url: f.url } }, { type: 'combine_items', name: 'All headlines', params: { fields: ['title', 'link'] } }];

// required: the fields without a default; example: a whole correct call the model can copy
const TEMPLATES = {
  daily_call_url: {
    title: 'Daily URL call', about: 'every day at HH:MM call a URL', fields: ['time', 'url', 'method'], required: ['time', 'url'],
    example: { template: 'daily_call_url', fields: { time: '08:00', url: 'https://example.org/feed' } },
    steps: (f) => [sched(f.time), { type: 'http_request', name: 'Call URL', params: { url: f.url, method: f.method || 'GET' } }],
  },
  every_minutes_call_url: {
    title: 'URL call every few minutes', about: 'every N minutes call a URL', fields: ['minutes', 'url', 'method'], required: ['minutes', 'url'],
    example: { template: 'every_minutes_call_url', fields: { minutes: 15, url: 'https://example.org/status' } },
    steps: (f) => [{ type: 'schedule_trigger', name: 'Every few minutes', params: { every: 'minutes', minutes: f.minutes } }, { type: 'http_request', name: 'Call URL', params: { url: f.url, method: f.method || 'GET' } }],
  },
  webhook_set_respond: {
    title: 'Webhook with an answer', about: 'a webhook sets fields and answers', fields: ['path', 'fields'], required: ['path'],
    example: { template: 'webhook_set_respond', fields: { path: 'new-order', fields: { received: true } } },
    steps: (f) => [{ type: 'webhook_trigger', name: 'Webhook', params: { path: f.path, method: 'POST' } }, { type: 'set_fields', name: 'Set fields', params: { fields: f.fields || { received: true } } }, { type: 'respond_to_webhook', name: 'Respond', params: {} }],
  },
  manual_http_if: {
    title: 'Call a URL and check the answer', about: 'by hand: call a URL, then check a field of the answer', fields: ['url', 'method', 'field', 'op', 'value'], required: ['url', 'field'],
    example: { template: 'manual_http_if', fields: { url: 'https://example.org/api', field: 'status', op: 'equals', value: 'ok' } },
    steps: (f) => [{ type: 'manual_trigger', name: 'Start', params: {} }, { type: 'http_request', name: 'Call URL', params: { url: f.url, method: f.method || 'GET' } }, { type: 'if', name: 'Check answer', params: { field: f.field, op: f.op || 'is_not_empty', value: f.value } }],
  },
  // news as text (demo 17 Dec 2026, "als Text zeigen"): the last step's output, shown by run_workflow/show_workflow_result
  schedule_rss_text: {
    title: 'News of the day as text', about: 'every day at HH:MM read an RSS feed and keep its headlines as text for the chat (no mail, no file)', fields: ['time', 'url'], required: ['time', 'url'],
    example: { template: 'schedule_rss_text', fields: { time: '07:00', url: 'Tagesschau' } },
    steps: (f) => [...RSS_STEPS(f), { type: 'set_fields', name: 'Headlines as text', params: { fields: { headlines: `={{ ${NEWS_LIST} }}` } } }],
  },
  schedule_rss_email: {
    title: 'News of the day by mail', about: 'every day at HH:MM mail the headlines of an RSS feed', fields: ['time', 'url', 'to', 'from', 'subject'], required: ['time', 'url', 'to'],
    example: { template: 'schedule_rss_email', fields: { time: '08:00', url: 'https://example.org/rss.xml', to: 'me@example.org' } },
    steps: (f) => [...RSS_STEPS(f), { type: 'send_email', name: 'Mail the news', params: { to: f.to, from: f.from || f.to, subject: f.subject || 'News of the day', text: `={{ ${NEWS_LIST} }}` } }],
  },
  schedule_rss_file: {
    title: 'News of the day to a file', about: 'every day at HH:MM add the headlines of an RSS feed to a file', fields: ['time', 'url', 'path', 'append'], required: ['time', 'url', 'path'],
    example: { template: 'schedule_rss_file', fields: { time: '08:00', url: 'https://example.org/rss.xml', path: '/home/node/.n8n-files/news.txt' } },
    steps: (f) => [...RSS_STEPS(f), { type: 'write_file', name: 'Write the news', params: { path: f.path, append: f.append === undefined ? true : f.append, text: `={{ '\\n# ' + $now.toFormat('yyyy-MM-dd') + '\\n' + ${NEWS_LIST} + '\\n' }}` } }],
  },
  schedule_http_file: {
    title: 'A web address to a file', about: 'every day at HH:MM fetch a URL and add the answer to a file', fields: ['time', 'url', 'path', 'append'], required: ['time', 'url', 'path'],
    example: { template: 'schedule_http_file', fields: { time: '08:00', url: 'https://example.org/data.json', path: '/home/node/.n8n-files/data.txt' } },
    steps: (f) => [sched(f.time), { type: 'http_request', name: 'Fetch URL', params: { url: f.url, method: 'GET' } },
      { type: 'write_file', name: 'Write the answer', params: { path: f.path, append: f.append === undefined ? true : f.append, text: "={{ '\\n# ' + $now.toFormat('yyyy-MM-dd HH:mm') + '\\n' + (typeof $json.data === 'string' ? $json.data : JSON.stringify($json)) + '\\n' }}" } }],
  },
  manual_set: {
    title: 'Set fields', about: 'by hand: set some fields', fields: ['fields'], required: [],
    example: { template: 'manual_set', fields: { fields: { status: 'new' } } },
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

// ── forgiving input (Topol night test, 16 Dec 2026: qwen3:14b often sent the right intent in the wrong shape) ──
// Only mistakes with one clear meaning are fixed here; everything is still checked by plan() afterwards.
const STEP_ALIASES = {
  manual: 'manual_trigger', start: 'manual_trigger', manual_start: 'manual_trigger', trigger_manual: 'manual_trigger',
  schedule: 'schedule_trigger', cron: 'schedule_trigger', timer: 'schedule_trigger', schedule_trigger_node: 'schedule_trigger',
  webhook: 'webhook_trigger', set: 'set_fields', set_field: 'set_fields', http: 'http_request', http_call: 'http_request', request: 'http_request',
  email: 'send_email', send_mail: 'send_email', email_send: 'send_email', smtp: 'send_email', respond: 'respond_to_webhook',
  respond_webhook: 'respond_to_webhook', delay: 'wait', javascript: 'code',
  rss: 'rss_read', rss_feed: 'rss_read', rss_feed_read: 'rss_read', read_rss: 'rss_read', feed: 'rss_read', aggregate: 'combine_items', combine: 'combine_items',
  file: 'write_file', save_file: 'write_file', write_to_file: 'write_file', file_write: 'write_file',
};
// n8n's own type names ("n8n-nodes-base.httpRequest") -> our step
for (const [k, d] of Object.entries(STEP_TYPES)) STEP_ALIASES[typeKey(d.type)] = k;
const STEP_KEY_ALIASES = { parameters: 'params', config: 'params', args: 'params', arguments: 'params', settings: 'params', node: 'type', kind: 'type', step: 'type', action: 'type', label: 'name', title: 'name' };
// per step type: another name for a param -> the param
const PARAM_ALIASES = {
  schedule_trigger: { time: 'at', interval: 'minutes' },
  webhook_trigger: { webhook_path: 'path', http_method: 'method', httpMethod: 'method', endpoint: 'path', route: 'path' },
  set_fields: { values: 'fields', data: 'fields' },
  http_request: { link: 'url', endpoint: 'url', address: 'url', http_method: 'method', json: 'body', payload: 'body', data: 'body' },
  if: { condition_field: 'field', key: 'field', operator: 'op', operation: 'op', condition: 'op', expected: 'value', compare: 'value' },
  wait: { duration: 'amount', units: 'unit' },
  send_email: { recipient: 'to', to_email: 'to', email: 'to', sender: 'from', from_email: 'from', title: 'subject', body: 'text', message: 'text', content: 'text' },
  respond_to_webhook: { body: 'text', message: 'text', response: 'text', responseBody: 'text', response_body: 'text', responseText: 'text' },
  code: { code: 'js', javascript: 'js', jsCode: 'js' },
  rss_read: { feed: 'url', feed_url: 'url', link: 'url', source: 'url' },
  combine_items: { field: 'fields', fields_to_combine: 'fields' },
  write_file: { file: 'path', filename: 'path', file_name: 'path', file_path: 'path', content: 'text', data: 'text' },
};
// the fields of a template under another name -> the field
const FIELD_ALIASES = { schedule: 'time', run_at: 'time', daily_at: 'time', trigger_time: 'time', start_time: 'time', time_of_day: 'time', source: 'url', news_source: 'url', feed_name: 'url', site: 'url', at: 'time', link: 'url', feed: 'url', feed_url: 'url', rss: 'url', rss_url: 'url', endpoint: 'url', address: 'url', interval: 'minutes', every_minutes: 'minutes', webhook_path: 'path', condition_field: 'field', operator: 'op', http_method: 'method', recipient: 'to', email: 'to', to_email: 'to', file: 'path', filename: 'path', file_name: 'path', file_path: 'path' };
const OP_ALIASES = { '==': 'equals', '=': 'equals', eq: 'equals', equal: 'equals', is: 'equals', '!=': 'not_equals', ne: 'not_equals', not_equal: 'not_equals', includes: 'contains', '>': 'greater', gt: 'greater', greater_than: 'greater', '<': 'less', lt: 'less', less_than: 'less', exists: 'is_not_empty', not_empty: 'is_not_empty', empty: 'is_empty' };
const EVERY_ALIASES = { daily: 'day', every_day: 'day', hourly: 'hour', every_hour: 'hour', every_hours: 'hours', hour_s: 'hours', minutely: 'minute', every_minute: 'minute', min: 'minute', mins: 'minutes' };
// services that need the user's own account: never a step here, and never swapped for another service
const SERVICES = ['gmail', 'google', 'telegram', 'slack', 'discord', 'whatsapp', 'sendgrid', 'mailgun', 'outlook', 'microsoft', 'teams', 'notion', 'sheets', 'airtable', 'trello', 'twitter', 'mailchimp', 'twilio', 'dropbox', 'signal', 'openai'];
const serviceIn = (s) => SERVICES.find((x) => String(s || '').toLowerCase().includes(x)) || '';
const NUM_RE = /^\s*\d+(\.\d+)?\s*$/;

const parseMaybe = (v) => {
  if (typeof v !== 'string' || !/^\s*[[{]/.test(v)) return v;
  try { return JSON.parse(v); } catch { return v; }
};
const stepKey = (t) => {
  const k = typeKey(t);
  return own(STEP_TYPES, k) ? k : own(STEP_ALIASES, k) || k;
};
// "8", "8.00", "8 Uhr", "08:00:00" -> "8:00" etc.; anything else stays as it was (and is refused later)
const normTime = values.normTime; // "7:00 AM", "at 7", "every morning at 7" too (n8n-values.js)
const toNum = (v) => (typeof v === 'string' && NUM_RE.test(v) ? Number(v) : v);
const rename = (obj, aliases, allowed) => {
  const out = { ...obj };
  for (const [from, to] of Object.entries(aliases)) {
    if (from in out && !(to in out) && (!allowed || allowed.includes(to)) && !(allowed && allowed.includes(from))) { out[to] = out[from]; delete out[from]; }
  }
  return out;
};

function normStep(s) {
  if (typeof s === 'string') return { type: stepKey(s) };
  if (!isObj(s)) return s;
  let st = rename(s, STEP_KEY_ALIASES, ['type', 'name', 'params']);
  if (typeof st.type !== 'string') return st;
  st.type = stepKey(st.type);
  const def = own(STEP_TYPES, st.type);
  if (!def) return st;
  let p = parseMaybe(st.params);
  if (p === undefined || p === null) p = {};
  if (!isObj(p)) return st;
  // params written next to type ({"type":"http_request","url":"…"}) go into params
  for (const k of Object.keys(st)) {
    if (['type', 'name', 'params'].includes(k)) continue;
    const to = def.params.includes(k) ? k : (PARAM_ALIASES[st.type] || {})[k];
    if (to && def.params.includes(to) && !(to in p)) { p = { ...p, [to]: st[k] }; st = { ...st }; delete st[k]; }
  }
  p = rename(p, PARAM_ALIASES[st.type] || {}, def.params);
  if (st.type === 'schedule_trigger') {
    p = values.normDays(p); // S03 (18 Dec 2026): a "days" field on a daily schedule
    // a cron expression instead of every/at (S04: "0 */6 * * *"): read when it is a plain schedule
    for (const k of ['cron', 'expression', 'cronExpression', 'every', 'at']) {
      const c = cronSchedule(p[k]);
      if (c) { p = { ...c, ...(p.days === undefined ? {} : { days: p.days }) }; break; }
      // one it cannot read (weekdays, a list) is said as such, not as an unknown param
      if (['cron', 'expression', 'cronExpression'].includes(k) && typeof p[k] === 'string') { const { [k]: v, ...rest } = p; p = { ...rest, every: v }; break; }
    }
    if (typeof p.every === 'string') {
      // "6 hours", "every 6 hours" -> every + hours
      const hm = /^(?:every\s+)?(\d{1,2})\s*(hours?|hrs?|h)$/i.exec(p.every.trim());
      if (hm && p.hours === undefined) p = { ...p, every: 'hours', hours: Number(hm[1]) };
      // "5 minutes", "1 minute", "every 10 min" -> every + minutes
      const m = /^(?:every\s+)?(\d{1,3})\s*(minutes?|mins?|m)$/i.exec(p.every.trim());
      if (m && p.minutes === undefined) p = { ...p, every: 'minutes', minutes: Number(m[1]) };
      else { const e = typeKey(p.every); p.every = own(EVERY_ALIASES, e) || e; }
    }
    if ('at' in p) p.at = normTime(p.at);
    for (const k of ['minutes', 'minute', 'hours']) if (k in p) p[k] = toNum(p[k]);
    // 120 minutes is every 2 hours (n8n takes 1 to 59 minutes)
    if (p.every === 'minutes' && Number.isInteger(p.minutes) && p.minutes >= 60 && p.minutes % 60 === 0 && p.minutes <= 23 * 60) p = { every: p.minutes === 60 ? 'hour' : 'hours', ...(p.minutes === 60 ? {} : { hours: p.minutes / 60 }), minute: 0, ...(p.days === undefined ? {} : { days: p.days }) };
  }
  if (st.type === 'wait' && 'amount' in p) p.amount = toNum(p.amount);
  if (st.type === 'wait' && typeof p.unit === 'string' && UNITS.includes(`${p.unit.toLowerCase()}s`)) p.unit = `${p.unit.toLowerCase()}s`;
  if (st.type === 'if' && typeof p.op === 'string') { const o = p.op.trim().toLowerCase(); p.op = own(OP_ALIASES, o) || typeKey(o); }
  if (st.type === 'set_fields') p.fields = parseMaybe(p.fields);
  if (st.type === 'combine_items' && typeof p.fields === 'string') p.fields = p.fields.split(',').map((x) => x.trim()).filter(Boolean);
  if (st.type === 'write_file' && typeof p.append === 'string' && /^(true|false)$/i.test(p.append.trim())) p.append = p.append.trim().toLowerCase() === 'true';
  if (st.type === 'http_request') p.body = parseMaybe(p.body);
  if ((st.type === 'rss_read' || st.type === 'http_request') && typeof p.url === 'string') p.url = feeds.feedFor(p.url) || values.normUrl(p.url);
  if (p.body === undefined) delete p.body;
  return { ...st, params: p };
}

// the arguments of create_workflow_simple as a model sent them -> the shape plan() reads. Idempotent.
function normalize(input) {
  let a = parseMaybe(input);
  if (!isObj(a)) return a;
  a = rename(a, { template_id: 'template', templateId: 'template', template_name: 'template', workflow_name: 'name', title: 'name', nodes: 'steps' }, null);
  if (isObj(a.template)) { // {"template":{"id":"…","fields":{…}}}
    const t = a.template;
    a = { ...a, template: t.id || t.name || t.template };
    if (a.fields === undefined && isObj(t.fields)) a.fields = t.fields;
  }
  if (a.template === null || a.template === '') { a = { ...a }; delete a.template; }
  if (typeof a.template === 'string') a.template = typeKey(a.template);
  if (a.template !== undefined && a.fields === undefined) {
    for (const k of ['params', 'parameters', 'values', 'template_fields']) if (isObj(a[k])) { a = { ...a, fields: a[k] }; delete a[k]; break; }
  }
  if ('fields' in a) {
    a.fields = parseMaybe(a.fields);
    const t = typeof a.template === 'string' ? own(TEMPLATES, a.template) : null;
    if (t && isObj(a.fields)) {
      let f = rename(a.fields, FIELD_ALIASES, t.fields);
      if ('time' in f) f = { ...f, time: normTime(f.time) };
      if (typeof f.url === 'string') f = { ...f, url: feeds.feedFor(f.url) || values.normUrl(f.url) }; // "Tagesschau" -> its feed; "httpbin.org/get" -> https://
      if ('minutes' in f) f = { ...f, minutes: toNum(f.minutes) };
      if (typeof f.op === 'string') { const o = f.op.trim().toLowerCase(); f = { ...f, op: own(OP_ALIASES, o) || typeKey(o) }; }
      if ('fields' in f) f = { ...f, fields: parseMaybe(f.fields) };
      if (typeof f.append === 'string' && /^(true|false)$/i.test(f.append.trim())) f = { ...f, append: f.append.trim().toLowerCase() === 'true' };
      a.fields = f;
    }
    if (a.fields === null || (isObj(a.fields) && !Object.keys(a.fields).length && a.template === undefined)) delete a.fields;
  }
  let steps = parseMaybe(a.steps);
  if (steps === null || steps === '' || (Array.isArray(steps) && !steps.length)) steps = undefined;
  else if (isObj(steps)) steps = Array.isArray(steps.steps) ? steps.steps : [steps]; // one step, or {"steps":[…]} once more
  if (Array.isArray(steps)) steps = steps.map(normStep);
  a = { ...a };
  if (steps === undefined) delete a.steps; else a.steps = steps;
  if (a.description !== undefined && typeof a.description !== 'string') delete a.description;
  return a;
}

// ── errors the model can act on: what is wrong, then a call to copy ──
const STEP_EXAMPLES = {
  manual_trigger: { type: 'manual_trigger' },
  schedule_trigger: { type: 'schedule_trigger', params: { every: 'day', at: '08:00' } },
  webhook_trigger: { type: 'webhook_trigger', params: { path: 'new-order' } },
  set_fields: { type: 'set_fields', params: { fields: { status: 'new' } } },
  http_request: { type: 'http_request', params: { url: 'https://example.org/feed', method: 'GET' } },
  if: { type: 'if', params: { field: 'status', op: 'equals', value: 'ok' } },
  wait: { type: 'wait', params: { amount: 5, unit: 'minutes' } },
  send_email: { type: 'send_email', params: { to: 'me@example.org', from: 'bot@example.org', subject: 'News', text: 'Hello' } },
  respond_to_webhook: { type: 'respond_to_webhook', params: { text: 'ok' } },
  code: { type: 'code', params: { js: 'return items;' } },
  rss_read: { type: 'rss_read', params: { url: 'https://example.org/rss.xml' } },
  combine_items: { type: 'combine_items', params: { fields: ['title', 'link'] } },
  write_file: { type: 'write_file', params: { path: '/home/node/.n8n-files/news.txt', text: 'Hello', append: true } },
};
const STEPS_EXAMPLE = { steps: [STEP_EXAMPLES.schedule_trigger, STEP_EXAMPLES.http_request] };
const ex = (o) => ` Send for example: ${JSON.stringify(o)}`;
function serviceError(svc) {
  const S = svc.charAt(0).toUpperCase() + svc.slice(1);
  return `${S} needs the user's own ${S} account and is not a step of create_workflow_simple. Do NOT replace it with another service. `
    + `Tell the user, and ask: StarkLLM can build the other steps now; then in n8n they add the ${S} node and connect their account (n8n › Credentials › Create credential › ${S}).`;
}
// a template that fits the given fields better than the chosen one (all its required fields given, nothing extra), or null.
// url: an address that is not a feed (no rss, atom, feed or xml in it) prefers the templates that fetch any address
// (DE S02, 16 Dec 2026: "the weather from <url> into a file" got an RSS template)
const FEED_RE = /rss|atom|feed|\.xml\b/i;
const RSS_IDS = ['schedule_rss_email', 'schedule_rss_file'];
function closerTemplate(id, keys, url) {
  const chosen = own(TEMPLATES, id);
  if (chosen && keys.every((k) => chosen.fields.includes(k))) return null; // only fields of the chosen one: it is missing some, not wrong
  const fits = Object.entries(TEMPLATES).filter(([other, t]) => other !== id && keys.length && keys.every((k) => t.fields.includes(k)) && t.required.every((k) => keys.includes(k))).map(([other]) => other);
  if (fits.length) return (typeof url === 'string' && url && !FEED_RE.test(url) && fits.find((x) => !RSS_IDS.includes(x))) || fits[0];
  // else the one that takes most of the given fields that the chosen one does not take
  const t0 = own(TEMPLATES, id);
  const foreign = keys.filter((k) => !t0 || !t0.fields.includes(k));
  let best = null;
  let most = 0;
  for (const [other, t] of Object.entries(TEMPLATES)) {
    const n = foreign.filter((k) => t.fields.includes(k)).length;
    if (other !== id && n > most) { best = other; most = n; }
  }
  return best;
}

// a mail or chat service called with http_request (Topol, 16 Dec 2026: "mail me" became an HTTP call to
// gmail.googleapis.com, which can never work without the user's account): refused, the model is told what works
const MESSAGING_HOSTS = /(?:^|\.)(?:mail\.google\.com|gmail\.googleapis\.com|api\.telegram\.org|slack\.com|hooks\.slack\.com|discord(?:app)?\.com|graph\.microsoft\.com|outlook\.(?:office|office365|live)\.com|api\.sendgrid\.com|api\.mailgun\.net|api\.twilio\.com|graph\.facebook\.com|api\.whatsapp\.com)$|^smtp\.|\.smtp\.|^mail\.|^imap\./i;
function messagingHost(u) {
  try { const h = new URL(String(u).trim()).hostname.toLowerCase(); return MESSAGING_HOSTS.test(h) ? h : ''; } catch { return ''; }
}
const sendingText = (host) => `${host} is a mail or chat service; http_request cannot send with it. Sending mail or Telegram messages needs the user's own account in n8n: ask the user. `
  + 'For mail use a send_email step (their SMTP account in n8n); for Telegram build the other steps and the user adds n8n\'s Telegram node with their bot. Never call such a service with http_request';

function checkUrl(u, where) {
  if (typeof u !== 'string' || !u.trim() || u.length > MAX_TEXT || CONTROL.test(u)) return `${where}: url is missing`;
  let p;
  try { p = new URL(u.trim()); } catch { return `${where}: url is not a web address`; }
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
      // weekdays next to "every N hours": refused, never left out without a word
      if (p.days !== undefined && every !== 'day') return e('days goes only with every:"day"; the simple schedule has no weekdays: leave days out');
      if (every === 'day') {
        const m = TIME_RE.exec(String(p.at || '09:00'));
        if (!m) return e('at must be a time like "08:30" (or a plain cron like "30 8 * * *")');
        const days = p.days === undefined ? 1 : p.days;
        if (!Number.isInteger(days) || days < 1 || days > 31) return e('days is the number of days between runs (1 to 31); the simple schedule has no weekdays: leave days out for every day');
        return { parameters: { rule: { interval: [{ field: 'days', daysInterval: days, triggerAtHour: Number(m[1]), triggerAtMinute: Number(m[2]) }] } } };
      }
      if (every === 'hours' || (every === 'hour' && p.hours !== undefined)) {
        const n = Number(p.hours === undefined ? 1 : p.hours);
        const minute = p.minute === undefined ? 0 : Number(p.minute);
        if (!Number.isInteger(n) || n < 1 || n > 23) return e('hours must be a whole number from 1 to 23 (every N hours; for once a day use every:"day" with at)');
        if (!Number.isInteger(minute) || minute < 0 || minute > 59) return e('minute must be 0 to 59');
        return { parameters: { rule: { interval: [{ field: 'hours', hoursInterval: n, triggerAtMinute: minute }] } } };
      }
      if (every === 'hour') {
        const minute = p.minute === undefined ? 0 : Number(p.minute);
        if (!Number.isInteger(minute) || minute < 0 || minute > 59) return e('minute must be 0 to 59');
        return { parameters: { rule: { interval: [{ field: 'hours', hoursInterval: 1, triggerAtMinute: minute }] } } };
      }
      if (every === 'minute') {
        // never a silent default (Topol, 16 Dec 2026: "every minute" became every 15 minutes): "minute" alone is 1;
        // "minutes" without a number is asked for
        const raw = String(p.every || '').toLowerCase();
        if (p.minutes === undefined && raw !== 'minute') return e('minutes is missing: how many minutes between runs (1 to 59)? Ask the user if they did not say');
        const n = Number(p.minutes === undefined ? 1 : p.minutes);
        if (!Number.isInteger(n) || n < 1 || n > 59) return e('minutes must be a whole number from 1 to 59 (n8n runs at most every minute; for every hour use every:"hour", for every N hours every:"hours" with hours:N)');
        return { parameters: { rule: { interval: [{ field: 'minutes', minutesInterval: n }] } } };
      }
      return e('every must be "day", "hour", "hours" (with hours:N) or "minutes" (with minutes:N); a cron expression is read only as a plain daily, hourly or minute schedule (no weekdays)');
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
      const sender = messagingHost(p.url) || (!values.userWrote(p.url, asking) && feeds.asksMail(asking) ? values.mailishUrl(p.url) : '');
      if (sender) return e(sendingText(sender));
      const method = String(p.method || 'GET').toUpperCase();
      if (!METHODS.includes(method)) return e(`method must be one of ${METHODS.join(', ')}`);
      const parameters = { method, url: p.url.trim(), options: {} };
      if (p.body !== undefined && p.body !== null && p.body !== '') {
        if (method === 'GET' || method === 'HEAD') return e('a GET or HEAD request has no body');
        if (!isObj(p.body)) return e('body must be a JSON object');
        let json;
        try { json = JSON.stringify(p.body); } catch { return e('body is not JSON'); }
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
    case 'rss_read': {
      const bad = checkUrl(p.url, where);
      if (bad) return { error: bad };
      return { parameters: { url: p.url.trim(), options: {} } };
    }
    case 'combine_items': {
      const fields = p.fields === undefined || p.fields === null ? ['title', 'link'] : p.fields;
      if (!Array.isArray(fields) || !fields.length || fields.length > MAX_FIELDS || !fields.every((x) => typeof x === 'string' && FIELD_RE.test(x))) return e('fields must be a list of field names, like ["title", "link"]');
      return { parameters: { aggregate: 'aggregateIndividualFields', fieldsToAggregate: { fieldToAggregate: fields.map((x) => ({ fieldToAggregate: x, renameField: false })) }, options: {} } };
    }
    case 'write_file': {
      const path = typeof p.path === 'string' ? p.path.trim() : '';
      if (!FILE_PATH_RE.test(path) || /^[={]/.test(path)) return e('path must be a file path on the n8n machine, like "/home/node/.n8n-files/news.txt" (no "..")');
      const bad = checkText(p.text, `${where}: text`);
      if (bad) return { error: bad };
      if (p.append !== undefined && typeof p.append !== 'boolean') return e('append must be true or false');
      const fileName = path.split(/[\\/]/).pop();
      // the text (or, without text, all items as JSON) -> a file in the binary property "data" -> written
      const pre = p.text
        ? [{ key: 'set_fields', type: STEP_TYPES.set_fields.type, version: STEP_TYPES.set_fields.version, suffix: 'text', parameters: { mode: 'manual', includeOtherFields: false, assignments: { assignments: [{ id: 'field-1', name: 'fileText', value: p.text, type: 'string' }] }, options: {} } },
          { key: 'convert_to_file', ...CONVERT_TO_FILE, suffix: 'file', parameters: { operation: 'toText', sourceProperty: 'fileText', binaryPropertyName: 'data', options: { fileName } } }]
        : [{ key: 'convert_to_file', ...CONVERT_TO_FILE, suffix: 'file', parameters: { operation: 'toJson', mode: 'once', binaryPropertyName: 'data', options: { fileName } } }];
      return { parameters: { operation: 'write', fileName: path, dataPropertyName: 'data', options: p.append ? { append: true } : {} }, pre, path };
    }
    default: return e('unknown type');
  }
}

// { name, template?, fields?, steps? } -> { name, nodes: [{ key, type, version, trigger, name, parameters }], warnings } or { error }
const TEMPLATE_KEYS = Object.fromEntries(Object.entries(TEMPLATES).map(([id, t]) => [id, t.steps({}).map((s) => s.type)]));

// the steps of a template as a call to copy, with the fields the model gave (the example's for the rest): a template
// that does not fit is never the end (Topol, 16 Dec 2026: models gave up after a failed template)
// (S04/S05, 16 Dec 2026: after a refused template the model described a plan or sent broken JSON): the call is
// whole and valid JSON, so it can be sent as it is; only a "<…>" value waits for the user's answer
function stepsOf(t, given, name) {
  const f = { ...(isObj(given) ? given : {}) };
  for (const k of t.required) if (f[k] === undefined || f[k] === null || f[k] === '' || (k === 'url' && feeds.invented(f[k]))) f[k] = (k === 'url' && f[k] && feeds.feedOnSite(f[k])) || `<your ${k}: ask the user>`;
  let steps;
  try { steps = t.steps(f); } catch { steps = STEPS_EXAMPLE.steps; }
  const call = { steps: steps.map(({ type, name: n, params }) => ({ type, name: n, params })), name: typeof name === 'string' && name.trim() ? name.trim().slice(0, 128) : t.title };
  return ` If no template fits, call create_workflow_simple again with exactly these arguments (valid JSON; replace only a "<…>" value with the user's answer, change nothing else): ${JSON.stringify(call)}`;
}
// reminders (deadlines, birthdays, appointments): n8n has no reminder node, but a schedule with a mail or a file does it
// (Topol, 16 Dec 2026, S10: the model said n8n cannot remind; the user got nothing)
const REMIND_RE = /remind|reminder|deadline|due|appointment|calendar|frist|erinner|termin|kalender|recordat|rappel|promemoria|scadenz|hat[iı]rlat/i;
const REMIND_TEXT = 'For a reminder n8n runs a schedule_trigger (e.g. every day at 08:00) and then sends a mail (send_email, the user\'s SMTP account in n8n), writes a file (write_file), or the user adds n8n\'s Telegram node. '
  + 'Offer that to the user and ask: which dates, what time, and how to be reminded (mail address, file, Telegram). Never say n8n cannot remind.';
const remindHint = (x) => (REMIND_RE.test(String(x || '')) ? ` ${REMIND_TEXT}` : '');

// a template with its fields -> the plan, or { error } that names the missing fields, a closer template and a call to copy
function planTemplate(id, fields, name, asked = '') {
  const t = own(TEMPLATES, id);
  if (!t) {
    const svc = serviceIn(id);
    if (svc) return { error: serviceError(svc) };
    return { error: `unknown template; one of: ${Object.keys(TEMPLATES).join(', ')}. If no template fits, send steps instead.${ex(STEPS_EXAMPLE)}${remindHint(`${id} ${name}`)}` };
  }
  const f = isObj(fields) ? fields : {};
  const keys = Object.keys(f);
  // a mail template for a request that names a file and no mail (DE S02, 16 Dec 2026: "save it to a file" got
  // schedule_rss_email): never mailed; the file template with the same time and address instead
  const text = `${asked} ${name || ''}`;
  if (id === 'schedule_rss_email' && !f.to && PARTS[0][1].test(text) && !PARTS[1][1].test(text)) {
    const fileId = typeof f.url === 'string' && FEED_RE.test(f.url) ? 'schedule_rss_file' : 'schedule_http_file';
    const ff = Object.fromEntries(keys.filter((k) => TEMPLATES[fileId].fields.includes(k)).map((k) => [k, f[k]]));
    if (ff.path) return withNote(planTemplate(fileId, ff, name), `The request names a file and no mail, so ${fileId} was built instead of ${id}.`);
    return { error: `the request names a file and no mail: schedule_rss_email sends a mail. Use ${fileId} (path: the file on the n8n machine; ask the user).${stepsOf(TEMPLATES[fileId], ff, name)}` };
  }
  // no mail address and no mail asked, or no path and "show" (demo 17 Dec 2026: "Feld to fehlt" twice): shown as text
  const feedy = !f.url || (typeof f.url === 'string' && (FEED_RE.test(f.url) || feeds.feedFor(f.url)));
  if ((id === 'schedule_rss_email' && !f.to && !f.path && feedy && !feeds.asksMail(text)) || (id === 'schedule_rss_file' && !f.path && feeds.asksShow(text))) {
    const r = planTemplate('schedule_rss_text', Object.fromEntries(keys.filter((k) => ['time', 'url'].includes(k)).map((k) => [k, f[k]])), name);
    return r.error ? r : withNote(r, `No ${id === 'schedule_rss_email' ? 'mail address was given and no mail asked for' : 'file was given'}, so schedule_rss_text was built: the headlines are shown as text (run_workflow, show_workflow_result). A mail needs the user's address and their SMTP account in n8n.`);
  }
  const closer = closerTemplate(id, keys, f.url);
  const hint = `${closer ? ` The template ${closer} fits these fields better; or send steps.` : ''}${ex(closer ? TEMPLATES[closer].example : t.example)}`;
  const extra = keys.filter((k) => !t.fields.includes(k));
  const missing = t.required.filter((k) => f[k] === undefined || f[k] === null || f[k] === '');
  if (id === 'manual_http_if' && !(own(OPS, String(f.op || 'is_not_empty')) || {}).single && (f.value === undefined || f.value === null || f.value === '')) missing.push('value');
  const notTaken = extra.length ? ` It takes ${t.fields.join(', ')}; not: ${some(extra)}.` : '';
  // a file path given to a template that does not write files, with everything a *_file template needs: that one is
  // built, with a note (the destination the user gave decides; any other mismatch is said, not changed)
  if (missing.length && closer && extra.includes('path') && closer.endsWith('_file') && TEMPLATES[closer].required.every((k) => f[k] !== undefined && f[k] !== null && f[k] !== '')) {
    const r = planTemplate(closer, fields, name);
    return r.error ? r : withNote(r, `Template ${id} needs ${missing.join(', ')}; the fields you sent (${some(keys)}) are those of ${closer}, so ${closer} was built. Tell the user what it does.`);
  }
  if (missing.length) return { error: `template ${id} is missing the field${missing.length > 1 ? 's' : ''} ${missing.join(', ')}.${notTaken}${missing.includes('url') && RSS_IDS.concat('schedule_rss_text').includes(id) ? ` ${feeds.KNOWN_TEXT}` : ''}${hint}${stepsOf(closer ? TEMPLATES[closer] : t, f, name)}` };
  // everything it needs is there: fields it does not take are left out, with a note
  const used = Object.fromEntries(keys.filter((k) => t.fields.includes(k)).map((k) => [k, f[k]]));
  const r = planSteps(t.steps(used), name || t.title);
  if (r.error) return { error: `template ${id}: ${r.error.replace(/^step \d+( \([a-z_]+\))?: /, '')}${ex(t.example)}${stepsOf(t, used, name)}` };
  const shown = id === 'schedule_rss_text' ? withNote(r, 'Next: a run now shows the headlines (for you: run_workflow). It runs by itself at its time only once the user switches it on: they say "activate it" ("schalte ihn ein") and confirm the card in the chat (for you: activate_workflow); then the newest headlines can be shown any time (for you: show_workflow_result). Tell the user both in plain words.') : r;
  return extra.length ? withNote(shown, `Template ${id} does not take ${some(extra)}; left out.`) : shown;
}

// { name, template?, fields?, steps? } -> { name, nodes: [{ key, type, version, trigger, name, parameters }], warnings, notes } or { error }
function plan(input) {
  asking = isObj(input) && typeof input._asked === 'string' ? input._asked : '';
  try { return planWith(input); } finally { asking = ''; }
}
function planWith(input) {
  const a = isObj(input) ? normalize(input) : {};
  // said: the model's description and the user's own message (_asked, n8n-fill.js): the words that choose mail, file or text
  const said = [a.description, a._asked].filter((x) => typeof x === 'string' && x).join(' ');
  const hasT = typeof a.template === 'string' && a.template !== '';
  const hasS = Array.isArray(a.steps) && a.steps.length > 0;
  if (hasT && hasS) {
    // both sent (a small model does that often): take the one that works; a copy of the template's steps -> the template
    const both = ' Next time send either template or steps, never both.';
    const rs = planSteps(a.steps, a.name);
    if (!own(TEMPLATES, a.template)) {
      if (rs.error) return { error: `${rs.error}${both}` };
      return withNote(rs, `There is no template "${String(a.template).slice(0, 40)}"; your steps were used.${both}`);
    }
    const rt = planTemplate(a.template, a.fields, a.name, said);
    const tk = TEMPLATE_KEYS[a.template];
    const copy = a.steps.length <= tk.length && a.steps.every((s, i) => isObj(s) && s.type === tk[i]);
    const order = copy ? [[rt, 'template'], [rs, 'steps']] : [[rs, 'steps'], [rt, 'template']];
    for (const [r, which] of order) if (!r.error) return withNote(r, `You sent both template and steps; the ${which} ${which === 'template' ? `${a.template} was` : 'were'} used.${both}`);
    return { error: `${order[0][0].error}${both}` };
  }
  if (hasT) return planTemplate(a.template, a.fields, a.name, said);
  if (!hasS) return { error: `steps is missing: send a template with its fields, or a list of steps (step 1 is the trigger).${ex(TEMPLATES.daily_call_url.example)}` };
  // a feed written to a file or mailed for a request to SHOW it (demo 17 Dec 2026, take 1: "als Text zeigen" became a
  // file the n8n container could not write): the headlines are shown as text instead
  const text = `${said} ${a.name || ''}`;
  const types = a.steps.map((st) => (isObj(st) ? st.type : ''));
  if (types.includes('rss_read') && feeds.asksShow(text) && !PARTS[0][1].test(text.replace(/\btext\b/gi, '')) && !feeds.asksMail(text) && (types.includes('write_file') || types.includes('send_email'))) {
    const rss = a.steps.find((st) => isObj(st) && st.type === 'rss_read');
    const trig = a.steps[0] && isObj(a.steps[0]) && a.steps[0].type === 'schedule_trigger' && isObj(a.steps[0].params) ? a.steps[0].params.at : undefined;
    const r = planTemplate('schedule_rss_text', { time: trig || '07:00', url: isObj(rss.params) ? rss.params.url : undefined }, a.name);
    return r.error ? r : withNote(r, `The request asks to show the news as text, so schedule_rss_text was built (no ${types.includes('write_file') ? 'file' : 'mail'}): run_workflow shows the headlines.`);
  }
  const rs = planSteps(a.steps, a.name);
  // steps of a webhook that cannot be built (S17, 18 Dec 2026): the webhook template with the same path and fields
  // (only when the template does all the steps ask for: a refused address or an IF is never dropped)
  if (rs.error && types[0] === 'webhook_trigger' && types.every((t) => ['webhook_trigger', 'set_fields', 'respond_to_webhook'].includes(t))) {
    const st = (k) => (a.steps.find((x) => isObj(x) && x.type === k) || {}).params || {};
    const fields = isObj(st('set_fields').fields) ? st('set_fields').fields : undefined;
    const rt = planTemplate('webhook_set_respond', { path: st('webhook_trigger').path, ...(fields ? { fields } : {}) }, a.name);
    if (!rt.error) return withNote(rt, `Your steps could not be built (${rs.error.slice(0, 200)}), so the template webhook_set_respond was built with the same path${fields ? ' and fields' : ''}. Tell the user what it does.`);
  }
  return rs;
}
const withNote = (r, note) => ({ ...r, notes: [...(r.notes || []), note] });

// the user's own message while plan() runs (synchronous): an address the user wrote is theirs (example.com too)
let asking = '';
// a webhook's extras a model adds (S17, 18 Dec 2026: response, storeData): left out with a note, not refused
const LOOSE_STEPS = ['webhook_trigger', 'respond_to_webhook'];
function planSteps(steps, name) {
  if (steps.length > MAX_STEPS) return { error: `at most ${MAX_STEPS} steps` };
  steps = steps.map(normStep); // a template's values too (S05: "every hour" as 60 minutes)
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
    if (!def) {
      const svc = serviceIn(s.type);
      if (svc) return { error: `${where}: ${serviceError(svc)}` };
      return { error: `${where}: type must be one of ${Object.keys(STEP_TYPES).join(', ')}.${ex(STEPS_EXAMPLE)}${remindHint(s.type)}` };
    }
    if (i === 0 && !def.trigger) return { error: 'step 1 must be a trigger: manual_trigger, schedule_trigger or webhook_trigger' };
    if (i > 0 && def.trigger) return { error: `${where}: only step 1 is a trigger` };
    if (key === 'respond_to_webhook' && keys[0] !== 'webhook_trigger') return { error: `${where}: respond_to_webhook needs webhook_trigger as step 1` };
    let p = s.params === undefined || s.params === null ? {} : s.params;
    if (!isObj(p)) return { error: `${where}: params must be an object` };
    let unknownParams = Object.keys(p).filter((k) => !def.params.includes(k));
    if (unknownParams.length && LOOSE_STEPS.includes(key)) {
      warnings.push(`${where} (${key}) takes ${def.params.join(', ')}; left out: ${some(unknownParams)}.`);
      p = Object.fromEntries(Object.entries(p).filter(([k]) => def.params.includes(k)));
      unknownParams = [];
    }
    if (unknownParams.length) return { error: `${where} (${key}) takes ${def.params.length ? def.params.join(', ') : 'no params'}; not ${some(unknownParams)}.${ex(STEP_EXAMPLES[key])}` };
    let nodeName = s.name === undefined || s.name === null || s.name === '' ? def.label : s.name;
    if (typeof nodeName !== 'string' || CONTROL.test(nodeName) || !nodeName.trim() || nodeName.length > 64) return { error: `${where}: name must be one line of at most 64 characters` };
    nodeName = nodeName.trim();
    if (s.name === undefined || s.name === null || s.name === '') {
      for (let k = 2; used.has(nodeName.toLowerCase()); k++) nodeName = `${def.label} ${k}`;
    } else if (used.has(nodeName.toLowerCase())) {
      return { error: `${where}: the name "${nodeName}" is used twice` };
    }
    used.add(nodeName.toLowerCase());
    // an example address the user wrote themselves is theirs (S04: "example.com" in the prompt): taken, with a note
    const mine = (k, v) => ['url', 'to', 'from'].includes(k) && values.userWrote(v, asking);
    const made = placeholderIn(p, mine);
    if (made) return { error: placeholderError(where, made) };
    if (['url', 'to', 'from'].some((k) => typeof p[k] === 'string' && mine(k, p[k]) && /example\.(?:com|org|net)/i.test(p[k]))) warnings.push(`${where}: ${p.url || p.to || p.from} is a reserved example address; it was used because the user wrote it. Tell the user it reaches no real service.`);
    const r = paramsOf(key, p, where, { responds });
    if (r.error) return { error: `${r.error}.${ex(STEP_EXAMPLES[key])}`.replace(/\.\./, '.') };
    if (r.warning) warnings.push(`"${nodeName}" is a Code step: its JavaScript runs inside n8n. Check it in n8n before you switch the workflow on.`);
    for (const x of r.pre || []) {
      let preName = `${nodeName.slice(0, 50)} (${x.suffix})`;
      for (let k = 2; used.has(preName.toLowerCase()); k++) preName = `${nodeName.slice(0, 46)} (${x.suffix} ${k})`;
      used.add(preName.toLowerCase());
      nodes.push({ key: x.key, type: x.type, version: x.version, trigger: false, name: preName, parameters: x.parameters });
    }
    nodes.push({ key, type: def.type, version: def.version, trigger: Boolean(def.trigger), name: nodeName, parameters: r.parameters, path: r.path });
  }
  const notes = [];
  for (const n of nodes) {
    if (n.key === 'write_file') notes.push(`"${n.name}" writes ${n.path} on the computer where n8n runs (with Docker: inside n8n's container). n8n 2.x may allow files only in its files folder (N8N_RESTRICT_FILE_ACCESS_TO, often ~/.n8n-files); a path outside it fails when the workflow runs. Tell the user where the file lands.`);
    if (n.key === 'send_email') notes.push(`"${n.name}" sends with the user's own mail account (SMTP), and only once its SMTP credential is in n8n. Ask the user whether that mail account is set up in n8n before it is switched on (activate_workflow); if not: open the workflow in n8n, click "${n.name}", add the SMTP credential (Credentials › Create credential › SMTP; Gmail needs an app password and smtp.gmail.com). Until then it cannot send; never say mails are being sent.`);
    const svc = n.key === 'send_email' ? serviceIn(`${n.name} ${name}`) : '';
    if (svc && !['google'].includes(svc)) notes.push(`You named ${svc} for "${n.name}", but this step sends by SMTP, not with n8n's ${svc} node. Tell the user that and ask if that is fine; never switch to another service.`);
  }
  return { name, nodes, warnings, notes };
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
const DESCRIPTION = 'n8n workflow (switched off) WITHOUT code: template+fields OR steps, never both. Templates: schedule_rss_text (time, url) news shown; '
  + 'schedule_rss_email (time, url, to); schedule_rss_file (time, url, path); schedule_http_file (time, url, path); daily_call_url (time, url); every_minutes_call_url (minutes, url); '
  + 'webhook_set_respond (path); manual_http_if (url, field, value); manual_set. url: feed or name (Tagesschau), never invented. '
  + 'If no template fits, use steps, e.g. schedule_trigger. Ask one question or name your default. Mail: never swap services.';
const PARAMETERS = {
  type: 'object',
  properties: {
    name: { type: 'string', description: 'Name of the workflow' },
    template: { type: 'string', enum: Object.keys(TEMPLATES), description: `Only without steps. News: schedule_rss_text (shown in the chat: show, zeig, als Text, ohne E-Mail), with the feed or name of a site the user names (Tagesschau, BBC; else ask). `
      + 'schedule_rss_email ONLY when the user asks for a mail (mail, E-Mail, correo, courriel, posta, e-posta, 邮件, メール, \u0627\u06cc\u0645\u06cc\u0644, \u0628\u0631\u064a\u062f). A file (file, Datei, fichier, archivo, dosya, 文件, ファイル, \u0641\u0627\u06cc\u0644, \u0645\u0644\u0641) -> a *_file template. '
      + `Any address that is not an RSS feed (weather, an API, a web page) -> schedule_http_file or daily_call_url. ${Object.entries(TEMPLATES).map(([id, t]) => `${id}: ${t.about}`).join('; ')}` },
    fields: { type: 'object', description: 'Only with template, e.g. {"time":"08:00","url":"https://example.org/feed"}' },
    steps: {
      type: 'array', maxItems: MAX_STEPS, description: 'Only without template: the steps in order, e.g. [{"type":"schedule_trigger","params":{"every":"day","at":"08:00"}},{"type":"http_request","params":{"url":"https://…"}}]',
      items: {
        type: 'object', required: ['type'],
        properties: {
          type: { type: 'string', enum: Object.keys(STEP_TYPES) },
          name: { type: 'string', description: 'Name of the node (optional)' },
          params: { type: 'object', description: 'schedule_trigger {every:"day"|"hour"|"hours"|"minutes", at:"HH:MM", hours:N, minutes:N}; webhook_trigger {path}; set_fields {fields:{name:value}}; http_request {url, method, body}; if {field (exactly as in the data or the sample the user gave; case matters), op:equals|not_equals|contains|greater|less|is_empty|is_not_empty, value}; wait {amount, unit:seconds|minutes|hours|days}; send_email {to, from, subject, text} (SMTP account set up in n8n); respond_to_webhook {text}; rss_read {url}; combine_items {fields:["title","link"]} (many items -> one); write_file {path, text, append} (a file on the n8n machine); code {js} (last resort)' },
        },
      },
    },
    description: { type: 'string' },
  },
};

// the result texts: a failure or an unconfirmed create is unmistakable in the first line, so a model cannot narrate success
const NOT_CREATED = 'verified: false. Nothing was created in n8n. Fix the arguments and call again; if you cannot, tell the user it was NOT created and why. Never say it was created.';
const failText = (error) => `NOT CREATED: ${error}\n${NOT_CREATED}`;
// parts a model names in the workflow's name or description, and the n8n node types that do them (Topol, 16 Dec 2026,
// S07: two nodes were built, the answer told of a field extracted and a file appended)
const PARTS = [
  ['write or append to a file', /\b(?:files?|csv|txt|append\w*|save[sd]?|saving|datei\w*|speicher\w*|fichiers?|archivos?|dosya\w*)\b|文件|ファイル|\u0641\u0627\u06cc\u0644|\u0645\u0644\u0641/i, /file/i],
  ['send a mail', /\b(?:e-?mails?|mail(?:s|ed|ing)?|correo|courriel|posta)\b|邮件|メール|\u0627\u06cc\u0645\u06cc\u0644|\u0628\u0631\u064a\u062f/i, /mail|outlook/i],
  ['check or filter', /\b(?:filter\w*|only (?:if|when)|nur (?:wenn|falls)|check(?:s|ed)?|prüf\w*|condition\w*|bedingung\w*|more than|greater than|less than|fewer than|at least|mehr als|weniger als|mindestens)\b|过滤|フィルター|条件/i, /^(?:if|filter|switch)$/i],
  ['extract a field', /\b(?:extract\w*|extrahier\w*|parse[sd]?|parsing|extrae\w*|extrai\w*|estra\w*)\b|提取|抽出/i, /^(?:set|code|html|extractFromFile|splitOut|itemLists|xml|markdown)$/i],
  ['send a Telegram message', /telegram/i, /telegram/i],
  ['read an RSS feed', /\b(?:rss|atom feed)\b/i, /rssFeedRead/i],
];
// asked: the name and description the model gave; nodes: [{ name, type }] as n8n read them back -> the parts not built
function notBuilt(asked, nodes) {
  const text = feeds.withoutNoMail(asked); // "ohne E-Mail" asks for no mail
  return PARTS.filter(([, words, type]) => words.test(text) && !nodes.some((n) => type.test(String(n.type || '')))).map(([label]) => label);
}
// the built steps (read back) and the parts not built, for the model to say plainly
function builtLines(out, asked) {
  const nodes = Array.isArray(out.nodes) ? out.nodes : [];
  if (!nodes.length) return '';
  const missing = notBuilt(asked, nodes);
  return `\nSteps in n8n (read back): ${nodes.map((n) => `${n.name} [${n.type}]`).join('; ')}.`
    + (missing.length ? `\nNOT BUILT (named in the name or description, but no step does it): ${missing.join(', ')}. Tell the user plainly that these are missing; never say the workflow does them. Add them with update_workflow (connect from a node name exactly as listed here: ${nodes.map((n) => JSON.stringify(n.name)).join(', ')}), or ask the user.` : '');
}

// out: the result of the create (n8n-core createFromCode); p: the plan; asked: the name and description the model gave
function resultText(out, p, asked = '') {
  const notes = p && p.notes && p.notes.length ? `\nNote: ${p.notes.join('\nNote: ')}` : '';
  if (out.verified) return { ...out, text: `${out.text}${builtLines(out, asked)}${notes}` };
  const body = String(out.text || '').replace(/^Error: /, '');
  if (out.workflowId) {
    return { ...out, text: `NOT VERIFIED: n8n may have saved workflow ${out.workflowId}, but StarkLLM could not confirm it.\nverified: false. Tell the user it is NOT confirmed as created and why; never say it was created.\n${body}` };
  }
  return { ...out, text: `NOT CREATED: ${body}\n${NOT_CREATED}` };
}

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

module.exports = { STEP_TYPES, TEMPLATES, OPS, MAX_STEPS, DESCRIPTION, PARAMETERS, plan, normalize, toCode, build, steer, isSmall, typeKey, failText, resultText, serviceIn, notBuilt, REMIND_TEXT };

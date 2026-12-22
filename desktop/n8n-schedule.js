// The time of day of a workflow's Schedule Trigger (set_workflow_schedule, n8n-core.js). Real n8n, 16 Dec 2026 (S12,
// "change the schedule from 8:00 to 7:30", German and English): the model had to find parameters.rule.interval[0]
// .triggerAtHour itself and n8n refused its paths. Here StarkLLM sets the hour and the minute on the trigger node as
// n8n 2.49.9 keeps them (n8n-nodes-base.scheduleTrigger: parameters.rule.interval[] with field "days" | "weeks" |
// "months" and triggerAtHour / triggerAtMinute; field "cronExpression" with expression; "hours" / "minutes" / "seconds"
// run every N units and have no time of day) and reads the time back. setSchedule gets n8n's calls from n8n-core.js.
const paths = require('./n8n-paths');
const { cleanText } = require('./mcp-client');

const SCHEDULE_TYPES = ['n8n-nodes-base.scheduleTrigger'];
const isScheduleNode = (n) => Boolean(n) && SCHEDULE_TYPES.includes(String(n.type || ''));
const TIME_OF_DAY = ['days', 'weeks', 'months'];

// "7:30", "07:30", "7.30", "7", "7 Uhr", "7:30 am", "7:30 pm", "19:30:00", 7 -> { hour, minute }; null when not a time
function parseTime(v) {
  if (typeof v === 'number' && Number.isInteger(v) && v >= 0 && v < 24) return { hour: v, minute: 0 };
  if (typeof v !== 'string') return null;
  let s = v.trim().toLowerCase().replace(/\s*(uhr|h|o'?clock)$/, '');
  let pm = null;
  const ap = /^(.*?)\s*([ap])\.?\s*m\.?$/.exec(s);
  if (ap) { s = ap[1].trim(); pm = ap[2] === 'p'; }
  const m = /^(\d{1,2})(?:[:.h](\d{2}))?(?::\d{2})?$/.exec(s);
  if (!m) return null;
  let hour = Number(m[1]);
  const minute = m[2] === undefined ? 0 : Number(m[2]);
  if (pm !== null) {
    if (hour < 1 || hour > 12) return null;
    hour = (hour % 12) + (pm ? 12 : 0);
  }
  if (hour > 23 || minute > 59) return null;
  return { hour, minute };
}

const two = (n) => String(n).padStart(2, '0');
const hhmm = (hour, minute) => `${two(hour)}:${two(minute)}`;

// a cron expression with a plain minute and hour ("0 8 * * *", "0 0 8 * * 1-5" with seconds) -> the same at hour:minute
function cronAt(expr, hour, minute) {
  const parts = String(expr || '').trim().split(/\s+/);
  if (parts.length !== 5 && parts.length !== 6) return null;
  const at = parts.length === 6 ? 1 : 0;
  if (!/^\d{1,2}$/.test(parts[at]) || !/^\d{1,2}$/.test(parts[at + 1])) return null;
  parts[at] = String(minute);
  parts[at + 1] = String(hour);
  return parts.join(' ');
}
function cronTime(expr) {
  const parts = String(expr || '').trim().split(/\s+/);
  const at = parts.length === 6 ? 1 : 0;
  return (parts.length === 5 || parts.length === 6) && /^\d{1,2}$/.test(parts[at]) && /^\d{1,2}$/.test(parts[at + 1])
    ? { hour: Number(parts[at + 1]), minute: Number(parts[at]) } : null;
}

// a cron expression a model sent for a schedule_trigger step (n8n-simple.js; Topol, 16 Dec 2026, S04: "0 */6 * * *"
// was refused, and the model's retry was broken) -> the step's params, or null when it is no plain daily, hourly or
// minute schedule. Five fields, or six with seconds "0" first; day, month and weekday must be "*".
function cronSchedule(v) {
  if (typeof v !== 'string') return null;
  let p = v.trim().split(/\s+/);
  if (p.length === 6 && p[0] === '0') p = p.slice(1);
  if (p.length !== 5 || p.slice(2).some((x) => x !== '*' && x !== '?')) return null;
  const [mi, h] = p;
  const num = (x, max) => (/^\d{1,2}$/.test(x) && Number(x) <= max ? Number(x) : null);
  const step = (x, max) => { const m = /^(?:\*|0)\/(\d{1,2})$/.exec(x); return m && Number(m[1]) >= 1 && Number(m[1]) <= max ? Number(m[1]) : null; };
  const minute = num(mi, 59);
  if (minute !== null && num(h, 23) !== null) return { every: 'day', at: hhmm(num(h, 23), minute) };
  if (minute !== null && step(h, 23)) return step(h, 23) === 1 ? { every: 'hour', minute } : { every: 'hours', hours: step(h, 23), minute };
  if (minute !== null && h === '*') return { every: 'hour', minute };
  if (step(mi, 59) && h === '*') return { every: 'minutes', minutes: step(mi, 59) };
  if (mi === '*' && h === '*') return { every: 'minute' };
  return null;
}

// the times of day of a rule as n8n keeps it -> [{ index, field, hour, minute }] (only intervals that have one)
function timesOf(rule) {
  const list = rule && Array.isArray(rule.interval) ? rule.interval : [];
  const out = [];
  list.forEach((iv, index) => {
    const field = String((iv && iv.field) || 'days');
    if (TIME_OF_DAY.includes(field)) out.push({ index, field, hour: Number(iv.triggerAtHour || 0), minute: Number(iv.triggerAtMinute || 0) });
    else if (field === 'cronExpression') { const t = cronTime(iv.expression); if (t) out.push({ index, field, ...t }); }
  });
  return out;
}

// the rule with every time of day set to hour:minute -> { rule, before: [{index, field, hour, minute}] } or { error }
function withTime(rule, hour, minute) {
  let r;
  try { r = JSON.parse(JSON.stringify(rule && typeof rule === 'object' ? rule : {})); } catch { r = {}; }
  // n8n leaves out values that are its defaults: no rule at all is one interval "every day at 0:00"
  if (!Array.isArray(r.interval) || !r.interval.length) r.interval = [{ field: 'days' }];
  const before = [];
  const without = [];
  r.interval = r.interval.map((iv, index) => {
    const x = iv && typeof iv === 'object' ? { ...iv } : {};
    const field = String(x.field || 'days');
    if (TIME_OF_DAY.includes(field)) {
      before.push({ index, field, hour: Number(x.triggerAtHour || 0), minute: Number(x.triggerAtMinute || 0) });
      x.triggerAtHour = hour;
      x.triggerAtMinute = minute;
    } else if (field === 'cronExpression') {
      const t = cronTime(x.expression);
      const next = cronAt(x.expression, hour, minute);
      if (next && t) { before.push({ index, field, ...t }); x.expression = next; } else without.push(`cron "${String(x.expression || '').slice(0, 60)}"`);
    } else {
      without.push(`every ${Number(x[`${field}Interval`]) || 1} ${field}`);
    }
    return x;
  });
  if (!before.length) {
    return { error: `this schedule has no time of day (${without.join(', ') || 'no rule'}): it runs at a fixed interval, so a time like ${hhmm(hour, minute)} does not apply. Ask the user whether it should run once a day at ${hhmm(hour, minute)} instead; then change it with update_workflow (setNodeParameter path "rule", value {"interval":[{"field":"days","daysInterval":1,"triggerAtHour":${hour},"triggerAtMinute":${minute}}]}).` };
  }
  return { rule: r, before };
}

// set_workflow_schedule: the trigger's time set, backed up before, read back and compared. ctx: n8n-core's helpers
async function setSchedule({ details, call, backups, fail, checkId, shortType }, { workflowId, time, nodeName } = {}) {
  if (!checkId(workflowId)) return fail('workflowId is missing or not an n8n id');
  const t = parseTime(time);
  if (!t) return fail(`time must be a time of day like "07:30" (24 hours); got ${JSON.stringify(String(time == null ? '' : time).slice(0, 40))}. Nothing was changed.`, { workflowId });
  const before = await details(workflowId);
  if (before.error) return fail(before.archived ? `workflow ${workflowId} is deleted (in n8n's archive).` : before.error);
  const triggers = (before.wf.nodes || []).filter(isScheduleNode);
  const listed = (list) => list.map((n) => `"${cleanText(n.name, 80)}"`).join(', ');
  let node = null;
  if (typeof nodeName === 'string' && nodeName.trim()) {
    const named = paths.checkNodeNames([{ type: 'setNodeParameter', nodeName: nodeName.trim() }], before.wf);
    if (named.error) return fail(named.error, { workflowId });
    node = (before.wf.nodes || []).find((n) => n.name === named.operations[0].nodeName);
    if (!isScheduleNode(node)) return fail(`"${cleanText(node.name, 80)}" is not a Schedule Trigger [${cleanText(shortType(node.type), 60)}]. ${triggers.length ? `The workflow's Schedule Triggers: ${listed(triggers)}.` : 'The workflow has no Schedule Trigger.'} Nothing was changed.`, { workflowId });
  } else if (triggers.length === 1) {
    node = triggers[0];
  } else {
    return fail(triggers.length
      ? `the workflow has ${triggers.length} Schedule Triggers: ${listed(triggers)}. Call set_workflow_schedule again with nodeName (ask the user which one if unclear). Nothing was changed.`
      : `the workflow "${cleanText(before.wf.name, 120)}" has no Schedule Trigger (its nodes: ${listed(before.wf.nodes || [])}), so it does not run at a time of day. Nothing was changed.`, { workflowId });
  }
  const next = withTime(node.parameters && node.parameters.rule, t.hour, t.minute);
  if (next.error) return fail(`"${cleanText(node.name, 80)}": ${next.error} Nothing was changed.`, { workflowId });
  const backup = backups.save(before.wf, 'edit');
  const r = await call('update_workflow', { workflowId, operations: [{ type: 'setNodeParameter', nodeName: node.name, path: '/rule', value: next.rule }] }, 120);
  if (r.error) return fail(`n8n did not change the schedule (nothing was saved): ${r.error}`, { workflowId });
  const after = await details(workflowId);
  if (after.error) return fail(`n8n reported the change, but reading the workflow back failed: ${after.error}. It is NOT verified. Backup: ${backup.id}`, { workflowId, backupId: backup.id });
  const back = (after.wf.nodes || []).find((n) => n.name === node.name);
  const times = timesOf(back && back.parameters && back.parameters.rule);
  const want = hhmm(t.hour, t.minute);
  const verified = times.length > 0 && times.every((x) => x.hour === t.hour && x.minute === t.minute);
  const was = [...new Set(next.before.map((x) => hhmm(x.hour, x.minute)))].join(', ');
  const now = [...new Set(times.map((x) => hhmm(x.hour, x.minute)))].join(', ') || 'no time of day';
  const live = after.wf.active ? `\nThe workflow is switched on: n8n runs its published version. If the new time does not apply in n8n, the user switches it on again to publish the change: they say "activate it" and confirm the card in the chat (for you: activate_workflow).` : '';
  return {
    text: `${verified ? 'Changed and read back from n8n' : 'NOT verified: the read-back does not show the new time'}: the schedule "${cleanText(node.name, 80)}" of workflow "${cleanText(after.wf.name, 120)}" (id ${workflowId}) runs at ${now} (it was ${was}${verified ? '' : `; wanted ${want}`}).${live}`
      + `\nBackup of the version before: ${backup.id} (restore_backup puts it back).`,
    verified, workflowId, backupId: backup.id,
  };
}

module.exports = { isScheduleNode, parseTime, hhmm, timesOf, withTime, cronAt, cronSchedule, setSchedule };

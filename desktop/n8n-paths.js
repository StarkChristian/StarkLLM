// The paths of setNodeParameter (update_workflow). n8n 2.49.9 takes ONLY a JSON Pointer (RFC 6901), "/rule/interval/0/
// triggerAtHour" (dist/modules/mcp/tools/workflow-builder/workflow-operations.js parseJsonPointer): a path without the
// leading "/" is refused as "invalid or contains unsafe segments", even a plain "rule". Real n8n, 16 Dec 2026 (S12, a
// schedule from 8:00 to 7:30): first "rule.interval[0].triggerAtHour" and then "rule" were refused, so a valid edit
// failed. StarkLLM takes every common way to write a path (dotted, with [0] or .0, with "parameters." in front, or a
// pointer already), sets an index in its own copy of the node's parameters (read from n8n just before) and sends n8n
// the pointer of the whole top-level parameter. Never __proto__, constructor or prototype, never an empty segment: such
// a path is refused here with a clear message and nothing reaches n8n.
const { cleanText } = require('./mcp-client');

const UNSAFE = new Set(['__proto__', 'constructor', 'prototype']);
const MAX_DEPTH = 20;

// "/rule/interval/0/triggerAtHour" (a JSON Pointer) -> ['rule', 'interval', 0, 'triggerAtHour']; null when unsafe or odd
function pointerSegments(s, keepParameters) {
  const raw = s.slice(1).split('/');
  const out = [];
  for (const r of raw) {
    if (/~(?:[^01]|$)/.test(r)) return null;
    const seg = r.replace(/~1/g, '/').replace(/~0/g, '~');
    if (!seg || UNSAFE.has(seg)) return null;
    out.push(/^(0|[1-9]\d{0,3})$/.test(seg) ? Number(seg) : seg);
  }
  if (!keepParameters && out[0] === 'parameters') out.shift();
  return out.length && out.length <= MAX_DEPTH && typeof out[0] === 'string' ? out : null;
}

// "rule.interval[0].triggerAtHour", "rule.interval.0.triggerAtHour", "parameters.rule" or "/rule/interval/0/x" ->
// ['rule', 'interval', 0, 'triggerAtHour']; null for an unsafe or odd path. keepParameters: the node has a parameter
// of its own called "parameters" (n8n's MCP Client node), so a leading "parameters" is that one.
function segments(path, { keepParameters = false } = {}) {
  let s = String(path || '').trim();
  if (!s || s.length > 300) return null;
  if (s.startsWith('/')) return pointerSegments(s, keepParameters);
  if (!keepParameters) s = s.replace(/^parameters\./, '');
  const out = [];
  const re = /\[(\d{1,4})\]|([^.[\]]+)|(\.)/g;
  let m;
  let at = 0;
  let dot = true; // a name may come (at the start and after a dot); two dots or a trailing dot are refused
  while ((m = re.exec(s))) {
    if (m.index !== at) return null;
    at = re.lastIndex;
    if (m[3]) { if (dot) return null; dot = true; continue; }
    if (m[2] !== undefined && !dot) return null;
    dot = false;
    if (m[1] !== undefined) out.push(Number(m[1]));
    else if (/^\d{1,4}$/.test(m[2])) out.push(Number(m[2]));
    else if (UNSAFE.has(m[2])) return null;
    else out.push(m[2]);
  }
  return at === s.length && !dot && out.length && out.length <= MAX_DEPTH && typeof out[0] === 'string' ? out : null;
}

// the value to set at segs (with an index in them) as a change of the whole top-level parameter: { segs: [top], value }
// with the node's own value changed in a copy; null when StarkLLM cannot follow the path in the node (n8n decides then)
function flattenSegs(nodeName, segs, value, wf) {
  if (!segs || segs.length < 2 || !segs.some((k) => typeof k === 'number')) return null;
  const node = wf && Array.isArray(wf.nodes) ? wf.nodes.find((n) => n && n.name === nodeName) : null;
  if (!node || !node.parameters || typeof node.parameters !== 'object' || !Object.prototype.hasOwnProperty.call(node.parameters, segs[0])) return null;
  let top;
  try { top = JSON.parse(JSON.stringify(node.parameters[segs[0]])); } catch { return null; }
  let cur = top;
  for (let i = 1; i < segs.length - 1; i++) {
    const k = segs[i];
    if (cur === null || typeof cur !== 'object' || !Object.prototype.hasOwnProperty.call(cur, k)) return null;
    if (Array.isArray(cur) !== (typeof k === 'number')) return null;
    cur = cur[k];
  }
  const last = segs[segs.length - 1];
  if (cur === null || typeof cur !== 'object' || Array.isArray(cur) !== (typeof last === 'number')) return null;
  if (typeof last === 'number' && last > cur.length) return null;
  cur[last] = value;
  return { segs: [segs[0]], value: top };
}

// one operation -> the operation with the whole top-level parameter, when its path has an index StarkLLM can set
// itself (path "rule"); else the same operation
function flatten(op, wf) {
  if (!op || op.type !== 'setNodeParameter' || typeof op.path !== 'string') return op;
  const f = flattenSegs(op.nodeName, segments(op.path), op.value, wf);
  return f ? { ...op, path: f.segs[0], value: f.value } : op;
}

// a JSON Pointer of segments: "~" and "/" in a name are escaped (RFC 6901)
const pointerOf = (segs) => `/${segs.map((k) => String(k).replace(/~/g, '~0').replace(/\//g, '~1')).join('/')}`;
const ownsParameters = (node) => Boolean(node && node.parameters && typeof node.parameters === 'object' && Object.prototype.hasOwnProperty.call(node.parameters, 'parameters'));
const PATH_HELP = 'Write the path of the parameter inside the node\'s parameters as get_workflow shows them, e.g. "rule.interval[0].triggerAtHour" or "/rule/interval/0/triggerAtHour" (for a schedule\'s time use set_workflow_schedule).';

// operations (update_workflow), wf: the workflow as n8n gave it just before -> { operations } to send to n8n, or
// { error } for a path that is unsafe or cannot be a path (nothing goes to n8n then). In order: a later change of the
// same parameter builds on the earlier one (8:00 -> 7:30 is two operations on rule).
function prepare(operations, wf) {
  let work;
  try { work = JSON.parse(JSON.stringify(wf || {})); } catch { work = {}; }
  const nodes = Array.isArray(work.nodes) ? work.nodes : [];
  const out = [];
  for (const [i, op] of (operations || []).entries()) {
    if (!op || op.type !== 'setNodeParameter') { out.push(op); continue; }
    const node = nodes.find((n) => n && n.name === op.nodeName) || null;
    const keep = ownsParameters(node);
    const segs = typeof op.path === 'string' ? segments(op.path, { keepParameters: keep }) : null;
    if (!segs) return { error: `operation ${i}: the path ${JSON.stringify(String(op.path == null ? '' : op.path).slice(0, 120))} is not a safe parameter path. ${PATH_HELP}` };
    const f = keep ? null : flattenSegs(op.nodeName, segs, op.value, work);
    const finalSegs = f ? f.segs : segs;
    const value = f ? f.value : op.value;
    if (node && node.parameters && typeof node.parameters === 'object' && finalSegs.length === 1) {
      try { node.parameters[finalSegs[0]] = JSON.parse(JSON.stringify(value)); } catch { /* the next one reads n8n's value */ }
    }
    out.push({ ...op, path: pointerOf(finalSegs), value });
  }
  return { operations: out };
}

// the older name: the operations only (an unsafe path is sent unchanged, n8n refuses it)
function flattenIndexPaths(operations, wf) {
  const r = prepare(operations, wf);
  return r.error ? operations || [] : r.operations;
}

// how alike two names are, 0..1 (one inside the other counts high; else by edit distance)
function likeness(a, b) {
  const x = String(a || '').trim().toLowerCase();
  const y = String(b || '').trim().toLowerCase();
  if (!x || !y) return 0;
  if (x === y) return 1;
  if (x.includes(y) || y.includes(x)) return 0.9 * Math.min(x.length, y.length) / Math.max(x.length, y.length) + 0.1;
  if (x.length > 200 || y.length > 200) return 0;
  let prev = Array.from({ length: y.length + 1 }, (_, k) => k);
  for (let i = 1; i <= x.length; i++) {
    const cur = [i];
    for (let j = 1; j <= y.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x[i - 1] === y[j - 1] ? 0 : 1));
    prev = cur;
  }
  return 1 - prev[y.length] / Math.max(x.length, y.length);
}

// The node names an update_workflow batch refers to, checked against the workflow before n8n gets it (real n8n, 16 Dec
// 2026, S11: "source node 'Summary Node' not found", a name the model made up, and it could not retry). Names are
// followed through the batch (addNode, renameNode, removeNode). A name that differs only in case or spaces is taken as
// the node's real name; any other unknown name stops the batch, and the model gets the workflow's real node names and
// the closest one. -> { operations } or { error }
const NAME_FIELDS = { renameNode: ['oldName'], addConnection: ['source', 'target'], removeConnection: ['source', 'target'] };
const squash = (s) => String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
function checkNodeNames(operations, wf) {
  const names = ((wf && wf.nodes) || []).map((n) => String((n && n.name) || '')).filter(Boolean);
  const out = [];
  for (const [i, op] of (operations || []).entries()) {
    if (!op || typeof op !== 'object') { out.push(op); continue; }
    const fields = NAME_FIELDS[op.type] || (typeof op.nodeName === 'string' && op.type !== 'addNode' ? ['nodeName'] : []);
    const fixed = { ...op };
    for (const f of fields) {
      const given = typeof op[f] === 'string' ? op[f] : '';
      if (names.includes(given)) continue;
      const same = names.filter((n) => squash(n) === squash(given));
      if (given && same.length === 1) { fixed[f] = same[0]; continue; }
      const best = names.map((n) => ({ n, score: Math.max(likeness(n, given), likeness(squash(n), squash(given))) }))
        .filter((x) => x.score >= 0.3).sort((a, b) => b.score - a.score)[0];
      const list = names.slice(0, 40).map((n) => `"${cleanText(n, 80)}"`).join(', ');
      return { error: `operation ${i} (${cleanText(op.type, 40)}): the workflow has no node named "${cleanText(given, 80)}". Its nodes are: ${list || '(none)'}.`
        + `${best ? ` Closest: "${cleanText(best.n, 80)}".` : ''} Use a node name exactly as listed (get_workflow shows them) and call update_workflow again; nothing was changed.` };
    }
    if (op.type === 'addNode' && op.node && typeof op.node.name === 'string') names.push(op.node.name);
    if (op.type === 'removeNode') { const k = names.indexOf(fixed.nodeName); if (k >= 0) names.splice(k, 1); }
    if (op.type === 'renameNode' && typeof op.newName === 'string') { const k = names.indexOf(fixed.oldName); if (k >= 0) names[k] = op.newName; }
    out.push(fixed);
  }
  return { operations: out };
}

module.exports = { segments, flatten, prepare, pointerOf, flattenIndexPaths, PATH_HELP, likeness, checkNodeNames };

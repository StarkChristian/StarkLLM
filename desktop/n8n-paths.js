// setNodeParameter with an array index in its path (update_workflow). Topol, real n8n, 16 Dec 2026 (S12, a schedule
// from 8:00 to 7:30): n8n refused "rule.interval[0].triggerAtHour" ("path ... is invalid or contains unsafe
// segments"), so a valid edit failed. StarkLLM sets the change in its own copy of the node's parameters (read from n8n
// just before) and sends the whole top-level parameter instead: path "rule" with the changed value, a path n8n
// accepts. Never __proto__, constructor or prototype; anything it cannot follow goes to n8n unchanged (n8n decides).
const UNSAFE = new Set(['__proto__', 'constructor', 'prototype']);
const MAX_DEPTH = 20;

// "rule.interval[0].triggerAtHour" or "rule.interval.0.triggerAtHour" -> ['rule', 'interval', 0, 'triggerAtHour'];
// null for an unsafe or odd path
function segments(path) {
  const s = String(path || '').trim().replace(/^parameters\./, '');
  if (!s || s.length > 300) return null;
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

// one operation -> the operation n8n gets (the same one, unless its path has an index StarkLLM can set itself)
function flatten(op, wf) {
  if (!op || op.type !== 'setNodeParameter' || typeof op.path !== 'string' || !/\[\d|\.\d/.test(op.path)) return op;
  const segs = segments(op.path);
  const node = segs && wf && Array.isArray(wf.nodes) ? wf.nodes.find((n) => n && n.name === op.nodeName) : null;
  if (!node || !node.parameters || typeof node.parameters !== 'object' || !(segs[0] in node.parameters)) return op;
  let top;
  try { top = JSON.parse(JSON.stringify(node.parameters[segs[0]])); } catch { return op; }
  let cur = top;
  for (let i = 1; i < segs.length - 1; i++) {
    const k = segs[i];
    if (cur === null || typeof cur !== 'object' || !Object.prototype.hasOwnProperty.call(cur, k)) return op;
    if (Array.isArray(cur) !== (typeof k === 'number')) return op;
    cur = cur[k];
  }
  const last = segs[segs.length - 1];
  if (segs.length === 1 || cur === null || typeof cur !== 'object' || Array.isArray(cur) !== (typeof last === 'number')) return op;
  if (typeof last === 'number' && last > cur.length) return op;
  cur[last] = op.value;
  return { ...op, path: segs[0], value: top };
}

// operations (update_workflow), wf: the workflow as n8n gave it just before. In order: a later change of the same
// parameter builds on the earlier one (8:00 -> 7:30 is two operations on rule).
function flattenIndexPaths(operations, wf) {
  let work;
  try { work = JSON.parse(JSON.stringify(wf || {})); } catch { return operations || []; }
  return (operations || []).map((op) => {
    const out = flatten(op, work);
    const segs = out && out.type === 'setNodeParameter' ? segments(out.path) : null;
    const node = segs && segs.length === 1 && Array.isArray(work.nodes) ? work.nodes.find((n) => n && n.name === out.nodeName) : null;
    if (node && node.parameters && typeof node.parameters === 'object') {
      try { node.parameters[segs[0]] = JSON.parse(JSON.stringify(out.value)); } catch { /* the next one reads n8n's value */ }
    }
    return out;
  });
}

module.exports = { segments, flatten, flattenIndexPaths };

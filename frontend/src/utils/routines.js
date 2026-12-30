// Routines (docs/design/safe-agent.md section 8): the engine keeps them and says when one is due (/api/v1/routines);
// the app runs the morning brief (GET /api/v1/brief, line M), shows the card and reports the run, never its content.

export const MORNING_BRIEF = 'morning_brief';
export const FIRST_START = 'first_start';   // the brief runs at the first start of the day
export const CHECK_MS = 60 * 1000;               // once a minute while StarkLLM is open
export const KNOWN_SECTIONS = ['overdue', 'due_soon', 'hint', 'new_documents'];

// the routine that should run now, or null
export function dueBrief(view) {
  const list = Array.isArray(view && view.routines) ? view.routines : [];
  return list.find((r) => r && r.kind === MORNING_BRIEF && r.state === 'on' && r.due) || null;
}

// the sections of the brief as the card shows them: the known kinds in their order, then any other kind; empty ones out
export function briefSections(brief) {
  const all = Array.isArray(brief && brief.sections) ? brief.sections : [];
  const ok = all.filter((s) => s && typeof s.kind === 'string' && Array.isArray(s.items) && (s.count > 0 || s.items.length));
  const rank = (k) => { const i = KNOWN_SECTIONS.indexOf(k); return i < 0 ? KNOWN_SECTIONS.length : i; };
  return ok.slice().sort((a, b) => rank(a.kind) - rank(b.kind))
    .map((s) => ({ kind: s.kind, known: KNOWN_SECTIONS.includes(s.kind), count: Math.max(Number(s.count) || 0, s.items.length), items: s.items.slice(0, 5) }));
}

// what the run reports: how many parts the result had, and whether there was anything at all
export function runReport(cause, sections) {
  return { cause: cause === 'run_now' ? 'run_now' : cause, outcome: sections.length ? 'done' : 'nothing_new', parts: sections.length };
}

// the desktop app's notice of the morning brief: one fixed, neutral text (desktop/answer-notice.js); null in a browser
export function briefNotice() {
  const a = typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.answers;
  return a && typeof a.briefReady === 'function' ? a : null;
}

// a notice only when the user asked for it and the brief has something to show
export const wantsNotice = (routine, report) => Boolean(routine && routine.notify && report && report.outcome === 'done');

// "first_start" or "HH:MM" from the time field ('' means the first start of the day)
export function atFromInput(value) {
  const v = String(value || '').trim();
  if (!v) return FIRST_START;
  return /^([01]\d|2[0-3]):[0-5]\d$/.test(v) ? v : null;
}

// the brief's query: the workspace, and "new documents" since the last run
export function briefQuery(workspaceId, since) {
  const q = new URLSearchParams();
  if (Number.isInteger(workspaceId)) q.set('workspace_id', String(workspaceId));
  if (since) q.set('since', since);
  const s = q.toString();
  return s ? `?${s}` : '';
}

// The activity log (owner 29 Nov): the page reports what only it sees (a setting of the page changed, a chat saved as
// a file) to the engine's log on this PC. Only a short code, never content. A failed report changes nothing for the user.
export const AUDIT_EVENTS = ['document_added', 'document_deleted', 'web_task_run', 'tool_used', 'settings_changed', 'export', 'grant_changed', 'web_research', 'routine_run', 'routine_changed', 'all_paused'];
const PAGE_EVENTS = ['settings_changed', 'export', 'grant_changed'];
export const RETENTION_CHOICES = [30, 90, 365, 0];

const CODE = /^[A-Za-z0-9_.:-]{1,60}$/;

export function reportEvent(token, event, target) {
  if (!token || !PAGE_EVENTS.includes(event)) return;
  const body = { event, target: CODE.test(String(target || '')) ? String(target) : null };
  try {
    fetch('/api/v1/audit/events', {
      method: 'POST',
      keepalive: true, // a change of language reloads the page right after
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }).catch(() => {});
  } catch (_) { /* nothing to do */ }
  return body;
}

// The query of the list and of the CSV file: only the filters that are set
export function auditQuery({ event, actor, since, until } = {}) {
  const q = new URLSearchParams();
  if (event) q.set('event', event);
  if (actor) q.set('actor', actor);
  if (since) q.set('since', since);
  if (until) q.set('until', until);
  return q.toString();
}

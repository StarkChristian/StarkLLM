// Which letters the deadlines tab lists (§49 of the realistic test round: the tab mixed in the letters of other
// workspaces). It follows the workspace that is open, and the knowledge base when it is switched on for the chat, as
// that workspace's chat sees the letters. Without a workspace: every letter.

// the query for /dashboard/deadlines and /dashboard/deadlines.ics: "workspace_id=3&include_kb=true", "" for all
export function scopeQuery(workspaceId, includeKb) {
  const query = new URLSearchParams();
  if (workspaceId !== null && workspaceId !== undefined) {
    query.set('workspace_id', String(workspaceId));
    if (includeKb) query.set('include_kb', 'true');
  }
  return query.toString();
}

// the same query for the calendar view: it also wants the deadlines of the last two months (engine: past_days)
export function withLookBack(scope, days = 62) {
  const query = new URLSearchParams(scope || '');
  query.set('past_days', String(days));
  return query.toString();
}

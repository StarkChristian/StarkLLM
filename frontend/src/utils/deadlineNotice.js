// Deadline notices of the desktop app (desktop/deadline-notice.js): 3 days before a deadline of a letter and on the day.
// The desktop app checks the deadlines and keeps the switch; here are only the bridge, and the way to the list when the
// user clicks a notice. No imports: the tests run this file in Node.
export const deadlineBridge = (win = globalThis.window) => (win && win.starkllmDesktop && win.starkllmDesktop.deadlineNotices) || null;

// A click on a notice: the workspace of the most urgent deadline in it opens (the deadline list follows the open
// workspace, utils/deadlineScope.js), then the inbox on its deadlines tab (Inbox.jsx reads the tab once, when it is made).
// place: { workspaceId } from the desktop app, null for the knowledge base. show(view): setActiveView; again(): makes the
// inbox new when it is open already; select(ws): handleSelectWorkspace
export function openDeadlines({ show, again, select, workspaces = [], activeWorkspaceId = null }, place = null, storage = globalThis.sessionStorage) {
  const ws = place && place.workspaceId ? workspaces.find((w) => w.id === place.workspaceId) : null;
  if (ws && ws.id !== activeWorkspaceId) select(ws);   // else: the open one, or it is gone (another account)
  try { storage.setItem('starkllm_inbox_tab', 'deadlines'); } catch { /* private window */ }
  again();
  show('inbox');
}

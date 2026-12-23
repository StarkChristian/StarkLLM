// Deadline notices of the desktop app (desktop/deadline-notice.js): 3 days before a deadline of a letter and on the day.
// The desktop app checks the deadlines and keeps the switch; here are only the bridge, and the way to the list when the
// user clicks a notice. No imports: the tests run this file in Node.
export const deadlineBridge = (win = globalThis.window) => (win && win.starkllmDesktop && win.starkllmDesktop.deadlineNotices) || null;

// A click on a notice: the inbox opens on its deadlines tab (Inbox.jsx reads the tab once, when it is made).
// show(view): setActiveView; again(): makes the inbox new when it is open already
export function openDeadlines({ show, again }, storage = globalThis.sessionStorage) {
  try { storage.setItem('starkllm_inbox_tab', 'deadlines'); } catch { /* private window */ }
  again();
  show('inbox');
}

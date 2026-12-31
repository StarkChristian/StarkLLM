// An answer reported (or the report taken back) on the phone while the same chat is open in the app window: the open
// chat showed the old state until another chat was opened (phone test, 31 Dec 2026). The open chat's saved messages
// are read again with the chat list (utils/chatListPoll.js) and only their report marks are taken over. Pure, node
// tests it (tests/reportSync.test.mjs).

const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** The shown messages with the report marks of the saved ones (same id); the same array when nothing changed. */
export function withReports(shown, saved) {
  if (!Array.isArray(shown) || !Array.isArray(saved)) return shown;
  const byId = new Map(saved.filter((m) => m && m.id != null).map((m) => [m.id, m.report ?? null]));
  let changed = false;
  const next = shown.map((m) => {
    if (!m || m.id == null || !byId.has(m.id) || same(m.report, byId.get(m.id))) return m;
    changed = true;
    return { ...m, report: byId.get(m.id) };
  });
  return changed ? next : shown;
}

/** A key that changes only when the saved report changes (a new object with the same report keeps it). */
export const reportKey = (msg) => JSON.stringify(msg?.report ?? null);

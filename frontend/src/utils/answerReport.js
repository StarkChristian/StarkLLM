// "Report this answer" (backend services/answer_reports.py): the reasons, the call that marks an answer on this
// computer or takes the report back, and what a report looks like in a message. Nothing is sent anywhere else.
export const REPORT_REASONS = ['offensive', 'wrong', 'other'];
export const MAX_REPORT_NOTE = 500;

// the request for PUT (a reason, an optional note) or DELETE (report null)
export function reportRequest(id, report, token) {
  const url = `/api/v1/chat/message/${id}/report`;
  const headers = { Authorization: `Bearer ${token}` };
  if (!report) return { url, init: { method: 'DELETE', headers } };
  // cut at whole characters (an emoji is two UTF-16 units; half of one is no text), as the engine counts them
  const note = Array.from((report.note || '').trim()).slice(0, MAX_REPORT_NOTE).join('');
  const body = note ? { reason: report.reason, note } : { reason: report.reason };
  return { url, init: { method: 'PUT', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(body) } };
}

// the report of a message as the engine gives it, or null
export const reportOf = (msg) => (msg && msg.report && REPORT_REASONS.includes(msg.report.reason) ? msg.report : null);

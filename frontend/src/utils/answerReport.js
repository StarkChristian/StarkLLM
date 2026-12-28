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

// the answer as the dialog quotes it: its words and lines without the marks of markdown (bold, italics, code, links,
// headings, quotes); a list item keeps a bullet
export function quoteText(md) {
  return String(md || '').replace(/\r\n?/g, '\n').split('\n').map((line) => line
    .replace(/^\s{0,3}(#{1,6}\s+|>\s?)/, '')
    .replace(/^(\s*)[-*+]\s+/, '$1\u2022 ')
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/(\*\*|__)(?=\S)(.+?)(?<=\S)\1/g, '$2')
    .replace(/(^|[^\w*])\*(?=\S)([^*]+?)(?<=\S)\*(?![\w*])/g, '$1$2')
    .replace(/(^|\W)_(?=\S)([^_]+?)(?<=\S)_(?!\w)/g, '$1$2')
    .replace(/`+([^`]*)`+/g, '$1')
    .trimEnd())
    .join('\n').replace(/\n{2,}/g, '\n').trim();
}

// the report of a message as the engine gives it, or null
export const reportOf = (msg) => (msg && msg.report && REPORT_REASONS.includes(msg.report.reason) ? msg.report : null);

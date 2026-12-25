// Letter status (owner 29 Nov): the user marks a letter replied, waiting or paid, with an optional due day of their
// own (yyyy-mm-dd). Pure helpers: the texts are in the components (t()), the days in the user's calendar (day()).

export const LETTER_STATUSES = ['replied', 'waiting', 'paid'];

// The filter of the documents list: 'any', one of the statuses, 'none' (not marked) or 'due' (a due day, not paid)
export const STATUS_FILTERS = ['any', ...LETTER_STATUSES, 'none', 'due'];

// "2026-12-06" for a Date on this PC (the local day, not UTC)
export function isoDay(date = new Date()) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function addDays(iso, days) {
  const [y, m, d] = iso.split('-').map(Number);
  return isoDay(new Date(y, m - 1, d + days));
}

// Whether a due day still matters: a paid letter is settled; a replied one is too, unless the user keeps a due day
// together with "waiting" (an answer is awaited until then).
export function isOpen(doc) {
  return Boolean(doc?.due_date) && doc.letter_status !== 'paid' && doc.letter_status !== 'replied';
}

// 'overdue', 'today', 'soon' (within `soonDays`), 'later', or null (no due day, or settled)
export function dueState(doc, today = isoDay(), soonDays = 3) {
  if (!isOpen(doc)) return null;
  if (doc.due_date < today) return 'overdue';
  if (doc.due_date === today) return 'today';
  if (doc.due_date <= addDays(today, soonDays)) return 'soon';
  return 'later';
}

export function matchesStatus(doc, filter) {
  if (!filter || filter === 'any') return true;
  if (filter === 'none') return !doc.letter_status;
  if (filter === 'due') return isOpen(doc);
  return doc.letter_status === filter;
}

// The selected document after a mark was saved (the answer of PUT /letters/status/...): setSelectedDoc(withMark(mark))
export const withMark = (mark) => (d) => (d && d.id === mark.document_id ? { ...d, letter_status: mark.status, due_date: mark.due_date } : d);

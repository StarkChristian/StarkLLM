// The morning brief and the due-date notice (owner 29 Nov). Pure helpers; everything is computed on this PC from the
// engine's letter status (GET /api/v1/letters/brief, /letters/status). The card is on unless the user turns it off;
// the desktop notice is off until the user turns it on in Settings.
import { isoDay } from './letterStatus.js';

export const BRIEF_KEY = 'starkllm_brief_card';          // 'off' hides the card
export const NOTIFY_KEY = 'starkllm_due_notifications';  // 'on' shows desktop notices
export const LAST_KEY = 'starkllm_brief_last';           // the day the card was last closed
export const SINCE_KEY = 'starkllm_brief_since';         // when (UTC ISO): "new documents" are the ones after it
export const NOTIFIED_KEY = 'starkllm_due_notified';     // the day the notice was last shown

function read(storage, key) {
  try { return storage?.getItem(key) ?? null; } catch (_) { return null; }
}

function write(storage, key, value) {
  try { storage?.setItem(key, value); } catch (_) { /* private mode */ }
}

export function briefEnabled(storage) { return read(storage, BRIEF_KEY) !== 'off'; }
export function notificationsEnabled(storage) { return read(storage, NOTIFY_KEY) === 'on'; }
export function setBriefEnabled(storage, on) { write(storage, BRIEF_KEY, on ? 'on' : 'off'); }
export function setNotificationsEnabled(storage, on) { write(storage, NOTIFY_KEY, on ? 'on' : 'off'); }

// The card shows once a day, at the first start of the app that day, while it is switched on
export function shouldShowBrief(storage, today = isoDay()) {
  return briefEnabled(storage) && read(storage, LAST_KEY) !== today;
}

export function closeBrief(storage, today = isoDay(), now = new Date()) {
  write(storage, LAST_KEY, today);
  write(storage, SINCE_KEY, now.toISOString());
}

export function briefSince(storage) { return read(storage, SINCE_KEY); }

export function briefIsEmpty(brief) {
  return !brief || (!brief.overdue?.length && !brief.due?.length && !brief.new_documents?.count && !brief.unfinished_tasks?.count);
}

function nextDay(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return isoDay(new Date(y, m - 1, d + 1));
}

// The desktop notice of the day: how many open letters are overdue, due today and due tomorrow, or null (nothing due,
// notices off, or already shown today). It names no letter: a notice can be seen on a locked screen.
export function dueNotice(statuses, storage, today = isoDay()) {
  if (!notificationsEnabled(storage) || read(storage, NOTIFIED_KEY) === today) return null;
  const open = (statuses || []).filter((s) => s.due_date && s.status !== 'paid' && s.status !== 'replied');
  const tomorrow = nextDay(today);
  const counts = {
    overdue: open.filter((s) => s.due_date < today).length,
    today: open.filter((s) => s.due_date === today).length,
    tomorrow: open.filter((s) => s.due_date === tomorrow).length,
  };
  return counts.overdue + counts.today + counts.tomorrow ? counts : null;
}

export function noticeShown(storage, today = isoDay()) { write(storage, NOTIFIED_KEY, today); }

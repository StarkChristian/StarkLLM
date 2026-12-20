// When a message was written, as the dots of the chat and their list say it (ChatDots.jsx): { day, shortDay, longDay,
// time }, in the calendar and the digits of the interface; empty for a message without a time.
import { t } from '../i18n';
import { day, UI_LOCALE } from './locale';
import { localDay, serverDate } from './time';

export function messageTime(msg, now = new Date()) {
  const raw = msg && (msg.timestamp || msg.created_at);
  const at = raw ? serverDate(raw) : null;
  if (!at || Number.isNaN(at.getTime())) return { day: '', shortDay: '', longDay: '', time: '' };
  const iso = localDay(at);
  const today = iso === localDay(now);
  const year = iso.slice(0, 4) === localDay(now).slice(0, 4) ? {} : { year: 'numeric' };
  return {
    day: iso,
    shortDay: today ? t('Today') : day(iso, { day: 'numeric', month: 'short', ...year }),
    longDay: today ? t('Today') : day(iso, { weekday: 'long', day: 'numeric', month: 'long', ...year }),
    time: at.toLocaleTimeString(UI_LOCALE, { hour: '2-digit', minute: '2-digit' }),
  };
}

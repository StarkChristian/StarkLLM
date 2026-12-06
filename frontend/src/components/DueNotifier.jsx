// The due-date notice (owner 29 Nov): off by default, switched on in Settings, Morning brief. At the start and every
// hour it reads the letter status on this PC and shows one desktop notice a day when letters are overdue, due today or
// due tomorrow. The notice names no letter (it can be seen on a locked screen). Nothing leaves the PC.
import { useEffect } from 'react';
import { t } from '../i18n';
import { dueNotice, noticeShown, notificationsEnabled } from '../utils/morningBrief';

const HOUR = 60 * 60 * 1000;

export function noticeText(c) {
  const parts = [];
  if (c.overdue) parts.push(t('{count} overdue', { count: c.overdue }));
  if (c.today) parts.push(t('{count} due today', { count: c.today }));
  if (c.tomorrow) parts.push(t('{count} due tomorrow', { count: c.tomorrow }));
  return parts.join(' · ');
}

export function showNotice(title, body) {
  if (window.starkllmDesktop?.notify) {
    window.starkllmDesktop.notify(title, body);
    return true;
  }
  if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
    new Notification(title, { body });
    return true;
  }
  return false;
}

export default function DueNotifier({ token }) {
  useEffect(() => {
    if (!token) return undefined;
    const check = async () => {
      if (!notificationsEnabled(localStorage)) return;
      try {
        const res = await fetch('/api/v1/letters/status', { headers: { Authorization: `Bearer ${token}` } });
        if (!res.ok) return;
        const counts = dueNotice(await res.json(), localStorage);
        if (counts && showNotice(t('Letters with a due date'), noticeText(counts))) noticeShown(localStorage);
      } catch (_) { /* the engine is not ready yet: the next check */ }
    };
    check();
    const timer = setInterval(check, HOUR);
    return () => clearInterval(timer);
  }, [token]);
  return null;
}

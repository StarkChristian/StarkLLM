// The dates of the documents list: "Today", "Yesterday", "3 days ago", and the full date and time in the details.
import { t } from '../i18n';
import { serverDate } from './time';
import { UI_LOCALE } from './locale';

export function formatRelativeDate(isoString) {
  if (!isoString) return t('Unknown');
  const date = serverDate(isoString);
  const now = new Date();
  const diffHours = (now - date) / (1000 * 60 * 60);

  if (diffHours < 24) return t('Today');
  if (diffHours < 48) return t('Yesterday');
  return t('{count} days ago', { count: Math.floor(diffHours / 24) });
}

export function formatDateFull(isoString) {
  if (!isoString) return t('Unknown');
  return serverDate(isoString).toLocaleString(UI_LOCALE, {
    dateStyle: 'medium', timeStyle: 'short'
  });
}

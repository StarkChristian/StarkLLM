// Letter status (owner 29 Nov): a small badge in the documents list, and the choice in the document's details.
// The user marks a letter replied, waiting or paid and may give it a due day; the day is shown in the user's calendar
// (Solar Hijri in Persian). Stored on this PC by the engine (PUT /api/v1/letters/status/...).
import React, { useState } from 'react';
import styles from './LetterStatus.module.css';
import { t } from '../i18n';
import { day } from '../utils/locale';
import { LETTER_STATUSES, STATUS_FILTERS, dueState } from '../utils/letterStatus';

export function statusLabel(status) {
  if (status === 'replied') return t('Replied');
  if (status === 'waiting') return t('Waiting');
  if (status === 'paid') return t('Paid');
  return t('No status');
}

// The filter of the documents list: all, one status, no status, or an open due date
export function LetterStatusFilter({ value, onChange }) {
  return (
    <label className={styles.filter}>
      {t('Letter status')}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {STATUS_FILTERS.map((f) => (
          <option key={f} value={f}>
            {f === 'any' ? t('All') : f === 'none' ? t('No status') : f === 'due' ? t('With a due date') : statusLabel(f)}
          </option>
        ))}
      </select>
    </label>
  );
}

export function LetterStatusBadge({ doc }) {
  const due = dueState(doc);
  if (!doc?.letter_status && !doc?.due_date) return null;
  const dueText = doc.due_date
    ? (due === 'overdue' ? t('Overdue since {day}', { day: day(doc.due_date) }) : t('Due {day}', { day: day(doc.due_date) }))
    : '';
  return (
    <span className={styles.badges}>
      {doc.letter_status && <span className={`${styles.badge} ${styles[doc.letter_status]}`}>{statusLabel(doc.letter_status)}</span>}
      {dueText && <span className={`${styles.badge} ${due ? styles[due] : styles.settled}`}>{dueText}</span>}
    </span>
  );
}

export function LetterStatusEditor({ doc, token, onSaved }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const save = async (change) => {
    setBusy(true);
    setError('');
    try {
      const res = await fetch(`/api/v1/letters/status/ws/${doc.id}`, {
        method: 'PUT',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify(change),
      });
      if (!res.ok) throw new Error(String(res.status));
      onSaved?.(await res.json());
    } catch {
      setError(t('The status could not be saved.'));
    }
    setBusy(false);
  };
  return (
    <div className={styles.editor}>
      <label className={styles.field}>
        <span>{t('Letter status')}</span>
        <select value={doc.letter_status || ''} disabled={busy} onChange={(e) => save({ status: e.target.value })}>
          <option value="">{t('No status')}</option>
          {LETTER_STATUSES.map((s) => <option key={s} value={s}>{statusLabel(s)}</option>)}
        </select>
      </label>
      <label className={styles.field}>
        <span>{t('Due date')}</span>
        <input type="date" value={doc.due_date || ''} disabled={busy} onChange={(e) => save({ due_date: e.target.value })} />
      </label>
      {doc.due_date && (
        <span className={styles.shownDay}>{day(doc.due_date)}</span>
      )}
      {doc.due_date && (
        <button type="button" className={styles.clear} disabled={busy} onClick={() => save({ due_date: '' })}>
          {t('Remove due date')}
        </button>
      )}
      {error && <span className={styles.error} role="alert">{error}</span>}
    </div>
  );
}

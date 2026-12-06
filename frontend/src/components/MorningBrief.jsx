// The morning brief (owner 29 Nov): an optional card at the first start of the day with the overdue and soon due
// letters (from the letter status), the documents added since the last brief and unfinished tasks. Computed on this
// PC by the engine (GET /api/v1/letters/brief); days in the user's calendar (Solar Hijri in Persian).
import React, { useEffect, useState } from 'react';
import { Sun, X } from 'lucide-react';
import styles from './MorningBrief.module.css';
import { t } from '../i18n';
import { day } from '../utils/locale';
import { isoDay } from '../utils/letterStatus';
import { shouldShowBrief, closeBrief, briefSince, briefIsEmpty } from '../utils/morningBrief';

function Letters({ title, items, overdue }) {
  if (!items?.length) return null;
  return (
    <section className={styles.part}>
      <h3 className={overdue ? styles.overdue : undefined}>{title}</h3>
      <ul>
        {items.slice(0, 5).map((m) => (
          <li key={`${m.scope}-${m.document_id}`}>
            <span dir="auto" className={styles.name}>{m.filename}</span>
            <span className={styles.day}>{day(m.due_date)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function MorningBrief({ token, onOpenDocuments }) {
  const [brief, setBrief] = useState(null);

  useEffect(() => {
    if (!token || !shouldShowBrief(localStorage)) return;
    const q = new URLSearchParams({ today: isoDay() });
    const since = briefSince(localStorage);
    if (since) q.set('since', since);
    let gone = false;
    fetch(`/api/v1/letters/brief?${q}`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((b) => { if (!gone && b && !briefIsEmpty(b)) setBrief(b); })
      .catch(() => {});
    return () => { gone = true; };
  }, [token]);

  if (!brief) return null;
  const close = () => { closeBrief(localStorage); setBrief(null); };
  const docs = brief.new_documents;
  const tasks = brief.unfinished_tasks;
  return (
    <div className={styles.card} role="region" aria-label={t('Morning brief')}>
      <div className={styles.head}>
        <Sun size={16} />
        <h2>{t('Morning brief')}</h2>
        <span className={styles.today}>{day(brief.today)}</span>
        <button type="button" className={styles.close} onClick={close} aria-label={t('Close')} title={t('Close')}>
          <X size={14} />
        </button>
      </div>
      <div className={styles.parts}>
        <Letters title={t('Overdue ({count})', { count: brief.overdue.length })} items={brief.overdue} overdue />
        <Letters title={t('Due soon ({count})', { count: brief.due.length })} items={brief.due} />
        {docs.count > 0 && (
          <section className={styles.part}>
            <h3>{t('New documents ({count})', { count: docs.count })}</h3>
            <ul>
              {docs.items.map((d) => <li key={d.id}><span dir="auto" className={styles.name}>{d.filename}</span></li>)}
            </ul>
            {onOpenDocuments && (
              <button type="button" className={styles.link} onClick={() => { close(); onOpenDocuments(); }}>{t('Open my documents')}</button>
            )}
          </section>
        )}
        {tasks.count > 0 && (
          <section className={styles.part}>
            <h3>{t('Unfinished tasks ({count})', { count: tasks.count })}</h3>
            <ul>
              {tasks.items.map((task) => (
                <li key={task.id}>
                  <span dir="auto" className={styles.name}>{task.text}</span>
                  {task.due_date && <span className={styles.day}>{day(task.due_date)}</span>}
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
      <p className={styles.note}>{t('Made on this PC. You can turn the brief off in Settings, Morning brief.')}</p>
    </div>
  );
}

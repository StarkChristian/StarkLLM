import React from 'react';
import { X, Sunrise } from 'lucide-react';
import styles from './MorningBriefCard.module.css';
import { t } from '../i18n';
import { day } from '../utils/locale';

// The morning brief (docs/design/safe-agent.md section 8): deadlines that passed, deadlines soon, hints and new
// letters, from GET /api/v1/brief. It only reads: it prepares nothing, sends nothing, and uses no AI model, no memory
// and no internet. A passed day is never shown as if there were still time.
const TITLES = {
  overdue: () => t('The day has passed'),
  due_soon: () => t('Due soon'),
  hint: () => t('Worth a look'),
  new_documents: () => t('New letters'),
};

// note_key of the brief: an app label t() translates; the one of a new letter is named here so it is in every language
const NOTES = {
  'New letter': () => t('New letter'),
  // the hint kinds of line M (#1024) shown with the deadline labels the app already has
  notice_ahead: () => t('Last day to give notice'),
  objection_ahead: () => t('Objection deadline'),
  payment_ahead: () => t('Payment'),
  appointment_ahead: () => t('Appointment'),
  overdue: () => t('Deadline'),
};
const note = (key) => (Object.prototype.hasOwnProperty.call(NOTES, key) ? NOTES[key]() : t(key));

function when(item) {
  if (!item || !item.date) return '';
  const d = day(item.date);
  if (typeof item.days !== 'number') return d;
  if (item.days < 0) return t('{date}, passed', { date: d });
  if (item.days === 0) return t('{date}, today', { date: d });
  return d;
}

export default function MorningBriefCard({ sections, onClose, onOpenDocument }) {
  return (
    <section className={styles.card} aria-labelledby="morning-brief-title">
      <div className={styles.head}>
        <Sunrise size={18} aria-hidden="true" />
        <h2 id="morning-brief-title" className={styles.title}>{t('Morning brief')}</h2>
        <button type="button" className={styles.close} onClick={onClose} aria-label={t('Close the morning brief')}><X size={16} /></button>
      </div>
      {sections.length === 0 && <p className={styles.muted}>{t('Nothing is due and no new letters came in.')}</p>}
      {sections.map((s) => (
        <div key={s.kind} className={styles.section}>
          <h3 className={styles.sectionTitle}>
            {s.known ? TITLES[s.kind]() : t('More')}
            <span className={styles.count}>{s.count}</span>
          </h3>
          <ul className={styles.items}>
            {s.items.map((it, i) => (
              <li key={it.id || i} className={s.kind === 'overdue' ? styles.passed : undefined}>
                <bdi dir="auto" className={styles.itemTitle}>{it.title || (it.source && it.source.filename) || ''}</bdi>
                {it.note_key && <span className={styles.note}>{note(it.note_key)}</span>}
                {when(it) && <span className={styles.when}>{when(it)}</span>}
                {onOpenDocument && it.source && it.source.document_id && (
                  <button type="button" className={styles.link} onClick={() => onOpenDocument(it.source)}>{t('Open')}</button>
                )}
              </li>
            ))}
          </ul>
          {s.count > s.items.length && <p className={styles.muted}>{t('{count} more', { count: s.count - s.items.length })}</p>}
        </div>
      ))}
      <p className={styles.footer}>{t('Used: deadlines and new letters on this computer. Not used: memory, the internet, an AI model.')}</p>
    </section>
  );
}

import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { indexUnreadable } from '../utils/indexState';
import { t } from '../i18n';
import styles from './IndexProblem.module.css';

// The search index could not be read: a list without dates must not look like "nothing due". `index` comes with the
// answers of /dashboard/home, /inbox and /deadlines.
export default function IndexProblem({ index }) {
  if (!indexUnreadable(index)) return null;
  return (
    <div className={styles.box} role="alert">
      <AlertTriangle size={18} className={styles.icon} aria-hidden="true" />
      <div>
        <strong>{t('StarkLLM could not read its search index')}</strong>
        <p className={styles.text}>{t('The dates of some documents are missing here, so this list is not complete. Your documents are still on this PC. Close StarkLLM completely and open it again. If this message stays, restore a backup (Settings > Backup & Restore).')}</p>
      </div>
    </div>
  );
}

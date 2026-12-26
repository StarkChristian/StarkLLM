import React from 'react';
import { AlertTriangle, Info } from 'lucide-react';
import { indexRepaired, indexUnreadable } from '../utils/indexState';
import { t } from '../i18n';
import styles from './IndexProblem.module.css';

// The search index could not be read: a list without dates must not look like "nothing due". `index` comes with the
// answers of /dashboard/home, /inbox and /deadlines.
export default function IndexProblem({ index }) {
  const repaired = indexRepaired(index);
  if (!indexUnreadable(index)) return repaired ? <Repaired repaired={repaired} /> : null;
  return (
    <div className={styles.box} role="alert">
      <AlertTriangle size={18} className={styles.icon} aria-hidden="true" />
      <div>
        <strong>{t('StarkLLM could not read its search index')}</strong>
        <p className={styles.text}>{t('The dates of some documents are missing here, so this list is not complete. Your documents are still on this computer. Close StarkLLM completely and open it again. If this message stays, restore a backup (Settings > Backup & Restore).')}</p>
      </div>
    </div>
  );
}

// It was damaged and has been built again: what is complete, and what is still on its way.
function Repaired({ repaired }) {
  return (
    <div className={styles.box} role="status">
      <Info size={18} className={styles.icon} aria-hidden="true" />
      <div>
        <strong>{repaired.read_again ? t('StarkLLM is reading your documents again') : t('StarkLLM repaired its search index')}</strong>
        <p className={styles.text}>
          {repaired.read_again
            ? t('Its search index was damaged and parts of it could not be read. The damaged index is kept on this computer for 30 days. Lists and answers are complete again when all documents have been read.')
            : t('It was damaged, probably because the computer or StarkLLM was stopped while it was being saved. Your documents and their text are complete.')}
        </p>
        {repaired.waiting > 0 && <p className={styles.text}>{t('{count} passages are still being prepared in the background. Until then, search finds them only by their words.', { count: repaired.waiting })}</p>}
        {repaired.read_again && <p className={styles.text}>{t('Some saved memories may be missing. If you have a backup, it brings them back (Settings > Backup & Restore).')}</p>}
      </div>
    </div>
  );
}

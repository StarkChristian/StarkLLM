// "To the newest": shown over the end of the conversation while the reader is further up (hooks/useChatFollow.js)
import React from 'react';
import { ArrowDown } from 'lucide-react';
import styles from './NewestButton.module.css';
import { t } from '../i18n';

export default function NewestButton({ onClick }) {
  return (
    <div className={styles.place}>
      <button type="button" className={styles.button} onClick={onClick}>
        <ArrowDown size={16} aria-hidden="true" />
        <span>{t('To the newest')}</span>
      </button>
    </div>
  );
}

import React from 'react';
import { EyeOff } from 'lucide-react';
import styles from './TemporaryChat.module.css';
import { t } from '../i18n';

// A temporary chat (utils/temporaryChat.js). The switch stands on the start page of a new, empty chat; once the first
// question is asked, the chat stays what it is and the note above the chat says so.
export function TemporarySwitch({ on, busy, onToggle }) {
  return (
    <div className={styles.switchRow}>
      <button
        type="button"
        role="switch"
        aria-checked={on ? 'true' : 'false'}
        disabled={busy}
        className={`${styles.switch} ${on ? styles.on : ''}`}
        onClick={() => onToggle(!on)}
      >
        <EyeOff size={15} aria-hidden="true" />
        <span>{t('Temporary chat')}</span>
        <span className={styles.knob} aria-hidden="true" />
      </button>
      <p className={styles.hint}>{on
        ? t('This chat is not saved and nothing of it is remembered. It disappears when you close it.')
        : t('Turn on for a chat that is not saved and disappears when you close it.')}</p>
    </div>
  );
}

export function TemporaryBanner() {
  return (
    <div className={styles.banner} role="note">
      <EyeOff size={15} aria-hidden="true" />
      <span>{t('Temporary chat: not saved, not remembered. It disappears when you close it.')}</span>
    </div>
  );
}

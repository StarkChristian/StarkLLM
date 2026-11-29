import React from 'react';
import { Globe, Square, ArrowRight } from 'lucide-react';
import styles from './WebTaskBanner.module.css';
import { t } from '../i18n';
import { webTaskElsewhere } from '../utils/webTask';

// A web task that runs or waits in another chat: shown above every other chat with 'Stop' (and the way back to its
// chat), so a task left with 'New chat' can always be ended (2.7.0 rc2 §51).
export default function WebTaskBanner({ task, stray, activeChatId, onOpen, onStop }) {
  const shown = webTaskElsewhere({ task, stray, activeChatId });
  if (!shown) return null;
  const text = shown.stray ? t('A web task is still running.')
    : shown.waiting ? t('A web task in another chat is waiting for your answer.')
      : t('A web task is running in another chat.');
  return (
    <div className={styles.banner} role='status'>
      <Globe size={14} />
      <span className={styles.text}>{text}</span>
      {shown.chatId != null && onOpen && (
        <button type='button' className={styles.button} onClick={() => onOpen(shown.chatId)}>
          <ArrowRight size={13} /> {t('Go to the web task')}
        </button>
      )}
      <button type='button' className={`${styles.button} ${styles.stop}`} onClick={onStop}>
        <Square size={12} /> {t('Stop the web task')}
      </button>
    </div>
  );
}

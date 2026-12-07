import React from 'react';
import { Globe, Square, ArrowRight, SquareTerminal } from 'lucide-react';
import styles from './WebTaskBanner.module.css';
import { t } from '../i18n';
import { webTaskElsewhere } from '../utils/webTask';

// A web task that runs or waits in another chat: shown above every other chat with 'Stop' (and the way back to its
// chat), so a task left with 'New chat' can always be ended (2.7.0 rc2 §51). A terminal task uses the same runner
// and is named as one (2.7.0 rc4 §53: a waiting terminal change was called a web task).
export default function WebTaskBanner({ task, stray, activeChatId, onOpen, onStop }) {
  const shown = webTaskElsewhere({ task, stray, activeChatId });
  if (!shown) return null;
  const terminal = shown.terminal;
  const text = shown.stray ? t('A web task is still running.')
    : terminal
      ? (shown.waiting ? t('A terminal task in another chat is waiting for your answer.') : t('A terminal task is running in another chat.'))
      : shown.waiting ? t('A web task in another chat is waiting for your answer.')
        : t('A web task is running in another chat.');
  const Icon = terminal ? SquareTerminal : Globe;
  return (
    <div className={styles.banner} role='status'>
      <Icon size={14} />
      <span className={styles.text}>{text}</span>
      {shown.chatId != null && onOpen && (
        <button type='button' className={styles.button} onClick={() => onOpen(shown.chatId)}>
          <ArrowRight size={13} /> {terminal ? t('Go to the terminal task') : t('Go to the web task')}
        </button>
      )}
      <button type='button' className={`${styles.button} ${styles.stop}`} onClick={onStop}>
        <Square size={12} /> {terminal ? t('Stop the terminal task') : t('Stop the web task')}
      </button>
    </div>
  );
}

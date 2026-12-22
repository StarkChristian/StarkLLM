import React, { useId } from 'react';
import { Globe } from 'lucide-react';
import { useToast } from './Toast';
import { webTaskBridge } from '../utils/webTask';
import { browserButtonState } from '../utils/browserButton';
import { t } from '../i18n';
import styles from './BrowserButton.module.css';

// "Open the browser" above the menu (#696, draft B): Lucy's browser window for the user's own use, always in the same
// place. It says when Lucy waits for the user; the question itself is answered in the chat only. Fully offline it stays
// and says why it is off. Where web tasks do not exist (macOS today, the Docker version, a browser) it is not shown.
export default function BrowserButton({ offline = false, task = null }) {
  const toast = useToast();
  const noteId = useId();
  const state = browserButtonState({ bridge: webTaskBridge(), offline, task });
  if (state === 'none') return null;
  const off = state === 'offline';
  const failed = () => toast.error(t('The browser window did not open. Please try again.'));
  const open = async () => {
    if (off) return;
    try {
      const r = await webTaskBridge().openBrowser();
      if (!r || r.error) failed();
    } catch { failed(); }
  };
  return (
    <div className={styles.box}>
      {/* aria-disabled, not disabled: it can still be reached with Tab, so a screen reader reads why it is off */}
      <button type="button" className={styles.button} onClick={open} aria-disabled={off || undefined} aria-describedby={state === 'ready' ? undefined : noteId} data-state={state}>
        <Globe size={19} aria-hidden="true" className={styles.icon} />
        <span className={styles.label}>{t('Open the browser')}</span>
        {state === 'needs-you' && <span className={styles.needs} aria-hidden="true"><i className={styles.dot} />{t('Needs you')}</span>}
      </button>
      <p id={noteId} role="status" className={state === 'ready' ? styles.none : styles.note}>
        {off ? t('The browser is off because StarkLLM is fully offline. To use it, choose “{mode}” at the top of the window.', { mode: t('Connected') })
          : state === 'needs-you' ? t('Lucy needs you. Her question is in the chat.') : ''}
      </p>
    </div>
  );
}

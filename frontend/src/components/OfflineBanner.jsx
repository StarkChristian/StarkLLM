import React from 'react';
import { WifiOff, Lock } from 'lucide-react';
import styles from './OfflineBanner.module.css';
import { t } from '../i18n';

// What the privacy switch of the top bar (PrivacySwitch.jsx) means while it is not "Connected", above the chat.
export default function OfflineBanner({ offline, level }) {
  if (!offline) return null;
  const confidential = level === 'confidential';
  return (
    <div className={styles.banner} role="status">
      {confidential ? <Lock size={14} /> : <WifiOff size={14} />}
      <span>
        {confidential
          ? t('Confidential: StarkLLM sends nothing out of this computer. No internet, no phone link, no tool servers, no web tasks, and StarkLLM copies nothing to the clipboard.')
          : t('Fully offline: StarkLLM makes no connection to the internet. Only the AI engine on this computer is used.')}
      </span>
    </div>
  );
}

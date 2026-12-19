// The switch for "Your answer is ready" (utils/answerReady.js), in Settings › Chat; only in the desktop app.
import React, { useState } from 'react';
import styles from './ChatSettings.module.css';
import { t } from '../i18n';
import { LONG_MS, noticeBridge, noticeOn, setNoticeOn } from '../utils/answerReady';

export default function AnswerNotice() {
  const [on, setOn] = useState(() => noticeOn());
  if (!noticeBridge()) return null;
  return (
    <label className={styles.row} data-setting="answer-notice">
      <input type="checkbox" checked={on} onChange={(e) => { setNoticeOn(e.target.checked); setOn(e.target.checked); }} />
      <span>
        <strong>{t('Tell me when an answer is ready')}</strong>
        <small>{t('A short notice of your computer when an answer took longer than {seconds} seconds and StarkLLM is not in front. It never shows your question or the answer.', { seconds: String(LONG_MS / 1000) })}</small>
      </span>
    </label>
  );
}

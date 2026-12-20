import React, { useSyncExternalStore } from 'react';
import { Bell } from 'lucide-react';
import styles from './InputBar.module.css';
import { t } from '../i18n';
import { answerNotice, noticeQuestion } from '../utils/answerReady';

// On a Mac, once, in the chat whose answer took long: may StarkLLM tell when an answer is ready? After "Yes" macOS asks
// for its permission (utils/answerReady.js). Later: Settings, Answers.
export default function NoticeQuestion({ chatId }) {
  const place = useSyncExternalStore(noticeQuestion.subscribe, noticeQuestion.get);
  if (!place || place.chatId !== chatId) return null;
  return (
    <div className={styles.languageQuestion} role="group" aria-labelledby="notice-question">
      <strong id="notice-question" className={styles.languageTitle}><Bell size={18} aria-hidden="true" /> {t('Shall StarkLLM tell you when an answer is ready?')}</strong>
      <p>{t('This answer took a while. With a notice you can do something else until the next one is there. Your Mac then asks once for permission.')}</p>
      <div className={styles.languageAnswers}>
        <button type="button" className={styles.languageSave} onClick={() => answerNotice(true)}>{t('Yes, tell me')}</button>
        <button type="button" onClick={() => answerNotice(false)}>{t('No, thanks')}</button>
      </div>
    </div>
  );
}

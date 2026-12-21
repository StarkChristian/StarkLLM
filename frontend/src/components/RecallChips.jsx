import React, { useState } from 'react';
import { History } from 'lucide-react';
import styles from './ChatArea.module.css';
import { t } from '../i18n';
import { day } from '../utils/locale';
import { shownChatTitle } from '../utils/givenNames';
import { useToast } from './Toast';

// Memory step 2: the earlier chats an answer quoted ("From the chat “Landlord letter”, 3 Nov 2026"; a click opens the
// chat), and the one-time offer to look into earlier chats when the user asked about one while it is off.

export function RecallChips({ chats, onOpenChat }) {
  return chats.map((c) => (
    <button
      key={c.id}
      type="button"
      className={`${styles.sourceGroup} ${styles.memorySource}`}
      title={`${t('A passage of an earlier chat this answer used. Click to open the chat.')}\n${c.text}`}
      onClick={() => onOpenChat && onOpenChat(c.chatId)}
      disabled={!onOpenChat}
    >
      <History size={11} className={styles.sourceIcon} />
      <span>{t('From the chat “{chat}”, {date}', { chat: shownChatTitle(c.title, t), date: c.date ? day(c.date, { dateStyle: 'medium' }) : '' })}</span>
    </button>
  ));
}

export function RecallOffer({ workspaceId, token }) {
  const toast = useToast();
  const [gone, setGone] = useState(false);
  if (gone || !workspaceId || !token) return null;
  const turnOn = async () => {
    setGone(true);
    try {
      const r = await fetch(`/api/v1/chat/memory/${workspaceId}/settings`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ recall: true }),
      });
      if (!r.ok) throw new Error(String(r.status));
      toast.success(t('StarkLLM now looks into your earlier chats in this workspace. Please ask your question again.'));
    } catch {
      setGone(false);
      toast.error(t('The setting could not be saved.'));
    }
  };
  return (
    <div className={styles.answerEnd} role="note" data-testid="recall-offer">
      <div>{t('StarkLLM can look into your earlier chats in this workspace to answer questions like this one. It only reads your own chats on this computer, and you can switch it off at any time.')}</div>
      <div className={styles.compareButtons}>
        <button type="button" className={styles.comparePrimary} onClick={turnOn}>{t('Turn on')}</button>
        <button type="button" onClick={() => setGone(true)}>{t('No, thanks')}</button>
      </div>
    </div>
  );
}

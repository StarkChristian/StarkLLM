// Lucy suggests a new chat with a summary when a chat gets long (roadmap after 2.9.0; utils/longChatHint.js): a calm
// line at the end of the chat with two buttons, at most once per chat, never while an answer is written. The new chat
// starts with the summary of this one (api/chat_context.py) and shows where it came from, with a way back.
import React, { useEffect, useState } from 'react';
import { Layers } from 'lucide-react';
import styles from './ChatMemory.module.css';
import { t } from '../i18n';
import { isHidden } from '../utils/lucy';
import { continuedFrom, markSeen, offerNewChat, seenChats } from '../utils/longChatHint';

function LucyFace() {
  if (isHidden()) return <Layers size={13} aria-hidden="true" />;
  return <img src="/lucy-avatar.svg" alt="" width="20" height="20" draggable="false" />;
}

export function LongChatOffer({ memory, chatId, isGenerating }) {
  const id = Number(chatId);
  const [shownIn, setShownIn] = useState(null);
  const offer = offerNewChat(memory.ctx, { chatId: id, generating: isGenerating, seen: seenChats() });
  useEffect(() => {
    if (offer) { markSeen(id); setShownIn(id); }
  }, [offer, id]);
  useEffect(() => { if (isGenerating) setShownIn(null); }, [isGenerating]); // a new question: the offer is gone for good
  if (shownIn !== id || isGenerating) return null;
  return (
    <div className={styles.divider} role="note" data-long-chat-offer="">
      <LucyFace />
      <span>{t('This chat is getting long. A new chat that starts with a summary of it often answers better.')}</span>
      <button type="button" disabled={memory.busy} onClick={async () => { setShownIn(null); await memory.newChat(); }}>
        {t('Start a new chat with a summary')}
      </button>
      <button type="button" onClick={() => setShownIn(null)}>{t('Not now')}</button>
    </div>
  );
}

export function ContinuedNote({ memory, onOpenChat }) {
  const start = continuedFrom(memory.ctx);
  if (!start) return null;
  return (
    <div className={styles.divider} role="note" data-continued-chat="">
      <Layers size={13} aria-hidden="true" />
      <span>{start.from
        ? t('This chat continues “{title}”. The AI starts with its summary.', { title: start.from.title || t('New Chat') })
        : t('This chat starts with the summary of an earlier chat.')}</span>
      <button type="button" onClick={() => memory.setOpen(true)}>{t('Show summary')}</button>
      {start.from && onOpenChat && (
        <button type="button" onClick={() => onOpenChat(start.from.id)}>{t('Open the earlier chat')}</button>
      )}
    </div>
  );
}

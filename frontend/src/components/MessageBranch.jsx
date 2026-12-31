// "Rewind to here" and "New chat from here" under a message (hooks/useChatRewind.js), and the note with "Undo" after a
// rewind. A menu button like "Save this answer": opens by click or keyboard, arrows move, Escape closes.
import React, { useEffect, useRef, useState } from 'react';
import { GitBranch, History, Undo2 } from 'lucide-react';
import styles from './ChatArea.module.css';
import HintButton from './HoverHint';
import { t } from '../i18n';
import { menuKeys } from '../utils/menuKeys';
import { opensDown } from '../utils/menuPlace';

export function BranchMenu({ index, isQuestion, onRewind, onFork }) {
  const [open, setOpen] = useState(false);
  const [down, setDown] = useState(false);   // too little room above (the first answer of a chat): open downwards
  const menuRef = useRef(null);
  useEffect(() => {
    if (!open || !menuRef.current) return undefined;
    const first = menuRef.current.querySelector('[role="menuitem"]');
    if (first) first.focus();
    const away = (e) => { if (menuRef.current && !menuRef.current.parentElement.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', away);
    return () => document.removeEventListener('mousedown', away);
  }, [open]);
  const pick = (action) => { setOpen(false); action(index); };
  return (
    <span style={{ position: 'relative', display: 'inline-flex' }}>
      <HintButton
        className={styles.actionBtn}
        onClick={(e) => { setDown(opensDown(e.currentTarget, 90)); setOpen(!open); }}
        name={t('Go back or start a new chat from here')}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <History size={14} />
      </HintButton>
      {open && (
        <span ref={menuRef} className={`${styles.answerExportMenu} ${down ? styles.answerMenuDown : ''}`} role="menu" aria-label={t('Go back or start a new chat from here')}
          onKeyDown={(e) => menuKeys(e, () => setOpen(false))}>
          <button role="menuitem" onClick={() => pick(onRewind)}
            title={isQuestion ? t('Removes this question and everything after it. The question comes back into the message box, so you can change it. You can undo this.')
              : t('Removes everything after this answer. You can undo this.')}>
            <Undo2 size={13} aria-hidden="true" /> {t('Rewind to here')}
          </button>
          <button role="menuitem" onClick={() => pick(onFork)} title={t('Starts a new chat with the messages up to here. This chat stays as it is.')}>
            <GitBranch size={13} aria-hidden="true" /> {t('New chat from here')}
          </button>
        </span>
      )}
    </span>
  );
}

export function RewindNote({ onUndo }) {
  return (
    <div className={styles.answerEnd} role="note">
      <span>{t('Some messages were removed here. They are in the trash.')}</span>{' '}
      <button type="button" className={styles.chatRetryBtn} onClick={onUndo}>
        <Undo2 size={12} aria-hidden="true" /> {t('Bring them back')}
      </button>
    </div>
  );
}

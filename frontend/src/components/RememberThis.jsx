import React, { useEffect, useState } from 'react';
import { X, BrainCircuit, Check, AlertTriangle } from 'lucide-react';
import styles from './MemoryManager.module.css';
import { t } from '../i18n';
import { useEscape } from '../utils/useEscape';
import { sendMemoryText, rememberText, rememberPlan, MEMORY_MAX_CHARS } from '../utils/memory';
import { useSecretSaveAsk } from './SecretSaveAsk';
import { rejectionText } from '../utils/memoryTexts';

// "Remember this" on a message: the user sees the text, may shorten or change it, and saves it with a click. An answer
// can repeat documents, web pages or mail, so the window says so; the engine refuses text that addresses an AI, and a
// password, PIN, code, card number or IBAN is saved only after the user answered a question with yes. In a workspace
// with memory off (the default of a new one) the window says that no answer uses the fact and offers to turn memory
// on; it stays off unless the user ticks that.
export default function RememberThis({ msg, workspaceId: openIn, chatId: openChat, token, onClose, onSaved }) {
  useEscape(onClose, true);
  // the workspace and chat of the message when "Remember this" was clicked: if another chat is opened while the window
  // is open (Ctrl+K search), the fact still goes with its message, and the switch shown is that workspace's
  const [{ workspaceId, chatId }] = useState(() => ({ workspaceId: openIn, chatId: openChat }));
  const [text, setText] = useState(() => rememberText(msg.content));
  const [saving, setSaving] = useState(false);
  const [warning, setWarning] = useState(null);
  const [askSecret, secretDialog] = useSecretSaveAsk();
  const [switches, setSwitches] = useState(null);   // as the engine reports them; null: not known
  const [turnOn, setTurnOn] = useState(false);
  const settingsUrl = `/api/v1/chat/memory/${workspaceId}/settings`;
  useEffect(() => {
    if (!workspaceId) return undefined;
    let gone = false;
    fetch(settingsUrl, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null)).then((d) => { if (!gone) setSwitches(d); }).catch(() => {});
    return () => { gone = true; };
  }, [workspaceId, settingsUrl, token]);
  const plan = rememberPlan(switches, turnOn);

  const save = async (e) => {
    e.preventDefault();
    if (!text.trim() || !workspaceId) return;
    setSaving(true);
    setWarning(null);
    try {
      if (plan.turnOnFirst) {
        const on = await fetch(settingsUrl, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
          body: JSON.stringify({ memory: true }),
        });
        if (!on.ok) { setWarning(t('The setting could not be saved.')); return; }
        setSwitches(await on.json().catch(() => ({ memory: true })));
      }
      const body = { content: text.trim() };
      if (chatId) {
        body.chat_id = Number(chatId);
        if (msg.id && Number.isInteger(Number(msg.id))) body.message_id = Number(msg.id);
        body.from_role = msg.role === 'assistant' ? 'assistant' : 'user';
      }
      const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` };
      const out = await sendMemoryText(fetch, `/api/v1/chat/memory/${workspaceId}`, { method: 'POST', headers }, body, askSecret);
      if (out.saved) {
        if (onSaved) onSaved(out.saved);
        onClose();
        return;
      }
      if (out.cancelled) return; // "Do not save": the window stays open with the text, nothing was saved
      setWarning(rejectionText(out.code));
    } catch {
      setWarning(rejectionText(null));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={styles.overlay}>
      <form className={`${styles.modal} ${styles.rememberModal}`} onSubmit={save} role="dialog" aria-modal="true" aria-label={t('Remember this')}>
        <div className={styles.header}>
          <div className={styles.titleArea}>
            <BrainCircuit size={22} className={styles.icon} />
            <h2>{t('Remember this')}</h2>
          </div>
          <button type="button" className={styles.closeBtn} onClick={onClose} title={t('Close')}>
            <X size={20} />
          </button>
        </div>
        <div className={styles.description}>
          {plan.off
            ? t('Check or shorten the text. It is kept in the memory of this workspace, and you can change or delete it there at any time.')
            : t('Check or shorten the text. StarkLLM will use it in later chats of this workspace, and you can change or delete it in the memory at any time.')}
        </div>
        {plan.off && (
          <div className={styles.notice} role="note">
            <p>{t('Memory is off in this workspace: no answer uses this fact until you turn it on.')}</p>
            <label>
              <input type="checkbox" checked={turnOn} onChange={(e) => setTurnOn(e.target.checked)} />{' '}
              {t('Also turn on memory in this workspace')}
            </label>
          </div>
        )}
        {msg.role === 'assistant' && (
          <div className={styles.notice}>
            {t('This text comes from an answer. Answers can repeat documents, web pages or mail: keep only what you know is true.')}
          </div>
        )}
        <div className={styles.editArea}>
          <textarea
            className={styles.editInput}
            value={text}
            maxLength={MEMORY_MAX_CHARS}
            onChange={(e) => { setText(e.target.value); setWarning(null); }}
            aria-label={t('Remember this')}
            rows={5}
            autoFocus
          />
        </div>
        {warning && (
          <div className={styles.warning} role="alert">
            <AlertTriangle size={16} className={styles.warningIcon} />
            <span>{warning}</span>
          </div>
        )}
        <div className={styles.footer}>
          <button type="button" className={styles.secondaryBtn} onClick={onClose}>{t('Cancel')}</button>
          <button type="submit" className={styles.addBtn} disabled={saving || !text.trim()}>
            <Check size={14} /> {t('Save to memory')}
          </button>
        </div>
      </form>
      {secretDialog}
    </div>
  );
}

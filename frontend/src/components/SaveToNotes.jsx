import React, { useEffect, useState } from 'react';
import { X, NotebookPen, Loader, FilePlus, CalendarPlus, AlertTriangle } from 'lucide-react';
import styles from './MemoryManager.module.css';
import { t } from '../i18n';
import { useEscape } from '../utils/useEscape';
import { NOTE_MAX_CHARS, noteTitleFrom } from '../utils/noteVaults';
import { vaultErrorText } from './NoteVaults';

// "Save to Obsidian" under an answer: the user sees the text and the title, may change them, and chooses a new note or
// today's daily note. Nothing is written before that click (backend: api/note_vaults.py).
export default function SaveToNotes({ msg, token, onClose, onSaved }) {
  useEscape(onClose, true);
  const [vaults, setVaults] = useState(null);
  const [vaultId, setVaultId] = useState('');
  const [title, setTitle] = useState(() => noteTitleFrom(msg.content));
  const [text, setText] = useState(() => String(msg.content || '').slice(0, NOTE_MAX_CHARS));
  const [busy, setBusy] = useState(null);
  const [problem, setProblem] = useState(null);

  useEffect(() => {
    fetch('/api/v1/note-vaults/', { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : []))
      .then((list) => { setVaults(list); if (list[0]) setVaultId(String(list[0].id)); })
      .catch(() => setVaults([]));
  }, [token]);

  const save = async (where) => {
    if (!text.trim() || !vaultId) return;
    setBusy(where);
    setProblem(null);
    try {
      const res = await fetch(`/api/v1/note-vaults/${vaultId}/${where === 'daily' ? 'daily' : 'notes'}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(where === 'daily' ? { text } : { text, title }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(vaultErrorText(body.detail) || t('The note could not be saved.'));
      onSaved && onSaved(body.path);
      onClose();
    } catch (err) {
      setProblem(err.message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className={styles.overlay}>
      <div className={`${styles.modal} ${styles.rememberModal}`} role="dialog" aria-modal="true" aria-label={t('Save to Obsidian')}>
        <div className={styles.header}>
          <div className={styles.titleArea}>
            <NotebookPen size={22} className={styles.icon} />
            <h2>{t('Save to Obsidian')}</h2>
          </div>
          <button type="button" className={styles.closeBtn} onClick={onClose} title={t('Close')}>
            <X size={20} />
          </button>
        </div>
        {vaults === null && <div className={styles.description}><Loader size={16} className="spinner" /></div>}
        {vaults && vaults.length === 0 && (
          <div className={styles.description}>{t('Connect your Obsidian vault in Settings > Notes apps first.')}</div>
        )}
        {vaults && vaults.length > 0 && (
          <>
            {msg.role === 'assistant' && (
              <div className={styles.notice}>
                {t('This text comes from an answer. Answers can repeat documents, web pages or mail: keep only what you know is true.')}
              </div>
            )}
            <div className={styles.editArea}>
              {vaults.length > 1 && (
                <select className={styles.editInput} value={vaultId} onChange={(e) => setVaultId(e.target.value)} aria-label={t('Vault')}>
                  {vaults.map((v) => <option key={v.id} value={String(v.id)}>{v.name}</option>)}
                </select>
              )}
              <input className={styles.editInput} value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)}
                aria-label={t('Title of the note')} placeholder={t('Title of the note')} />
              <textarea className={styles.editInput} value={text} maxLength={NOTE_MAX_CHARS} rows={8}
                onChange={(e) => { setText(e.target.value); setProblem(null); }} aria-label={t('Save to Obsidian')} />
            </div>
            {problem && (
              <div className={styles.warning} role="alert">
                <AlertTriangle size={16} className={styles.warningIcon} />
                <span>{problem}</span>
              </div>
            )}
            <div className={styles.footer}>
              <button type="button" className={styles.secondaryBtn} disabled={busy !== null || !text.trim()} onClick={() => save('daily')}>
                {busy === 'daily' ? <Loader size={14} className="spinner" /> : <CalendarPlus size={14} />} {t("Add to today's daily note")}
              </button>
              <button type="button" className={styles.addBtn} disabled={busy !== null || !text.trim()} onClick={() => save('note')}>
                {busy === 'note' ? <Loader size={14} className="spinner" /> : <FilePlus size={14} />} {t('Save as a new note')}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

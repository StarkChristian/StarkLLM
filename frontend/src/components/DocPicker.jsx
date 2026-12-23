import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { FolderOpen, X, Check, FileText } from 'lucide-react';
import DialogBox from './DialogBox';
import modal from './SummaryModal.module.css';
import styles from './DocPicker.module.css';
import { t } from '../i18n';
import { UI_LOCALE } from '../utils/locale';
import { serverDate } from '../utils/time';
import { MAX_PICKED, pickable, inboxInfo, toggle, moveIndex } from '../utils/docPicker';

// "+" > "From my documents" (utils/docPicker.js): pick letters that are already in the workspace and attach them to the
// next question, like an upload. A search over file name, sender and date; the list is a listbox with several
// choices: arrows move, Enter or Space picks, Tab reaches "Attach". The search box keeps the focus while the arrows
// move (aria-activedescendant), so the user can type and pick without leaving it. Names and senders are isolated
// (<bdi>), the layout uses logical sides, so it reads right to left in Arabic and Persian.
const fmtDay = (iso) => {
  if (!iso) return '';
  const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T12:00:00`) : serverDate(iso);
  return d && !Number.isNaN(d.getTime()) ? d.toLocaleDateString(UI_LOCALE) : '';
};

export default function DocPicker({ documents, workspaceId, getHeaders, onAttach, onClose }) {
  const [query, setQuery] = useState('');
  const [picked, setPicked] = useState([]);
  const [active, setActive] = useState(0);
  const [info, setInfo] = useState({});
  const listRef = useRef(null);
  const id = useId();

  // sender and letter date where StarkLLM found them (the inbox); the list does not wait for them
  useEffect(() => {
    let gone = false;
    fetch('/api/v1/dashboard/inbox', { headers: getHeaders ? getHeaders() : {} })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => { if (!gone && data) setInfo(inboxInfo(data, workspaceId)); })
      .catch(() => {});
    return () => { gone = true; };
  }, [workspaceId]); // eslint-disable-line react-hooks/exhaustive-deps

  const rows = useMemo(() => pickable(documents, query, info), [documents, query, info]);
  const anyReady = useMemo(() => pickable(documents, '', {}).length > 0, [documents]);
  useEffect(() => { setActive((a) => Math.min(a, Math.max(0, rows.length - 1))); }, [rows.length]);
  useEffect(() => {
    const el = listRef.current?.querySelector(`[data-index="${active}"]`);
    if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest' });
  }, [active]);

  const pick = (docId) => setPicked((p) => toggle(p, docId));
  const keys = (e, fromSearch) => {
    const next = moveIndex(e.key, active, rows.length);
    if (next !== null && !(fromSearch && (e.key === 'Home' || e.key === 'End'))) { e.preventDefault(); setActive(next); return; }
    if ((e.key === 'Enter' || (!fromSearch && e.key === ' ')) && rows[active]) { e.preventDefault(); pick(rows[active].id); }
  };
  const attach = () => {
    const chosen = picked.map((p) => (documents || []).find((d) => d.id === p)).filter(Boolean);
    if (chosen.length) onAttach(chosen);
  };
  const optionId = (i) => `${id}o${i}`;
  const full = picked.length >= MAX_PICKED;

  return (
    <div className={modal.backdrop} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <DialogBox className={modal.modal} onClose={onClose} labelledBy={`${id}t`}>
        <div className={modal.header}>
          <div className={modal.headerLeft}>
            <div className={modal.headerIcon}><FolderOpen size={16} aria-hidden="true" /></div>
            <div>
              <h3 id={`${id}t`} className={modal.title}>{t('Attach from my documents')}</h3>
              <p id={`${id}h`} className={modal.subtitle}>{t('Only for your next question. You can pick up to {count}.', { count: MAX_PICKED })}</p>
            </div>
          </div>
          <button type="button" className={modal.closeBtn} onClick={onClose} aria-label={t('Close')} title={t('Close')}><X size={16} /></button>
        </div>
        <div className={modal.body}>
          <input
            type="search"
            className={styles.search}
            dir="auto"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setActive(0); }}
            onKeyDown={(e) => keys(e, true)}
            placeholder={t('Search by name, sender or date')}
            aria-label={t('Search by name, sender or date')}
            aria-controls={`${id}l`}
            aria-activedescendant={rows.length ? optionId(active) : undefined}
            aria-describedby={`${id}h`}
            autoFocus
          />
          {rows.length ? (
            <ul id={`${id}l`} ref={listRef} role="listbox" aria-multiselectable="true" aria-label={t('Your documents')}
              tabIndex={0} className={styles.list} onKeyDown={(e) => keys(e, false)} aria-activedescendant={optionId(active)}>
              {rows.map((d, i) => {
                const on = picked.includes(d.id);
                const more = info[d.id] || {};
                const when = more.date ? fmtDay(more.date) : '';
                const added = !when && d.created_at ? t('Added {date}', { date: fmtDay(d.created_at) }) : '';
                return (
                  <li key={d.id} id={optionId(i)} data-index={i} role="option" aria-selected={on}
                    aria-disabled={!on && full ? true : undefined}
                    className={`${styles.row} ${i === active ? styles.active : ''} ${on ? styles.on : ''}`}
                    onMouseDown={(e) => e.preventDefault()} onClick={() => { setActive(i); pick(d.id); }}>
                    <span className={styles.box} aria-hidden="true">{on ? <Check size={14} /> : null}</span>
                    <FileText size={16} className={styles.icon} aria-hidden="true" />
                    <span className={styles.text}>
                      <bdi className={styles.name}>{d.filename}</bdi>
                      {(more.sender || when || added) && (
                        <span className={styles.meta}>
                          {more.sender && <bdi>{more.sender}</bdi>}
                          {more.sender && (when || added) && <span aria-hidden="true"> · </span>}
                          {when || added}
                        </span>
                      )}
                    </span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className={styles.empty} role="status">{anyReady ? t('No document fits this search.') : t('No read documents in this workspace yet.')}</p>
          )}
          <div className={styles.actions}>
            <span className="sr-only" role="status" aria-live="polite">{t('{count} picked', { count: picked.length })}</span>
            <button type="button" onClick={onClose}>{t('Cancel')}</button>
            <button type="button" className={styles.primary} disabled={!picked.length} onClick={attach}>
              {t('Attach ({count})', { count: picked.length })}
            </button>
          </div>
        </div>
      </DialogBox>
    </div>
  );
}

// A line of the chat (ChatArea.jsx, StartPage.jsx): a letter attached from the documents ("Remove" takes it off the
// next question; gone once the question is sent), or a file that was already in the documents, with the offer to attach the one that is there.
// actions: { onAttachExisting(doc), onRemovePicked(id) }
export function AttachLine({ msg, actions }) {
  const a = actions || {};
  if (msg.attachExisting && a.onAttachExisting) {
    return (
      <span className={styles.chipLine}>
        <span>{msg.content}</span>
        <button type="button" className={styles.chipButton} onClick={() => a.onAttachExisting(msg.attachExisting)}>
          {t('Attach the existing one to this question')}
        </button>
      </span>
    );
  }
  if (Number.isInteger(msg.pickedDocId) && !msg.pickedSent && a.onRemovePicked) {
    return (
      <span className={styles.chipLine}>
        <span>{msg.content}</span>
        <button type="button" className={styles.chipButton} onClick={() => a.onRemovePicked(msg.pickedDocId)}
          aria-label={t('Do not attach {name}', { name: msg.pickedName || '' })}>
          {t('Remove')}
        </button>
      </span>
    );
  }
  return msg.content;
}

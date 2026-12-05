import React, { useCallback, useEffect, useState } from 'react';
import { Undo2 } from 'lucide-react';
import { t } from '../i18n';
import { api } from '../api/client';
import { contextSummaryUrl, contextUrl, meterView } from '../utils/contextMeter';
import styles from './ContextMeter.module.css';

// The context meter of a chat: how full the AI model's memory for this chat was in the last answer, and whether older
// messages are summarised for the AI (backend services/chat_summary.py), with the summary to read and to undo.
export default function ContextMeter({ chatId, token, isGenerating = false }) {
  const [state, setState] = useState(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    if (!chatId) return;
    try {
      setState(await api.get(contextUrl(chatId), { token }));
    } catch (e) {
      // the meter is extra: without it the chat works as before
    }
  }, [chatId, token]);

  useEffect(() => { setState(null); setOpen(false); setError(''); }, [chatId]);

  // after each answer; and once more a little later, when the summary made in the background may be there
  useEffect(() => {
    if (isGenerating) return undefined;
    load();
    const later = setTimeout(load, 15000);
    return () => clearTimeout(later);
  }, [isGenerating, load]);

  const change = async (call, failed) => {
    setBusy(true);
    setError('');
    try {
      setState(await call());
    } catch (e) {
      if (e && e.status !== 401) setError(failed);
    } finally {
      setBusy(false);
    }
  };
  const summariseNow = () => {
    let model = null;
    try { model = localStorage.getItem('starkllm_model_name') || null; } catch (e) { /* no storage */ }
    return change(() => api.post(contextSummaryUrl(chatId), { model }, { token }), t('The summary could not be made.'));
  };
  const undo = () => change(() => api.del(contextSummaryUrl(chatId), { token }), t('The summary could not be undone.'));

  const view = meterView(state, { generating: isGenerating });
  if (!chatId || !view) return null;
  return (
    <div className={styles.meter} data-level={view.level}>
      {view.percent !== null && (
        <div className={styles.row} title={t('How full the AI model\'s memory for this chat was in the last answer. When it fills up, StarkLLM summarises older messages for the AI; they stay here for you.')}>
          <span>{t('Conversation memory: {percent} % full', { percent: view.percent })}</span>
          <span className={styles.bar} role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={view.percent} aria-label={t('Conversation memory')}>
            <span className={styles.fill} style={{ inlineSize: `${view.percent}%` }} />
          </span>
          {view.offerSummary && (
            <button type="button" className={styles.link} onClick={summariseNow} disabled={busy}>
              {t('Summarise earlier messages now')}
            </button>
          )}
        </div>
      )}
      {view.summary && (
        <div className={styles.summary}>
          <span>{t('Earlier messages are summarised for the AI ({count}). They are still here for you.', { count: view.folded })}</span>
          <button type="button" className={styles.link} onClick={() => setOpen(!open)} aria-expanded={open}>
            {open ? t('Hide summary') : t('Show summary')}
          </button>
          <button type="button" className={styles.link} onClick={undo} disabled={busy}>
            <Undo2 size={12} /> {t('Undo summary')}
          </button>
          {open && <div className={styles.text} dir="auto">{view.summary}</div>}
        </div>
      )}
      {error && <span className={styles.error} role="alert">{error}</span>}
    </div>
  );
}

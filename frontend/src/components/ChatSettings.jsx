// Settings > Chat (2.8.1, proposal P5): how StarkLLM keeps a long chat within what the AI reads at once. Automatic
// summary on or off, the fill level that starts it, how many of the newest turns always stay word for word, and the
// context size of the current model (within what the engine allows on this PC). Engine: services/chat_settings.py.
import React, { useEffect, useState } from 'react';
import { Layers } from 'lucide-react';
import styles from './ChatSettings.module.css';
import AnswerNotice from './AnswerNotice';
import HelpButton from './HelpButton';
import { useToast } from './Toast';
import { t } from '../i18n';
import { count } from '../utils/locale';
import { modelSettings, withContextSize } from '../utils/chatMemory';

export default function ChatSettings({ token, currentModel }) {
  const toast = useToast();
  const [prefs, setPrefs] = useState(null);
  const [limit, setLimit] = useState(null);
  const [size, setSize] = useState('');
  const [busy, setBusy] = useState(false);
  const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` };

  useEffect(() => {
    fetch('/api/v1/chat/settings', { headers }).then((r) => (r.ok ? r.json() : null)).then((d) => d && setPrefs(d))
      .catch(() => toast.error(t('The chat settings could not be loaded.')));
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!currentModel) { setLimit(null); return; }
    const { provider, base_url: baseUrl } = modelSettings(window.localStorage);
    const q = new URLSearchParams({ model: currentModel, provider: provider || 'ollama', ...(baseUrl ? { base_url: baseUrl } : {}) });
    fetch(`/api/v1/chat/settings/context-size?${q}`, { headers }).then((r) => (r.ok ? r.json() : null))
      .then((d) => { setLimit(d); setSize(d && d.chosen ? String(d.chosen) : ''); }).catch(() => setLimit(null));
  }, [token, currentModel]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!prefs) return null;
  const set = (key, value) => setPrefs({ ...prefs, [key]: value });
  const save = async (next) => {
    setBusy(true);
    try {
      const r = await fetch('/api/v1/chat/settings', { method: 'PUT', headers, body: JSON.stringify(next) });
      if (!r.ok) throw new Error(String(r.status));
      setPrefs({ ...prefs, ...(await r.json()) });
      toast.success(t('Saved. It applies from the next question on.'));
    } catch {
      toast.error(t('The chat settings could not be saved. Please try again in a moment.'));
    } finally {
      setBusy(false);
    }
  };
  const [low, high] = (prefs.limits && prefs.limits.trigger_percent) || [50, 95];
  const others = Object.entries(prefs.context_sizes || {}).filter(([m]) => m !== currentModel);

  return (
    <div className={styles.page}>
      <div className={styles.head}>
        <h3><Layers size={18} aria-hidden="true" /> {t('Chat')}</h3>
        <HelpButton topic="chat-memory#settings" />
      </div>
      <p className={styles.hint}>{t('How StarkLLM keeps a long chat within what the AI can read at once. Your messages always stay in the chat.')}</p>

      <label className={styles.row}>
        <input type="checkbox" checked={prefs.auto_summary} onChange={(e) => set('auto_summary', e.target.checked)} />
        <span>
          <strong>{t('Summarize long chats automatically')}</strong>
          <small>{t('When the conversation memory gets full, StarkLLM writes a summary of the older part for the AI.')}</small>
        </span>
      </label>

      <label className={styles.field}>
        <strong>{t('Summarize when the memory is {percent} % full', { percent: prefs.trigger_percent })}</strong>
        <input type="range" min={low} max={high} step={5} value={prefs.trigger_percent} disabled={!prefs.auto_summary}
          onChange={(e) => set('trigger_percent', Number(e.target.value))} />
        <small>{t('Lower: summaries come earlier and more often. Higher: the AI reads more of the chat word for word, with less room to spare.')}</small>
      </label>

      <label className={styles.field}>
        <strong>{t('Newest turns always kept word for word')}</strong>
        <input type="number" min={1} max={10} value={prefs.keep_turns} onChange={(e) => set('keep_turns', Number(e.target.value))} />
        <small>{t('A turn is one question and its answer. These are never summarized or shortened.')}</small>
      </label>

      {currentModel && limit && (
        <label className={styles.field}>
          <strong>{t('Context size for {model}', { model: currentModel })}</strong>
          <input type="number" min={limit.min} max={limit.max} step={1024} value={size} placeholder={t('Automatic')}
            onChange={(e) => setSize(e.target.value)} />
          <small>{t('This PC allows up to {max} tokens for this model. Larger means the AI reads more at once, but needs more memory and answers more slowly. Empty: automatic.', { max: count(limit.max) })}</small>
        </label>
      )}
      {others.length > 0 && (
        <ul className={styles.sizes} aria-label={t('Context sizes of other models')}>
          {others.map(([m, n]) => (
            <li key={m}><bdi>{m}</bdi>: {count(Number(n))}
              <button type="button" onClick={() => set('context_sizes', withContextSize(prefs.context_sizes, m, null))}>{t('Remove')}</button></li>
          ))}
        </ul>
      )}

      <button type="button" className={styles.save} disabled={busy}
        onClick={() => save({ ...prefs, context_sizes: withContextSize(prefs.context_sizes, currentModel, size) })}>{t('Save')}</button>
      <AnswerNotice />
    </div>
  );
}

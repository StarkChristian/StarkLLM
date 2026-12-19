import React, { useEffect, useState } from 'react';
import { Mic, Loader, Lock, Trash2 } from 'lucide-react';
import styles from './Settings.module.css';
import { useToast } from './Toast';
import { t, language } from '../i18n';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { languageLabel } from '../utils/dictation';

// "Languages I speak" (Settings, Language): dictation chooses among these. Stored in the engine's database on this
// PC as language codes and counters (backend/app/services/dictation.py), never sound or text.
export default function DictationLanguages({ token }) {
  const toast = useToast();
  const headers = { Authorization: `Bearer ${token}` };
  const ui = language();
  const [state, setState] = useState(null);
  const [busy, setBusy] = useState(false);

  const call = async (method, path, body, failed) => {
    setBusy(true);
    try {
      const res = await fetch(`/api/v1/voice/${path}${path.includes('?') ? '&' : '?'}ui_language=${encodeURIComponent(ui)}`, {
        method,
        headers: body ? { ...headers, 'Content-Type': 'application/json' } : headers,
        body: body ? JSON.stringify(body) : undefined,
      });
      if (!res.ok) throw new Error(String(res.status));
      setState(await res.json());
    } catch (_) {
      toast.error(failed);
      setState((s) => s || { languages: [ui], proposed: [], supported: [], model: 'base', failed: true });
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => { call('GET', 'languages', null, t('Your languages could not be loaded.')); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (!state) return <div className={styles.panel}><Loader size={18} className="spinner" /></div>;

  const mine = state.languages || [];
  const save = (languages) => call('PUT', 'languages', { languages }, t('Your languages could not be saved.'));
  const toggle = (code) => {
    if (mine.includes(code)) {
      if (mine.length === 1) { toast.info(t('At least one language is needed.')); return; }
      save(mine.filter((c) => c !== code));
    } else {
      save([...mine, code]);
    }
  };
  const app = SUPPORTED_LANGUAGES.map((l) => l.code);
  const shown = [...app, ...mine.filter((c) => !app.includes(c))];
  const others = (state.supported || []).filter((c) => !shown.includes(c))
    .map((c) => [c, languageLabel(c, ui)]).sort((a, b) => a[1].localeCompare(b[1], ui));

  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <Mic size={18} />
        <h2>{t('Languages I speak')}</h2>
      </div>
      <p className={styles.hint}>{t('Dictation chooses among these languages. With one language it is always that one; with several, StarkLLM recognises which one you are speaking, and offers the other one when it is not sure.')}</p>
      {!state.chosen && <p className={styles.hint}>{t('Until you choose, the language of the app is used.')}</p>}

      {(state.proposed || []).map((code) => (
        <p className={styles.hint} key={code} role="status">
          {t('You often dictate in {language}. Add it to your languages?', { language: languageLabel(code, ui) })}{' '}
          <button type="button" className="btn-secondary" disabled={busy}
            onClick={() => call('POST', 'languages/proposal', { language: code, accept: true, ui_language: ui }, t('Your languages could not be saved.'))}>{t('Add')}</button>{' '}
          <button type="button" className="btn-secondary" disabled={busy}
            onClick={() => call('POST', 'languages/proposal', { language: code, accept: false, ui_language: ui }, t('Your languages could not be saved.'))}>{t('No, thanks')}</button>
        </p>
      ))}

      <div className={styles.form} role="group" aria-label={t('Languages I speak')}>
        {shown.map((code) => (
          <label key={code} className={styles.label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <input type="checkbox" checked={mine.includes(code)} disabled={busy || state.failed} onChange={() => toggle(code)} />
            <bdi>{languageLabel(code, ui)}</bdi>
          </label>
        ))}
        {others.length > 0 && (
          <select className="input-field" value="" disabled={busy || state.failed} aria-label={t('Add another language…')}
            onChange={(e) => { if (e.target.value) save([...mine, e.target.value]); }}>
            <option value="">{t('Add another language…')}</option>
            {others.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
          </select>
        )}
      </div>

      {state.large_available && (
        <div className={styles.formGroup}>
          <label className={styles.label} htmlFor="dictation-model">{t('Speech model for dictation')}</label>
          <select id="dictation-model" className="input-field" value={state.model || 'base'} disabled={busy}
            onChange={(e) => call('PUT', 'languages', { model: e.target.value }, t('Your languages could not be saved.'))}>
            <option value="base">{t('Standard (fast)')}</option>
            <option value="large">{t('More exact, slower (the large speech model that is already on this PC)')}</option>
          </select>
        </div>
      )}

      <p className={styles.hint}><Lock size={12} /> {t('Stored only on this PC: language codes and counters, never sound or text. A recording stays in memory for at most two minutes, so that it can be written down again in another language, and is never saved.')}</p>
      <button type="button" className="btn-secondary" disabled={busy || state.failed}
        onClick={() => call('DELETE', 'languages', null, t('Your languages could not be saved.'))}>
        <Trash2 size={14} /> {t('Forget my languages')}
      </button>
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { Mic, Loader, Lock, Trash2 } from 'lucide-react';
import styles from './Settings.module.css';
import { useToast } from './Toast';
import { t, language } from '../i18n';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { languageLabel } from '../utils/dictation';
import { liveTextEnabled, setLiveTextEnabled } from '../utils/liveSegments';
import { TalkSettings } from './TalkOptions';
import SpeechPacks from './SpeechPacks';

const MODEL_NAMES = () => ({
  base: t('Standard: small and fast'),
  small: t('Medium: fewer mistakes, a little slower'),
  large: t('Large: the fewest mistakes, slow on most computers'),
});

// The speech model for dictation: which one is used, and a larger one with its size. Nothing is fetched by itself.
function SpeechModel({ state, busy, headers, onChoose, onFetched }) {
  const toast = useToast();
  const [download, setDownload] = useState(state.models?.download);
  const running = download?.state === 'running';
  useEffect(() => {
    if (!running) return undefined;
    const timer = setInterval(async () => {
      try {
        const r = await fetch('/api/v1/voice/progress', { headers });
        if (!r.ok) return;
        const now = (await r.json()).download;
        setDownload(now);
        if (now?.state === 'done') onFetched();
        if (now?.state === 'failed') toast.error(t('The speech model could not be fetched. Please try again later.'));
      } catch { /* asked again in a second */ }
    }, 1000);
    return () => clearInterval(timer);
  }, [running]); // eslint-disable-line react-hooks/exhaustive-deps
  const choices = state.models?.choices || [];
  if (!choices.length) return null;
  const names = MODEL_NAMES();
  const get = async (model) => {
    try {
      const r = await fetch('/api/v1/voice/model/download', { method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify({ model }) });
      if (r.status === 409) { toast.info(t('StarkLLM is offline. Allow the internet for the download, then try again.')); return; }
      if (!r.ok) throw new Error(String(r.status));
      setDownload((await r.json()).download);
    } catch {
      toast.error(t('The speech model could not be fetched. Please try again later.'));
    }
  };
  return (
    <div className={styles.formGroup}>
      <label className={styles.label} htmlFor="dictation-model">{t('Speech model for dictation')}</label>
      <select id="dictation-model" className="input-field" value={state.model || 'auto'} disabled={busy} onChange={(e) => onChoose(e.target.value)}>
        <option value="auto">{t('Automatic: the best one on this computer that is quick enough')}</option>
        {choices.filter((c) => c.here || c.model === 'base').map((c) => <option key={c.model} value={c.model}>{names[c.model]}</option>)}
      </select>
      {state.models.poor && <p className={styles.hint}>{t('With the current speech model, StarkLLM makes many mistakes in {language}.', { language: languageLabel(state.models.poor, language()) })}</p>}
      {running ? (
        <p className={styles.hint} role="status">{t('The speech model is being fetched once: {done} of {size} MB', { done: download.received_mb, size: download.size_mb })}</p>
      ) : choices.filter((c) => !c.here).map((c) => (
        <p className={styles.hint} key={c.model}>
          {names[c.model]}{' '}
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => get(c.model)}>
            {t('Fetch it now ({size} MB)', { size: c.size_mb })}
          </button>
          {!c.quick && <> {t('Probably too slow on this computer.')}</>}
        </p>
      ))}
    </div>
  );
}

// "Languages I speak" (Settings, Look and language): dictation chooses among these. Stored in the engine's database on this
// PC as language codes and counters (backend/app/services/dictation.py), never sound or text.
export default function DictationLanguages({ token }) {
  const toast = useToast();
  const headers = { Authorization: `Bearer ${token}` };
  const ui = language();
  const [state, setState] = useState(null);
  const [busy, setBusy] = useState(false);
  const [liveOn, setLiveOn] = useState(() => liveTextEnabled());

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
    } catch {
      toast.error(failed);
      setState((s) => s || { languages: [ui], proposed: [], supported: [], model: 'auto', failed: true });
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
      <p className={styles.hint}>{t('Dictation chooses among these languages. With one language it is always that one; with several, StarkLLM recognises which one you are speaking, and offers the others after each dictation.')}</p>
      {!state.chosen && <p className={styles.hint}>{t('Until you choose, StarkLLM expects the language of the app, the languages and keyboards set up in this computer, and those of your recent chat messages.')}</p>}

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
          <label key={code} className={styles.label} style={{ display: 'flex', alignItems: 'center', gap: 8, textTransform: 'none' }}>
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

      <SpeechModel state={state} busy={busy} headers={headers}
        onChoose={(model) => call('PUT', 'languages', { model }, t('Your languages could not be saved.'))}
        onFetched={() => call('GET', 'languages', null, t('Your languages could not be loaded.'))} />

      <label className={styles.label} style={{ display: 'flex', alignItems: 'center', gap: 8, textTransform: 'none' }}>
        <input type="checkbox" checked={liveOn} onChange={(e) => { setLiveTextEnabled(e.target.checked); setLiveOn(e.target.checked); }} />
        {t('Show the words while I speak')}
      </label>
      <p className={styles.hint}>{t('Your words appear while you speak. When you stop, the whole recording is written down once more with the speech model you chose, and that text goes into the message box.')}</p>

      {/* the options of Talk mode, the same as in the "Talk settings" popover of the Talk strip (TalkOptions.jsx) */}
      {/* 2.11: the TinyASR speech packs, only where this StarkLLM can use them (SpeechPacks.jsx) */}
      <SpeechPacks token={token} />

      <h3 className={styles.label}>{t('Talk settings')}</h3>
      <TalkSettings />

      <p className={styles.hint}><Lock size={12} /> {t('Stored only on this computer: language codes and counters, never sound or text. A recording stays in memory for at most two minutes, so that it can be written down again in another language, and is never saved.')}</p>
      <button type="button" className="btn-secondary" disabled={busy || state.failed}
        onClick={() => call('DELETE', 'languages', null, t('Your languages could not be saved.'))}>
        <Trash2 size={14} /> {t('Forget my languages')}
      </button>
    </div>
  );
}

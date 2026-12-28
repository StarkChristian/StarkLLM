import React, { useEffect, useState } from 'react';
import { CheckCircle, Download, Loader, Trash2, Volume2 } from 'lucide-react';
import styles from './Settings.module.css';
import SystemVoiceHint from './SystemVoiceHint';
import { useVoicePackages } from '../hooks/useVoicePackages';
import { listVoices, localVoice } from '../utils/speech';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { downloadPercent, megabytes } from '../utils/documentHealth';
import { UI_LOCALE } from '../utils/locale';
import { languageName } from '../i18n/locales';
import { language, t } from '../i18n';

// Settings > Look and language > Reading aloud: the voice of each language for reading answers aloud. The language of the app comes first, the
// others are in a list that opens. Nothing is fetched by itself.
export default function VoicePackages({ token }) {
  const { state, busy, failure, install, remove } = useVoicePackages(token);
  const [system, setSystem] = useState([]);
  useEffect(() => { listVoices(window.speechSynthesis).then(setSystem); }, []);
  if (!state) return null;

  const row = (code) => {
    const pack = state.packages.find((p) => p.language === code);
    const percent = downloadPercent(pack?.download);
    const size = pack && megabytes(pack.size, UI_LOCALE);
    const name = languageName(code, language());
    return (
      <li key={code} style={{ padding: '10px 0', borderTop: '1px solid var(--border-subtle)' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
          <strong style={{ flex: '1 1 8em' }}><bdi>{name}</bdi></strong>
          {pack?.installed && <span className={styles.panelDesc}><CheckCircle size={14} aria-hidden="true" /> {pack.removable ? t('On this computer ({size})', { size }) : t('Came with StarkLLM')}</span>}
          {pack?.removable && state.can_manage && (
            <button type="button" className="btn-secondary" disabled={busy} aria-label={`${t('Remove')}: ${name}`} onClick={() => remove(code)}><Trash2 size={14} /> {t('Remove')}</button>
          )}
          {percent != null && <span className={styles.panelDesc} role="status"><Loader size={14} className="spinner" aria-hidden="true" /> {t('Downloading... {percent} % of {size}', { percent, size })}</span>}
          {pack && !pack.installed && percent == null && state.can_manage && (
            <button type="button" className="btn-secondary" disabled={busy || state.offline} aria-label={`${t('Download ({size})', { size })}: ${name}`} onClick={() => install(code)}><Download size={14} /> {t('Download ({size})', { size })}</button>
          )}
        </div>
        {!pack?.installed && localVoice(system, code) && <p className={styles.hint}>{t('Your computer has a voice for this language.')}</p>}
        {!pack && !localVoice(system, code) && <p className={styles.hint}>{t('There is no good voice for this language yet that StarkLLM may use.')} <SystemVoiceHint language={code} /></p>}
        {pack && <p className={styles.hint} style={{ margin: 0 }}><bdi dir="ltr"><a href={pack.card} target="_blank" rel="noreferrer" style={{ color: 'inherit', textDecoration: 'underline' }}>{pack.credit}</a> · {pack.licence}</bdi></p>}
        {pack?.download.state === 'failed' && <p className={styles.hint} role="alert">{t('The download did not work: {error}', { error: pack.download.error })}</p>}
      </li>
    );
  };
  const codes = SUPPORTED_LANGUAGES.map((l) => l.code);
  const list = { listStyle: 'none', margin: 0, padding: 0 };
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <Volume2 size={24} className={styles.panelIcon} />
        <h2>{t('Reading aloud')}</h2>
      </div>
      <p className={styles.panelDesc}>{t('Each language has its own voice. StarkLLM fetches a voice only when you click, reads with it without the internet, and you can remove it again here.')}</p>
      {state.offline && <p className={styles.panelDesc}>{t('StarkLLM is offline, so the voice cannot be fetched now.')}</p>}
      {!state.can_manage && <p className={styles.panelDesc}>{t('Ask the owner of this computer (an administrator account) to download this.')}</p>}
      {failure && <p className={styles.panelDesc} role="alert">{t('The download did not work: {error}', { error: failure })}</p>}
      <ul style={list}>{row(language())}</ul>
      <details>
        <summary style={{ cursor: 'pointer', padding: '8px 0' }}>{t('Other languages')}</summary>
        <ul style={list}>{codes.filter((c) => c !== language()).map(row)}</ul>
      </details>
    </div>
  );
}

import React from 'react';
import { CheckCircle, Download, Loader, Trash2 } from 'lucide-react';
import styles from './Settings.module.css';
import { useSpeechPacks } from '../hooks/useSpeechPacks';
import PackCredits from './PackCredits';
import { downloadPercent, megabytes } from '../utils/documentHealth';
import { UI_LOCALE } from '../utils/locale';
import { languageName } from '../i18n/locales';
import { language, t } from '../i18n';

// Settings > Look and language > Languages > Understanding speech (DictationLanguages.jsx), 2.11: the TinyASR speech
// packs, each with its languages and size, fetched and removed here, and the credits of the packs and their training
// data. Not shown when this StarkLLM cannot use speech packs. Nothing is fetched by itself.
export default function SpeechPacks({ token }) {
  const { state, busy, failure, install, remove } = useSpeechPacks(token);
  if (!state?.library || !state.packs?.length) return null;

  const row = (pack) => {
    const percent = downloadPercent(pack.download);
    const size = megabytes(pack.size, UI_LOCALE);
    const name = pack.languages.map((code) => languageName(code, language())).join(', ');
    return (
      <li key={pack.pack} style={{ padding: '10px 0', borderTop: '1px solid var(--border-subtle)' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
          <strong style={{ flex: '1 1 8em' }}><bdi>{name}</bdi></strong>
          {pack.here && <span className={styles.panelDesc}><CheckCircle size={14} aria-hidden="true" /> {t('On this computer ({size})', { size })}</span>}
          {pack.here && state.can_manage && (
            <button type="button" className="btn-secondary" disabled={busy} aria-label={`${t('Remove')}: ${name}`} onClick={() => remove(pack.pack)}><Trash2 size={14} /> {t('Remove')}</button>
          )}
          {percent != null && <span className={styles.panelDesc} role="status"><Loader size={14} className="spinner" aria-hidden="true" /> {t('Downloading... {percent} % of {size}', { percent, size })}</span>}
          {!pack.here && percent == null && state.can_manage && (
            <button type="button" className="btn-secondary" disabled={busy || state.offline} aria-label={`${t('Download ({size})', { size })}: ${name}`} onClick={() => install(pack.pack)}><Download size={14} /> {t('Download ({size})', { size })}</button>
          )}
        </div>
        {pack.download?.state === 'failed' && <p className={styles.hint} role="alert">{t('The download did not work: {error}', { error: pack.download.error })}</p>}
      </li>
    );
  };
  return (
    <section aria-labelledby="speech-packs-heading">
      <h3 id="speech-packs-heading" className={styles.label}>{t('Speech packs')}</h3>
      <p className={styles.hint}>{t('A speech pack writes down what you say in its languages, often better than the speech model, and works without the internet. StarkLLM fetches one only when you click, and you can remove it again here.')}</p>
      {state.offline && <p className={styles.hint}>{t('StarkLLM is offline, so the speech pack cannot be fetched now.')}</p>}
      {!state.can_manage && <p className={styles.hint}>{t('Ask the owner of this computer (an administrator account) to download this.')}</p>}
      {failure && <p className={styles.hint} role="alert">{t('The download did not work: {error}', { error: failure })}</p>}
      <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>{state.packs.map(row)}</ul>
      {state.credits?.length > 0 && <p className={styles.hint} style={{ margin: 0 }}><PackCredits credits={state.credits} /></p>}
    </section>
  );
}

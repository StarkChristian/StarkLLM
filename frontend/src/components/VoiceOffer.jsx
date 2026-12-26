import React, { useEffect, useRef } from 'react';
import { Download, Loader, Volume2, X } from 'lucide-react';
import styles from './VoiceOffer.module.css';
import SystemVoiceHint from './SystemVoiceHint';
import { useVoicePackages } from '../hooks/useVoicePackages';
import { UNKNOWN } from '../utils/speech';
import { downloadPercent, megabytes } from '../utils/documentHealth';
import { isolate } from '../utils/bidi';
import { UI_LOCALE } from '../utils/locale';
import { languageName } from '../i18n/locales';
import { language, t } from '../i18n';

// Under an answer that cannot be read aloud: which voice is missing, and what the user can do. offer: { language,
// system } from hooks/useReadAloud.js. Nothing is fetched before the click on the button that shows the size.
export default function VoiceOffer({ offer, token, onClose, onReady }) {
  const { state, busy, failure, install } = useVoicePackages(token);
  const waiting = useRef(false);
  const pack = state?.packages.find((p) => p.language === offer.language);
  const percent = downloadPercent(pack?.download);
  useEffect(() => {
    if (percent != null) waiting.current = true;
    else if (waiting.current && pack?.installed) { waiting.current = false; onReady(''); }
  }, [percent, pack?.installed]); // eslint-disable-line react-hooks/exhaustive-deps
  // under a long answer the note would open below the edge of the window, and the button seems to do nothing
  const box = useRef(null);
  const known = Boolean(state);
  useEffect(() => { box.current?.scrollIntoView({ block: 'nearest' }); }, [known]);
  if (!state) return null;

  const name = { language: isolate(languageName(offer.language, language())) };
  const size = pack && megabytes(pack.size, UI_LOCALE);
  const error = failure || (pack?.download.state === 'failed' && pack.download.error);
  return (
    <div ref={box} className={styles.box} role="status">
      <div className={styles.text}>
        {offer.language === UNKNOWN && <p>{t('StarkLLM does not know the language of this text, so it does not read it aloud.')}</p>}
        {offer.language !== UNKNOWN && pack && <p>{t('There is no voice for {language} on this computer yet.', name)}</p>}
        {offer.language !== UNKNOWN && !pack && (
          <p>{t('StarkLLM has no voice for {language} yet, so it does not read this aloud.', name)}{' '}
            <SystemVoiceHint language={offer.language} /></p>
        )}
        {percent != null && <p><Loader size={14} className="spinner" aria-hidden="true" /> {t('Downloading... {percent} % of {size}', { percent, size })}</p>}
        {pack && percent == null && <p>{t('The voice is fetched once and then reads aloud without the internet.')}</p>}
        {pack && percent == null && state.offline && <p>{t('StarkLLM is offline, so the voice cannot be fetched now.')}</p>}
        {pack && !state.can_manage && <p>{t('Ask the owner of this computer (an administrator account) to download this.')}</p>}
        {error && <p role="alert">{t('The download did not work: {error}', { error })}</p>}
        {percent == null && (pack || offer.system) && (
          <div className={styles.buttons}>
            {pack && state.can_manage && (
              <button type="button" className={styles.primary} disabled={busy || state.offline} onClick={() => install(offer.language)}>
                <Download size={15} aria-hidden="true" /> {t('Download ({size})', { size })}
              </button>
            )}
            {offer.system && (
              <button type="button" onClick={() => onReady('system')}>
                <Volume2 size={15} aria-hidden="true" /> {t("Use this computer's voice")}
              </button>
            )}
          </div>
        )}
      </div>
      <button type="button" className={styles.close} onClick={onClose} title={t('Close')} aria-label={t('Close')}><X size={14} /></button>
    </div>
  );
}

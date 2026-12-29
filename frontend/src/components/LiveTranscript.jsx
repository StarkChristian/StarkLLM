import React from 'react';
import { t } from '../i18n';
import { liveParts, liveDirection } from '../utils/liveSegments';
import styles from './LiveTranscript.module.css';

// The words heard so far while dictating (hooks/useLiveDictation.js), above the message box: committed words in the
// normal colour, the words that may still change muted. Never inside the box, so it does not fight the typing there.
// Not read aloud while it is shown: the microphone is open then and would hear the screen reader's voice; the result
// goes into the message box, or in Talk mode is said once when it is written down.
export default function LiveTranscript({ live }) {
  if (!live || live.error) return null;
  const { committed, partial, gap } = liveParts(live);
  if (!committed && !partial && !live.lagging) return null;
  return (
    <div className={styles.live} role="region" aria-label={t('Heard so far')}>
      <p className={styles.text} dir={liveDirection(live)} aria-live="off">
        {committed && <bdi className={styles.committed}>{committed}</bdi>}
        {gap && ' '}
        {/* the partial words are not read aloud on every change: only what is committed */}
        {partial && <bdi className={styles.partial} aria-hidden="true">{partial}</bdi>}
      </p>
      {live.lagging && <p className={styles.note}>{t('Writing slower than you speak…')}</p>}
    </div>
  );
}

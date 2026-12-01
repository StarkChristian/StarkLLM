import React, { useEffect, useState } from 'react';
import { ScanSearch } from 'lucide-react';
import styles from './Settings.module.css';
import { useToast } from './Toast';
import { stateKey } from '../utils/secondReader';
import { isolate } from '../utils/bidi';
import { t } from '../i18n';

// Settings > Second reader: whether the AI model on this PC reads letters too (engine: services/second_reader_worker.py).
// One setting for this PC, changed by its owner; everyone sees what it is doing.
const MODES = [
  ['auto', t('Automatic (recommended)'), t('Only with a suitable AI model and while this PC is fast enough for it.')],
  ['on', t('Always'), t('With any AI model for chatting on this PC, also when it takes long.')],
  ['off', t('Off'), t('Letters are read by the fixed rules alone.')],
];

const STATE_TEXT = {
  off: () => t('The second reader is off.'),
  no_model_none: () => t('No AI model for chatting is installed on this PC, so letters are read by the rules alone.'),
  no_model_small: () => t('The AI model on this PC is small, so it is not used automatically. Choose "Always" to use it anyway.'),
  no_model_slow: () => t('This PC would need minutes for each letter, so the second reader is not used automatically. Choose "Always" to use it anyway.'),
  no_model_memory: () => t('The AI model on this PC does not fit into its memory, so letters are read by the rules alone.'),
  slow: () => t('Reading took too long on this PC, so the second reader paused itself. Choose "Always" to use it anyway.'),
  budget: () => t('It has read enough letters for today and goes on tomorrow.'),
  reading_with: (info) => t('Letters are read with {model}.', { model: isolate(info.model) }),
};

export default function SecondReaderSettings({ token }) {
  const toast = useToast();
  const [info, setInfo] = useState(null);
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

  const load = async () => {
    try {
      const res = await fetch('/api/v1/second-reader', { headers });
      if (!res.ok) throw new Error(String(res.status));
      setInfo(await res.json());
    } catch (_) {
      setInfo(null);
    }
  };
  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async (change) => {
    try {
      const res = await fetch('/api/v1/second-reader', { method: 'PUT', headers, body: JSON.stringify(change) });
      if (!res.ok) throw new Error(String(res.status));
      setInfo(await res.json());
    } catch (_) {
      toast.error(t('The setting could not be saved.'));
    }
  };

  if (!info) return null;
  const locked = info.can_manage === false;
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <ScanSearch size={18} />
        <h2>{t('Second reader for letters')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('StarkLLM reads letters with fixed rules. The second reader lets the AI model on this PC read new letters too and shows what it adds as "Please check". A value is shown only if the model finds it twice and it stands word for word in the letter.')}
      </p>
      <p className={styles.panelDesc}>{t('The letter stays on this PC: an online model never gets it. Your chat always goes first.')}</p>

      <fieldset className={styles.choiceGroup} disabled={locked}>
        <legend className={styles.toggleLabel}>{t('Second reader for letters')}</legend>
        {MODES.map(([id, label, hint]) => (
          <label key={id} className={styles.choiceRow}>
            <input type="radio" name="second-reader-mode" checked={info.mode === id} onChange={() => save({ mode: id })} />
            <span className={styles.toggleText}>
              <span className={styles.toggleLabel}>{label}</span>
              <span className={styles.toggleHint}>{hint}</span>
            </span>
          </label>
        ))}
        <label className={styles.choiceRow}>
          <input type="checkbox" checked={info.older} disabled={locked || info.mode === 'off'} onChange={(e) => save({ older: e.target.checked })} />
          <span className={styles.toggleText}>
            <span className={styles.toggleLabel}>{t('Also read older letters, slowly')}</span>
            <span className={styles.toggleHint}>{t('One letter about every ten minutes. Without this, older letters are read only when you ask for it in the inbox.')}</span>
          </span>
        </label>
      </fieldset>

      <div className={styles.infoBox} role="status">
        {STATE_TEXT[stateKey(info)](info)}
        {info.model && info.seconds != null && ` ${t('About {seconds} seconds per letter.', { seconds: Math.round(info.seconds) })}`}
        {info.model && info.mode !== 'off' && info.waiting > 0 && ` ${t('Letters waiting: {count}', { count: info.waiting })}`}
      </div>
      {locked && <p className={styles.panelDesc}>{t('Only the PC owner (an administrator account) can change this.')}</p>}
    </div>
  );
}

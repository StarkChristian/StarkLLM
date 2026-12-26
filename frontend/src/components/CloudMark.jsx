import React, { useId } from 'react';
import { Cloud } from 'lucide-react';
import styles from './CloudMark.module.css';
import { t } from '../i18n';

// The small mark "Cloud" next to the name of a model that runs on Ollama's servers and not on this PC (the model lists:
// Settings, Model Hub, side bar, system status). place: utils/modelPlace.js. Nothing is shown for a model of this PC,
// and nothing for a model whose place is not known. The explanation is the hover text and, for the keyboard and screen
// readers, the description of the mark.
export default function CloudMark({ place }) {
  const id = useId();
  if (place !== 'cloud') return null;
  const hint = t("Runs on Ollama's servers, not on this computer");
  return (
    <span className={styles.mark} tabIndex={0} title={hint} aria-describedby={id} data-testid="cloud-mark">
      <Cloud size={11} aria-hidden="true" />
      {t('Cloud')}
      <span id={id} className={styles.hidden}>{hint}</span>
    </span>
  );
}

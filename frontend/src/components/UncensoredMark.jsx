import React, { useId } from 'react';
import styles from './UncensoredMark.module.css';
import { t } from '../i18n';
import { isUncensoredName } from '../utils/uncensored';

// The small mark "uncensored" next to the name of a model whose refusals were removed by others (next to the model in the
// side bar and on its card of the Model Hub). The explanation is the hover text and, for the keyboard and screen readers,
// the description of the mark. Nothing is shown for any other model.
export default function UncensoredMark({ model }) {
  const id = useId();
  if (!isUncensoredName(model)) return null;
  const hint = t('This model was changed by others so that it no longer refuses requests. It answers almost everything, also wrong, harmful or illegal things. You are responsible for what you do with its answers.');
  return (
    <span className={styles.mark} tabIndex={0} title={hint} aria-describedby={id} data-testid="uncensored-mark">
      {t('uncensored')}
      <span id={id} className={styles.hidden}>{hint}</span>
    </span>
  );
}

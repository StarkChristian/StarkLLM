import React, { useEffect, useState } from 'react';
import { Compass, X } from 'lucide-react';
import styles from './WebTaskBanner.module.css';
import { t } from '../i18n';
import { webTaskBridge, modelAdviceOf } from '../utils/webTask';
import { webTaskModelHint } from '../utils/webTaskText';

// "Web task" is on and the chosen model is weak for it: one line above the chat says so, and with a stronger model
// that is already on this PC one click switches to it. Nothing is downloaded. The line can be closed for the model.
export default function WebTaskModelHint({ model, active, onUse }) {
  const [advice, setAdvice] = useState(null);
  const [closedFor, setClosedFor] = useState('');
  useEffect(() => {
    let live = true;
    setAdvice(null);
    if (!active || !model) return undefined;
    modelAdviceOf(webTaskBridge(), model).then((a) => { if (live) setAdvice(a); });
    return () => { live = false; };
  }, [model, active]);
  if (!active || !advice || closedFor === model) return null;
  const text = webTaskModelHint({ model, fit: advice.fit, stronger: advice.stronger });
  if (!text) return null;
  return (
    <div className={styles.banner} role='status'>
      <Compass size={14} />
      <span className={styles.text}>{text}</span>
      {advice.stronger && onUse && (
        <button type='button' className={styles.button} onClick={() => onUse(advice.stronger)}>
          {t('Use {model}', { model: advice.stronger })}
        </button>
      )}
      <button type='button' className={styles.button} onClick={() => setClosedFor(model)} aria-label={t('Dismiss')} title={t('Dismiss')}>
        <X size={13} />
      </button>
    </div>
  );
}

import React from 'react';
import { ChevronRight, TriangleAlert } from 'lucide-react';
import styles from './UncensoredSection.module.css';
import { MiniLock } from './UncensoredLock';
import { t } from '../i18n';

// At the end of the Model Hub: ONE closed entry card, nothing opens by itself. A click opens the page "Uncensored" inside
// the Model Hub window (UncensoredPage.jsx), where the notes and the models are. These models are never chosen or
// recommended by the program. Installing asks once more (ModelHubModal: the question before the download).

/** The line about health, medicine and driving, on its own so that nobody overlooks it. */
export function HealthLine({ onLight = false }) {
  // onLight: in a question box that follows the theme (dark text on the surface of the theme), not on the dark Model Hub
  return (
    <p className={`${styles.health} ${onLight ? styles.healthLight : ''}`} data-testid="uncensored-health">
      <TriangleAlert size={16} aria-hidden="true" />
      <span>{t('Not for questions about health, medicine or driving: in our test such a model gave dangerous advice.')}</span>
    </p>
  );
}

// models: the uncensored models of the catalog; nothing is shown when the engine lists none
export default function UncensoredSection({ models, onOpen }) {
  if (!models || models.length === 0) return null;
  return (
    <section className={styles.section} data-testid="uncensored-section">
      <button type="button" className={styles.entry} onClick={onOpen} data-testid="uncensored-entry">
        <MiniLock size={26} className={styles.lock} />
        <span className={styles.text}>
          <span className={styles.title}>{t('Uncensored models')}</span>
          <span className={styles.line}>{t('Models without refusals. The notes and the models are on a page of their own.')}</span>
        </span>
        <ChevronRight size={18} aria-hidden="true" className={styles.flip} />
      </button>
    </section>
  );
}

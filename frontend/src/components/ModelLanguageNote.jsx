import React from 'react';
import { Languages } from 'lucide-react';
import styles from './ModelFitBadge.module.css';
import { language } from '../i18n';
import { gradeText } from '../utils/modelLanguageText';

// Under a model's fit: what to expect in the user's language; nothing for a good one and one nobody measured.
export default function ModelLanguageNote({ grade }) {
  const text = gradeText(grade, language());
  if (!text) return null;
  return (
    <div className={styles.fit}>
      <span className={`${styles.badge} ${grade === 'poor' ? styles.no : styles.tight}`}><Languages size={12} aria-hidden="true" /> {text}</span>
    </div>
  );
}

import React from 'react';
import { Compass } from 'lucide-react';
import styles from './ModelFitBadge.module.css';
import { webTaskFitText } from '../utils/webTaskText';

// "Web tasks: good / limited / not suitable" for one installed model in the model list. The desktop app judges it from
// what Ollama says about the model: whether it can use tools, and its size (desktop/webtask-model.js).
export default function WebTaskFitBadge({ fit }) {
  const text = webTaskFitText(fit);
  if (!text) return null;
  const tone = fit === 'good' ? styles.good : fit === 'limited' ? styles.tight : styles.no;
  return (
    <div className={styles.fit}>
      <span className={`${styles.badge} ${tone}`} title={text.reason}>
        <Compass size={12} /> {text.label}
      </span>
      <span className={styles.reason}>{text.reason}</span>
    </div>
  );
}

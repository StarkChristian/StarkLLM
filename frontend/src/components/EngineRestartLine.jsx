import React from 'react';
import styles from './EngineRestartLine.module.css';
import { t } from '../i18n';
import { useEngineState } from '../hooks/useEngineState';

// A calm line while the desktop app starts the engine again; the page stays as it is and goes on once it answers
export default function EngineRestartLine() {
  const restarting = useEngineState() === 'restarting';
  return (
    <div role="status" className={restarting ? styles.line : styles.quiet}>
      {restarting ? t('Restarting the engine…') : ''}
    </div>
  );
}

import React from 'react';
import { AlertTriangle, Wrench } from 'lucide-react';
import styles from './ToolResultNote.module.css';
import { t } from '../i18n';
import { isFailedResult } from '../utils/toolResult';

// The result of a tool the user confirmed, as the chat shows it: StarkLLM sent it to the assistant, the user did not
// write it (2.7.0 rc4 §53: it was a bubble of the user, "You wrote: Result of the tool …"). Folded; the result opens
// on a click. Screen readers hear who sent it instead of "You wrote:".
export default function ToolResultNote({ tool, body }) {
  const failed = isFailedResult(body); // the tool reported an error or did not run
  return (
    <div className={styles.wrapper}>
      <details className={styles.note}>
        <summary className={styles.summary}>
          <span className="sr-only">{t('StarkLLM sent this tool result to the assistant:')}</span>
          {failed ? <AlertTriangle size={13} aria-hidden='true' /> : <Wrench size={13} aria-hidden='true' />}
          <span dir='auto'>{t('Result of the tool {tool}:', { tool })}</span>
          {failed && <strong className={styles.failed}>{t('Execution Error')}</strong>}
          <span className={styles.hint} aria-hidden='true'>{t('Sent to the assistant by StarkLLM')}</span>
        </summary>
        {body && <pre dir='auto' className={styles.body}>{body}</pre>}
      </details>
    </div>
  );
}

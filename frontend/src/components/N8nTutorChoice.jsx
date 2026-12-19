import React from 'react';
import { GraduationCap, Play } from 'lucide-react';
import { tIn } from '../i18n';
import styles from './ToolCallCard.module.css';

// The tool card of create_workflow_simple, when the n8n tutor can build it (utils/n8nTutor.js): watch StarkLLM build it
// in the n8n editor, or create it in the background as before. state: 'offer' | 'running' | 'done' | 'unfinished'.
// onEditor null: not now (the answer is still being written, another task runs); the choice is shown all the same.
// lang: the chat's language, as the card's own texts.
export default function N8nTutorChoice({ state, lang, onEditor, onBackground }) {
  if (state === 'done') return <div className={styles.argsLabelNote}><GraduationCap size={13} /> {tIn(lang, 'Built in the n8n editor in front of you. The steps are below.')}</div>;
  if (state === 'running') return <div className={styles.argsLabelNote}><GraduationCap size={13} /> {tIn(lang, 'StarkLLM builds it in the n8n editor now: watch the Lucy by StarkLLM window and the steps below.')}</div>;
  return (
    <>
      <div className={styles.argsLabelNote}>
        {state === 'unfinished'
          ? tIn(lang, 'It was not finished in the n8n editor. You can create it in the background instead.')
          : tIn(lang, 'StarkLLM can build this workflow in front of you in the n8n editor, click by click, explain every step here in the chat, and run it once so you see the result. It does not switch it on. Or it creates it in the background, as before.')}
      </div>
      <div className={styles.btnRow}>
        <button type="button" className={styles.cancelBtn} onClick={onBackground}>
          <Play size={13} style={{ marginInlineEnd: '4px', verticalAlign: 'middle' }} /> {tIn(lang, 'Create it in the background')}
        </button>
        {state !== 'unfinished' && (
          <button type="button" className={styles.confirmBtn} onClick={onEditor} disabled={!onEditor}>
            <GraduationCap size={13} style={{ marginInlineEnd: '4px', verticalAlign: 'middle' }} /> {tIn(lang, 'Show me in the n8n editor')}
          </button>
        )}
      </div>
    </>
  );
}

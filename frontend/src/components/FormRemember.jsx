// "Remember for the next form" (docs/design/pdf-forms.md, part 2): after the filled copy is saved, what the user
// typed into boxes about themselves (never a personal number, never a box about another person) is offered as short
// memory lines in the words of the form. Nothing is saved until the user presses the button; then each ticked line
// goes through the memory route, like "Remember this", and the next form proposes it.
import React, { useCallback, useState } from 'react';
import { Brain } from 'lucide-react';
import styles from './FormFields.module.css';
import { t } from '../i18n';
import { rememberBodies, rememberStart } from '../utils/pdfForm';

export default function FormRemember({ lines, workspaceId, token }) {
  const [ticked, setTicked] = useState(() => rememberStart(lines));
  const [state, setState] = useState('ready');   // ready | saving | saved | failed
  // the button is gone once the lines are saved: the focus goes to the line that says so
  const savedRef = useCallback((el) => { if (el) el.focus(); }, []);
  if (!lines?.length) return null;

  const none = rememberBodies(lines, ticked).length === 0;
  const remember = async () => {
    if (state === 'saving' || none) return;
    setState('saving');
    let failed = false;
    for (const body of rememberBodies(lines, ticked)) {
      try {
        const res = await fetch(`/api/v1/chat/memory/${workspaceId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
          body: JSON.stringify(body),
        });
        if (!res.ok) failed = true;
      } catch {
        failed = true;
      }
    }
    setState(failed ? 'failed' : 'saved');
  };

  if (state === 'saved') return <p className={styles.value} ref={savedRef} tabIndex={-1}>{t('Saved in your memory for the next form.')}</p>;
  return (
    <fieldset className={styles.remember}>
      <legend>{t('Remember for the next form?')}</legend>
      {lines.map((l) => (
        <label key={l.id} dir="auto">
          <input
            type="checkbox"
            checked={Boolean(ticked[l.id])}
            onChange={(e) => setTicked((v) => ({ ...v, [l.id]: e.target.checked }))}
          />{' '}
          {l.text}
        </label>
      ))}
      <button
        type="button"
        className={styles.askBtn}
        onClick={remember}
        aria-disabled={state === 'saving' || none}
      >
        <Brain size={14} aria-hidden="true" /> {t('Remember the ticked ones')}
      </button>
      {state === 'failed' && <p className={styles.failed} role="alert">{t('Not everything could be saved in your memory.')}</p>}
    </fieldset>
  );
}

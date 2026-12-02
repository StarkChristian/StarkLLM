import React, { useState } from 'react';
import { ListChecks, CheckCircle } from 'lucide-react';
import styles from './RecipeNote.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { shownFiles } from '../utils/recipes';

// Under an answer that used a recipe of the workspace (docs/workspace-recipes.md): which files were read, how many
// were not touched, how large the context was, the numbers StarkLLM calculated, and a line proposed for the progress
// notes that is added only when the user says so.
export default function RecipeNote({ recipe, workspaceId, token }) {
  const toast = useToast();
  const id = React.useId();
  const [line, setLine] = useState(recipe.progress || '');
  const [state, setState] = useState('idle'); // idle | saving | saved
  const { files, more } = shownFiles(recipe);
  const list = (items) => items.map((f, i) => <React.Fragment key={i}>{i > 0 && ', '}<bdi>{f}</bdi></React.Fragment>);

  const addProgress = async () => {
    if (!line.trim() || !workspaceId || state !== 'idle') return;
    setState('saving');
    try {
      const res = await fetch(`/api/v1/recipes/${workspaceId}/progress`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ line: line.trim() }),
      });
      if (!res.ok) throw new Error(String(res.status));
      setState('saved');
      toast.success(t('Added to the progress notes.'));
    } catch {
      setState('idle');
      toast.error(t('The line could not be added.'));
    }
  };

  return (
    <details className={styles.note}>
      <summary className={styles.summary} title={t('What this answer read')}>
        <ListChecks size={12} aria-hidden="true" />
        <span>{t('Recipe: {task}', { task: recipe.task })}</span>
        <span className={styles.short}>
          {t('Not touched: {count} files', { count: recipe.notTouched })}
          {' · '}
          {t('Context: about {tokens} tokens', { tokens: recipe.contextTokens })}
        </span>
      </summary>
      <div className={styles.body}>
        <p className={styles.line}>
          <strong>{t('Read:')}</strong>{' '}
          {files.length > 0 ? list(files) : t('no document')}
          {more > 0 && <> {t('and {count} more', { count: more })}</>}
        </p>
        <p className={styles.line}>{t('Not touched: {count} files', { count: recipe.notTouched })}</p>
        <p className={styles.line}>{t('Context: about {tokens} tokens', { tokens: recipe.contextTokens })}</p>
        {recipe.recipeFiles.length > 0 && (
          <p className={styles.line}><strong>{t('Recipe files:')}</strong> {list(recipe.recipeFiles)}</p>
        )}
        {recipe.numbers.length > 0 && (
          <>
            <p className={styles.line}><strong>{t('Numbers calculated by StarkLLM')}</strong></p>
            <ul className={styles.numbers}>
              {recipe.numbers.map((n, i) => (
                <li key={i}>
                  <bdi>{n.label}</bdi>{': '}
                  {n.error ? <span className={styles.failed}>{t('could not be calculated')}</span> : <bdi className={styles.value}>{n.value}</bdi>}
                  {n.groups.length > 0 && (
                    <ul>
                      {n.groups.map((g, gi) => <li key={gi}><bdi>{g.key}</bdi>{': '}<bdi className={styles.value}>{g.value ?? '-'}</bdi></li>)}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
        {recipe.progress && workspaceId && token && (
          <div className={styles.progress}>
            <label className={styles.progressLabel} htmlFor={id}>
              {t('Proposed line for the progress notes')}
            </label>
            <textarea
              id={id}
              className="input-field"
              rows={2}
              dir="auto"
              value={line}
              maxLength={600}
              disabled={state !== 'idle'}
              onChange={(e) => setLine(e.target.value)}
            />
            <button type="button" className="btn-secondary" onClick={addProgress} disabled={state !== 'idle' || !line.trim()}>
              {state === 'saved' ? <><CheckCircle size={13} /> {t('Added to the progress notes.')}</> : t('Add to progress notes')}
            </button>
          </div>
        )}
      </div>
    </details>
  );
}

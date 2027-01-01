// The boxes of a PDF form, beside the document's text (docs/design/pdf-forms.md, part 1): a list of the boxes in the
// order of the form; choosing one shows what the form says about it and "What do I put here?", answered by the model
// of this PC (backend services/form_explain.py). Nothing is written into the form and nothing is kept.
import React, { useEffect, useRef, useState } from 'react';
import { HelpCircle, PenLine, Send, Square } from 'lucide-react';
import FormFill from './FormFill';
import styles from './FormFields.module.css';
import { t, language } from '../i18n';
import { readStream } from '../utils/sideQuestion';
import { aiTextNote, explainRequest, fieldLabel, formNote, formUrl, kindText, listedFields } from '../utils/pdfForm';

function localModel() {
  try {
    return (localStorage.getItem('llm_provider') || 'ollama') === 'ollama' ? localStorage.getItem('default_model') || '' : '';
  } catch {
    return '';
  }
}

export default function FormFields({ form, workspaceId, documentId, token, onOpen }) {
  const fields = listedFields(form);
  const [chosen, setChosen] = useState(fields[0]?.id || null);
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [state, setState] = useState('idle');   // idle | running | done | failed
  const [filling, setFilling] = useState(false);
  // once opened, the filling stays mounted (hidden while the boxes are shown): what the user typed is kept
  const [fillOpened, setFillOpened] = useState(false);
  const abortRef = useRef(null);
  const field = fields.find((f) => f.id === chosen) || null;
  const note = formNote(form, fields.length);

  useEffect(() => () => { if (abortRef.current) abortRef.current.abort(); }, []);

  const choose = (id) => {
    if (abortRef.current) abortRef.current.abort();
    setChosen(id);
    setAnswer('');
    setQuestion('');
    setState('idle');
  };

  const explain = async (asked) => {
    if (!field || state === 'running') return;
    const controller = new AbortController();
    abortRef.current = controller;
    setAnswer('');
    setState('running');
    try {
      const res = await fetch(`${formUrl(workspaceId, documentId)}/explain`, {
        method: 'POST',
        signal: controller.signal,
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify(explainRequest({ fieldId: field.id, question: asked, model: localModel(), language: language() })),
      });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const full = await readStream(res, setAnswer);
      setState(full.trim() ? 'done' : 'failed');
    } catch (err) {
      setState(err.name === 'AbortError' ? 'idle' : 'failed');
    } finally {
      abortRef.current = null;
    }
  };

  const stop = () => { if (abortRef.current) abortRef.current.abort(); };

  return (
    <div className={styles.form}>
      {note && <p className={styles.note} role="status">{note}</p>}
      {fields.length > 0 && (
        <div className={styles.actions}>
          <button type="button" className={styles.askBtn} onClick={() => { setFillOpened(true); setFilling((v) => !v); }}>
            <PenLine size={14} aria-hidden="true" /> {filling ? t('Back to the boxes') : t('Fill in')}
          </button>
        </div>
      )}
      {fillOpened && fields.length > 0 && (
        <div hidden={!filling}>
          <FormFill form={form} workspaceId={workspaceId} documentId={documentId} token={token} onOpen={onOpen} />
        </div>
      )}
      {!filling && fields.length > 0 && (
        <div className={styles.layout}>
          <ul className={styles.list} aria-label={t('Boxes of this form')}>
            {fields.map((f) => (
              <li key={f.id}>
                <button
                  type="button"
                  className={`${styles.item} ${f.id === chosen ? styles.itemOn : ''}`}
                  aria-current={f.id === chosen ? 'true' : undefined}
                  onClick={() => choose(f.id)}
                >
                  <span className={styles.label} dir="auto">{fieldLabel(f)}</span>
                  <span className={styles.meta}>
                    {kindText(f.kind)} · {t('Page {page}', { page: f.page })}
                    {f.required && <> · {t('Required')}</>}
                    {f.speaks_to_ai && <> · {t('Unusual text')}</>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {field && (
            <section className={styles.detail}>
              <h4 className={styles.title} dir="auto">{fieldLabel(field)}</h4>
              <p className={styles.meta}>
                {kindText(field.kind)} · {t('Page {page}', { page: field.page })}
                {field.required && <> · {t('Required')}</>}
                {field.read_only && <> · {t('Filled in by the office')}</>}
              </p>
              {aiTextNote(field) && <p className={styles.note} role="note">{aiTextNote(field)}</p>}
              {field.value && <p className={styles.value} dir="auto">{t('Already in the form: {value}', { value: field.value })}</p>}
              {field.options?.length > 0 && (
                <p className={styles.value} dir="auto">{t('Choices: {choices}', { choices: field.options.join(', ') })}</p>
              )}
              <div className={styles.actions}>
                <button type="button" className={styles.askBtn} onClick={() => explain('')} aria-disabled={state === 'running'}>
                  <HelpCircle size={14} aria-hidden="true" /> {t('What do I put here?')}
                </button>
                {state === 'running' && (
                  <button type="button" className={styles.askBtn} onClick={stop}>
                    <Square size={14} aria-hidden="true" /> {t('Stop')}
                  </button>
                )}
              </div>
              <form
                className={styles.ask}
                onSubmit={(e) => { e.preventDefault(); if (question.trim()) explain(question); }}
              >
                <input
                  type="text"
                  value={question}
                  dir="auto"
                  maxLength={1000}
                  placeholder={t('Another question about this box')}
                  aria-label={t('Another question about this box')}
                  onChange={(e) => setQuestion(e.target.value)}
                />
                <button type="submit" className={styles.askBtn} aria-disabled={!question.trim() || state === 'running'} aria-label={t('Ask')}>
                  <Send size={14} aria-hidden="true" />
                </button>
              </form>
              {(answer || state === 'running') && (
                <div className={`bidi-text ${styles.answer}`} dir="auto">{answer || '…'}</div>
              )}
              {state === 'failed' && <p className={styles.failed} role="alert">{t('This box could not be explained.')}</p>}
              {/* the answer is read once, when it is complete, not word by word while it comes */}
              <p className="sr-only" role="status">{state === 'done' ? answer : ''}</p>
              {state === 'done' && <p className={styles.hint}>{t('Explained by the model on this computer. If in doubt, ask the office that sent the form.')}</p>}
            </section>
          )}
        </div>
      )}
    </div>
  );
}

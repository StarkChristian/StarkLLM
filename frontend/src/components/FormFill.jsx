// Filling in a PDF form (docs/design/pdf-forms.md, part 2): one line per box in the order of the form, with what
// StarkLLM proposes from the user's memory and where it comes from. Nothing is written until "Save filled copy";
// then the engine writes a copy as a new document (backend services/pdf_form_write.py). The original stays as it was,
// a signature box is never filled in, and a personal number is only put in after the user presses "Use".
import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { FileText, Save } from 'lucide-react';
import styles from './FormFields.module.css';
import FormPreview from './FormPreview';
import FormPrint from './FormPrint';
import FormRemember from './FormRemember';
import { t } from '../i18n';
import { fieldLabel, fillRequest, fillRows, formUrl, inputLimit, nextValues, shouldGuess, skipText, splitTooLong } from '../utils/pdfForm';

function Input({ row, value, onChange, describedBy, inputRef }) {
  const f = row.field;
  const label = fieldLabel(f);
  // what StarkLLM says about the box ("Please check: …", "From your memory: …") is read with it, and so is Required
  const about = { 'aria-label': label, 'aria-describedby': describedBy, 'aria-required': f.required || undefined, ref: inputRef };
  if (f.kind === 'check') {
    return <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} {...about} />;
  }
  if (f.kind === 'radio' || f.kind === 'choice') {
    return (
      <select value={value || ''} onChange={(e) => onChange(e.target.value)} {...about} dir="auto">
        <option value="">–</option>
        {row.options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    );
  }
  return (
    <input
      type="text"
      value={value ?? ''}
      dir="auto"
      maxLength={inputLimit(f)}
      {...about}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}

export default function FormFill({ form, workspaceId, documentId, token, onOpen }) {
  const [proposals, setProposals] = useState(null);
  const [values, setValues] = useState({});
  const [state, setState] = useState('loading');   // loading | ready | saving | saved | failed
  const [result, setResult] = useState(null);
  const [guessing, setGuessing] = useState(false);   // the model of this computer is asked about unknown boxes
  const shownRows = useRef([]);
  const inputs = useRef({});
  const idBase = useId();
  const fields = useRef(form?.fields);
  fields.current = form?.fields;
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  const rows = useMemo(() => fillRows(form?.fields, proposals), [form, proposals]);

  useEffect(() => {
    let alive = true;
    const load = (query) => fetch(`${formUrl(workspaceId, documentId)}/proposals${query}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);
    load('').then((d) => {
      if (!alive) return;
      setProposals(d?.proposals || []);
      setState('ready');
      if (!shouldGuess(d, fields.current)) return;
      // the boxes the rules do not know: the model of this computer says what they ask for (a value still comes
      // only from memory, and such a box waits for "Use")
      setGuessing(true);
      load('?guess=true').then((g) => {
        if (!alive) return;
        setGuessing(false);
        if (g?.guessed) setProposals(g.proposals || []);
      });
    });
    return () => { alive = false; };
  }, [workspaceId, documentId, token]);

  useEffect(() => {
    const before = shownRows.current;   // read now: the updater may run after the next line
    setValues((prev) => nextValues(prev, before, rows));
    shownRows.current = rows;
  }, [rows]);

  const set = (id, value) => setValues((v) => ({ ...v, [id]: value }));
  // "Use" disappears once its value is in the box: the focus goes to the box
  const use = (id, value) => {
    set(id, value);
    requestAnimationFrame(() => inputs.current[id]?.focus());
  };

  const save = async () => {
    if (state === 'saving') return;
    setState('saving');
    try {
      const res = await fetch(`${formUrl(workspaceId, documentId)}/fill`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...headers },
        body: JSON.stringify(fillRequest(rows, values)),
      });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      setResult(await res.json());
      setState('saved');
    } catch {
      setState('failed');
    }
  };

  if (state === 'loading') return <p className={styles.note} aria-hidden="true">…</p>;
  const labelOf = (id) => {
    const row = rows.find((r) => r.id === id || r.members?.includes(id));
    return row ? fieldLabel(row.field) : id;
  };

  return (
    <div className={styles.fill}>
      <p className={styles.hint}>{t('Nothing is written into the original. Signatures are never filled in.')}</p>
      {/* one status line, always there, so that what it says is heard */}
      <p className="sr-only" role="status">
        {guessing ? t('Asking the model on this computer about the other boxes…') : ''}
        {state === 'saved' && result ? t('Saved as a new document: {name}', { name: result.filename }) : ''}
      </p>
      {guessing && <p className={styles.note} aria-hidden="true">{t('Asking the model on this computer about the other boxes…')}</p>}
      <ul className={styles.rows} aria-label={t('Boxes of this form')}>
        {rows.map((row) => {
          const p = row.proposal;
          const value = values[row.id];
          const empty = value === '' || value === undefined;
          const metaId = `${idBase}-${row.id}`;
          const checking = p?.value && p.check && value !== p.value;
          const fromMemory = p?.value && value === p.value && p.source?.type === 'memory';
          const unknown = p?.kind && !p.value && empty && row.field.kind === 'text';
          const tooLong = splitTooLong(row, value);
          return (
            <li key={row.id} className={styles.row}>
              <span className={styles.label} dir="auto">{fieldLabel(row.field)}</span>
              <Input
                row={row}
                value={value}
                onChange={(v) => set(row.id, v)}
                describedBy={checking || fromMemory || unknown || tooLong ? metaId : undefined}
                inputRef={(el) => { inputs.current[row.id] = el; }}
              />
              {checking && (
                <span className={styles.meta} id={metaId} dir="auto">
                  {p.guessed && <>{t('The model on this computer thinks this box asks for this.')}{' '}</>}
                  {t('Please check: {value}', { value: p.value })}{' '}
                  <button type="button" className={styles.askBtn} aria-describedby={metaId} onClick={() => use(row.id, p.value)}>{t('Use')}</button>
                </span>
              )}
              {fromMemory && (
                <span className={styles.meta} id={metaId} dir="auto">{t('From your memory: {text}', { text: p.source.text })}</span>
              )}
              {tooLong && <span className={styles.meta} id={metaId}>{t('Too long for this box.')}</span>}
              {unknown && (
                <span className={styles.meta} id={metaId}>
                  {/* asked again: a later name box that does not say whose it is, so it is only not known */}
                  {p.other_person && !p.asked_again ? t('About another person: please type it') : t('Not known: please type it')}
                </span>
              )}
            </li>
          );
        })}
      </ul>
      <FormPreview rows={rows} values={values} workspaceId={workspaceId} documentId={documentId} token={token} />
      <div className={styles.actions}>
        <button type="button" className={styles.askBtn} onClick={save} aria-disabled={state === 'saving'}>
          <Save size={14} aria-hidden="true" /> {t('Save filled copy')}
        </button>
        <FormPrint rows={rows} values={values} pages={form?.pages} title={form?.title} workspaceId={workspaceId} documentId={documentId} token={token} />
      </div>
      {state === 'failed' && <p className={styles.failed} role="alert">{t('The filled copy could not be saved.')}</p>}
      {state === 'saved' && result && (
        <div>
          <p className={styles.value} dir="auto">{t('Saved as a new document: {name}', { name: result.filename })}</p>
          {onOpen && result.document_id && (
            <button type="button" className={styles.askBtn} onClick={() => onOpen(result.document_id)}>
              <FileText size={14} aria-hidden="true" /> {t('Open the filled copy')}
            </button>
          )}
          <FormRemember lines={result.remember} workspaceId={workspaceId} token={token} />
          {result.skipped?.length > 0 && (
            <ul className={styles.skipped}>
              {result.skipped.map((s) => (
                <li key={s.id} dir="auto">{t('{label}: {reason}', { label: labelOf(s.id), reason: skipText(s.reason) })}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

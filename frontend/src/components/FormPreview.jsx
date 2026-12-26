// The page preview of a form before it is saved (docs/design/pdf-forms.md, part 2): the engine draws the page with
// the values in place from a copy it keeps in memory only (backend services/pdf_form_preview.py). Drawn when the user
// asks, not on every key, so typing stays quick.
import React, { useEffect, useState } from 'react';
import { Eye } from 'lucide-react';
import styles from './FormFields.module.css';
import { t } from '../i18n';
import { formPages, formUrl, previewRequest } from '../utils/pdfForm';

export default function FormPreview({ rows, values, workspaceId, documentId, token }) {
  const pages = formPages(rows);
  const [page, setPage] = useState(pages[0] || 1);
  const [picture, setPicture] = useState(null);
  const [state, setState] = useState('idle');   // idle | loading | shown | failed

  useEffect(() => () => { if (picture) URL.revokeObjectURL(picture); }, [picture]);

  const show = async (which = page) => {
    setState('loading');
    try {
      const res = await fetch(`${formUrl(workspaceId, documentId)}/preview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify(previewRequest(rows, values, which)),
      });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      setPicture(URL.createObjectURL(await res.blob()));
      setState('shown');
    } catch {
      setState('failed');
    }
  };

  if (!pages.length) return null;
  return (
    <div className={styles.preview}>
      <div className={styles.actions}>
        {pages.length > 1 && (
          <select
            value={page}
            aria-label={t('Pages')}
            onChange={(e) => { const p = Number(e.target.value); setPage(p); if (state === 'shown') show(p); }}
          >
            {pages.map((p) => <option key={p} value={p}>{t('Page {page}', { page: p })}</option>)}
          </select>
        )}
        <button type="button" className={styles.askBtn} onClick={() => { if (state !== 'loading') show(); }} aria-disabled={state === 'loading'}>
          <Eye size={14} aria-hidden="true" /> {t('Show the page')}
        </button>
      </div>
      {state === 'loading' && <p className={styles.note} aria-hidden="true">…</p>}
      {state === 'failed' && <p className={styles.failed} role="alert">{t('The page could not be shown.')}</p>}
      {state === 'shown' && picture && (
        <img className={styles.page} src={picture} alt={t('Page {page} with your values', { page })} />
      )}
    </div>
  );
}

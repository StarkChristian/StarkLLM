// Printing a form (docs/design/pdf-forms.md, part 2): the engine draws every page with the values the user sees, from
// a copy it keeps in memory (backend services/pdf_form_preview.py), and the system's print dialog opens for these
// pictures. They stay in this window's memory and are dropped after printing: no file is written, nothing is saved.
import React, { useState } from 'react';
import { Printer } from 'lucide-react';
import styles from './FormFields.module.css';
import { t } from '../i18n';
import { formUrl, MAX_PRINT_PAGES, printableForm, printPages, printRequest } from '../utils/pdfForm';

export default function FormPrint({ rows, values, pages, title, workspaceId, documentId, token }) {
  const [state, setState] = useState('idle');   // idle | preparing | failed
  const numbers = printPages(pages);
  if (!numbers.length) return null;

  const print = async () => {
    setState('preparing');
    const urls = [];
    try {
      for (const page of numbers) {
        const res = await fetch(`${formUrl(workspaceId, documentId)}/preview`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
          body: JSON.stringify(printRequest(rows, values, page)),
        });
        if (!res.ok) throw new Error(`API error: ${res.status}`);
        urls.push(URL.createObjectURL(await res.blob()));
      }
      const frame = document.createElement('iframe');
      frame.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0';
      frame.setAttribute('sandbox', 'allow-modals allow-same-origin');
      frame.setAttribute('aria-hidden', 'true');
      document.body.appendChild(frame);
      frame.srcdoc = printableForm(urls, title);
      await new Promise((resolve) => { frame.onload = resolve; });
      const done = () => { frame.remove(); urls.forEach((u) => URL.revokeObjectURL(u)); };
      frame.contentWindow.addEventListener('afterprint', () => setTimeout(done, 1000));
      setTimeout(done, 120000);
      setState('idle');
      frame.contentWindow.focus();
      frame.contentWindow.print();
    } catch {
      urls.forEach((u) => URL.revokeObjectURL(u));
      setState('failed');
    }
  };

  return (
    <>
      <button type="button" className={styles.askBtn} onClick={print} disabled={state === 'preparing'}>
        <Printer size={14} aria-hidden="true" /> {t('Print')}
      </button>
      {state === 'preparing' && <span className={styles.note} role="status">{t('Preparing the pages for printing…')}</span>}
      {state === 'failed' && <span className={styles.failed} role="alert">{t('The form could not be printed.')}</span>}
      {pages > MAX_PRINT_PAGES && <span className={styles.note}>{t('Only the first {count} pages are printed.', { count: MAX_PRINT_PAGES })}</span>}
    </>
  );
}

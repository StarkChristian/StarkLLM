import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Copy, Check, FileText, FileDown, Square, RotateCcw, AlertTriangle } from 'lucide-react';
import { t, language, LANGUAGES } from '../i18n';
import { UI_LOCALE } from '../utils/locale';
import { joinIsolated } from '../utils/bidi';
import { saveAsWord, saveAsPdf } from '../utils/exportDocs';
import { readLines, addRows, toCheck, translationText, refusalCode, directionOf, limitText, wasCut } from '../utils/translateDoc';
import { useToast } from './Toast';
import styles from './TranslateView.module.css';

// "Translate" in the document viewer (2.10): the original and a translation in plain words in the user's language,
// paragraph beside paragraph. The local model translates the document piece by piece (engine:
// services/doc_translate.py); the program checks that amounts, dates, account numbers and names stayed as in the
// original and shows the ones to look up. Stop ends it; what is translated so far stays.

const REFUSALS = {
  off: t('Translation is turned off.'),
  'no-local-model': t('Translation needs a model that runs on this computer.'),
  empty: t('There is no text to translate.'),
  error: t('The translation stopped.'),
};

export default function TranslateView({ text, title, token }) {
  const lang = language();
  const dir = directionOf(lang);
  const langName = LANGUAGES.find((l) => l.code === lang)?.nativeName || lang;
  const toast = useToast();
  const [rows, setRows] = useState([]);
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [state, setState] = useState('running');   // running, finished, stopped, error
  const [problem, setProblem] = useState('');
  const [copied, setCopied] = useState(false);
  const [exporting, setExporting] = useState(null);
  const abortRef = useRef(null);

  const start = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setRows([]);
    setProgress({ done: 0, total: 0 });
    setProblem('');
    setState('running');
    try {
      const res = await fetch('/api/v1/translate/document', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify({ text: limitText(text), language: lang }),
        signal: controller.signal,
      });
      if (!res.ok) {
        setProblem(REFUSALS[refusalCode(await res.json().catch(() => null))]);
        setState('error');
        return;
      }
      let finished = false;
      let failed = false;
      await readLines(res, (line) => {
        if (line.total != null) setProgress({ done: 0, total: line.total });
        if (line.paragraphs) {
          setRows((r) => addRows(r, line.paragraphs));
          setProgress((p) => ({ ...p, done: line.done }));
        }
        if (line.error) failed = true;
        if (line.finished) finished = true;
      });
      if (failed) setProblem(REFUSALS.error);
      setState(finished ? 'finished' : failed ? 'error' : 'stopped');
    } catch (e) {
      if (e?.name === 'AbortError') {
        setState('stopped');
        return;
      }
      setProblem(REFUSALS.error);
      setState('error');
    }
  }, [text, token, lang]);

  useEffect(() => {
    start();
    return () => abortRef.current?.abort();   // closing the view stops the model
  }, [start]);

  const stop = () => abortRef.current?.abort();
  const done = rows.filter(Boolean);
  // a very long document: only its beginning goes to the engine (utils/translateDoc.js); said here and in what is saved
  const cutNote = wasCut(text) ? t('Only the first part was translated. The text is very long.') : '';
  const note = [t('Machine translation in simple words. The original counts.'), cutNote].filter(Boolean).join(' ');

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(translationText(done, note));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error(t('The export did not work.'));
    }
  };

  const save = async (format) => {
    setExporting(format);
    try {
      const args = {
        title: title || t('Translation'),
        items: [{ role: 'assistant', content: translationText(done, note) }],
        words: { ai_note: note, exported: t('Exported from StarkLLM'), sources: t('Sources') },
        dateText: new Date().toLocaleDateString(UI_LOCALE),
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        lang,
        dir,
        letter: true,
      };
      const ok = format === 'docx' ? await saveAsWord(args) : await saveAsPdf(args);
      if (ok === false) toast.error(t('The export did not work.'));
    } catch {
      toast.error(t('The export did not work.'));
    } finally {
      setExporting(null);
    }
  };

  const running = state === 'running';
  return (
    <div className={styles.view}>
      <div className={styles.bar}>
        <p className={styles.note}><AlertTriangle size={14} aria-hidden="true" /> {t('Machine translation in simple words. The original counts.')}</p>
        <div className={styles.buttons}>
          {running ? (
            <button type="button" className={styles.btn} onClick={stop}>
              <Square size={14} aria-hidden="true" /> {t('Stop')}
            </button>
          ) : (
            <button type="button" className={styles.btn} onClick={start}>
              <RotateCcw size={14} aria-hidden="true" /> {t('Translate again')}
            </button>
          )}
          <button type="button" className={styles.btn} onClick={copy} disabled={!done.length}>
            {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />} {copied ? t('Copied') : t('Copy translation')}
          </button>
          <button type="button" className={styles.btn} onClick={() => save('docx')} disabled={!done.length || Boolean(exporting)}>
            <FileText size={14} aria-hidden="true" /> {t('Word')}
          </button>
          <button type="button" className={styles.btn} onClick={() => save('pdf')} disabled={!done.length || Boolean(exporting)}>
            <FileDown size={14} aria-hidden="true" /> {t('PDF')}
          </button>
        </div>
      </div>

      {(running || state === 'stopped') && (
        <div className={styles.progress} role="status" aria-live="polite">
          <progress max={progress.total || 1} value={progress.done} />
          <span>
            {running
              ? t('Translating: {done} of {total} parts', { done: progress.done, total: progress.total || '…' })
              : t('Stopped. {done} of {total} parts are translated.', { done: progress.done, total: progress.total })}
          </span>
        </div>
      )}
      {problem && <p className={styles.problem} role="alert">{problem}</p>}
      {cutNote && <p className={styles.note} role="note">{cutNote}</p>}

      <div className={styles.grid}>
        <div className={styles.head}>{t('Original')}</div>
        <div className={styles.head}>{t('Translation ({language})', { language: langName })}</div>
        {done.map((r) => {
          const check = toCheck(r);
          return (
            <React.Fragment key={r.index}>
              <div className={`${styles.cell} doc-text`} dir="auto">{r.original}</div>
              <div className={styles.cell} dir={dir} lang={lang}>
                {r.failed ? <span className={styles.failed}>{t('This part could not be translated.')}</span> : r.translation}
                {check.length > 0 && (
                  <span className={styles.check} role="note">
                    {t('Please check in the original: {values}', { values: joinIsolated(check, ', ') })}
                  </span>
                )}
              </div>
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}

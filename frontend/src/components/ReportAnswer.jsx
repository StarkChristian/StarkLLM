// "Report this answer": a flag under an answer the engine has saved, and a small dialog with three reasons and an
// optional note. The report is kept on this computer with the answer (also one made on the phone shows here, as
// "Reported"); nothing is sent anywhere. A reported answer can be taken back in the same dialog.
import React, { useId, useState } from 'react';
import { Flag } from 'lucide-react';
import DialogBox from './DialogBox';
import HintButton from './HoverHint';
import { REPORT_REASONS, MAX_REPORT_NOTE, quoteText, reportOf, reportRequest } from '../utils/answerReport';
import box from './ConfirmDialog.module.css';
import styles from './ReportAnswer.module.css';
import { language, t } from '../i18n';
import { pageDirection } from '../utils/bidi';
import { reportKey } from '../utils/reportSync';

export default function ReportAnswer({ msg, token, className }) {
  const id = useId();
  const [report, setReport] = useState(() => reportOf(msg));
  // a report made or taken back on the phone reaches msg.report when the chat is read again: follow it
  const [seen, setSeen] = useState(() => reportKey(msg));
  if (seen !== reportKey(msg)) { setSeen(reportKey(msg)); setReport(reportOf(msg)); }
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [note, setNote] = useState('');
  const [said, setSaid] = useState('');
  const [failed, setFailed] = useState(false);
  if (!msg.id || !token) return null;
  const labels = { offensive: t('Offensive or harmful'), wrong: t('Wrong or misleading'), other: t('Something else') };   // an answer the engine has not saved yet has nothing to mark

  const start = () => { setReason(report?.reason || ''); setNote(report?.note || ''); setFailed(false); setOpen(true); };
  const save = async (next) => {
    const { url, init } = reportRequest(msg.id, next, token);
    try {
      const res = await fetch(url, init);
      if (!res.ok) throw new Error(String(res.status));
      const body = await res.json();
      setReport(body.report || null);
      setSaid(next ? t('Thank you. The answer is marked on your computer.') : t('The report is taken back.'));
      setOpen(false);
    } catch {
      setFailed(true);
    }
  };

  return (
    <>
      <HintButton className={`${className || ''} ${report ? styles.reported : ''}`} onClick={start}
        name={report ? t('Reported') : t('Report this answer')} text={t('The answer is marked on your computer. Nothing is sent anywhere else.')}>
        <Flag size={14} />{report && <span className={styles.tag}>{t('Reported')}</span>}
      </HintButton>
      <span className="sr-only" role="status" aria-live="polite">{said}</span>
      {open && (
        // the app's own direction and language: the answer around it has its own (an English answer in a Persian app)
        <div className={box.overlay} dir={pageDirection()} lang={language()}>
          <DialogBox className={box.box} onClose={() => setOpen(false)} labelledBy={`${id}-title`}>
            <h3 id={`${id}-title`} className={box.title}>{t('Report this answer')}</h3>
            <blockquote className={styles.quote} dir="auto" tabIndex={0}>{quoteText(msg.content)}</blockquote>
            <fieldset className={styles.reasons}>
              <legend className="sr-only">{t('Report this answer')}</legend>
              {REPORT_REASONS.map((value) => (
                <label key={value} className={styles.reason}>
                  <input type="radio" name={`${id}-reason`} value={value} checked={reason === value} onChange={() => setReason(value)} />
                  {labels[value]}
                </label>
              ))}
            </fieldset>
            <label className={styles.noteLabel} htmlFor={`${id}-note`}>{t('Note (optional)')}</label>
            <textarea id={`${id}-note`} className={`input-field ${styles.note}`} value={note} maxLength={MAX_REPORT_NOTE} rows={3}
              onChange={(e) => setNote(e.target.value)} />
            <p className={box.text}>{t('The answer is marked on your computer. Nothing is sent anywhere else.')}</p>
            {failed && <p className={styles.error} role="alert">{t('The report could not be saved. Please try again.')}</p>}
            <div className={box.buttons}>
              {report && <button type="button" className="btn-secondary" onClick={() => save(null)}>{t('Take back the report')}</button>}
              <button type="button" className="btn-secondary" onClick={() => setOpen(false)} data-autofocus>{t('Cancel')}</button>
              <button type="button" className="btn-primary" disabled={!reason} onClick={() => save({ reason, note })}>{t('Report')}</button>
            </div>
          </DialogBox>
        </div>
      )}
    </>
  );
}

// A question before an action that cannot be undone, in the app's own look and language (not the browser's confirm(),
// whose OK/Cancel buttons come from Windows in the system language). alertdialog, focus starts on the safe button,
// Escape and Cancel answer no. Opened on top of another dialog it is the one that gets the keys (useDialog stack).
import React, { useId } from 'react';
import DialogBox from './DialogBox';
import { useEscape } from '../utils/useEscape';
import styles from './ConfirmDialog.module.css';
import { t } from '../i18n';

export default function ConfirmDialog({ title, message, confirmLabel, cancelLabel, danger = true, confirmDisabled = false, onConfirm, onCancel, children }) {
  const id = useId();
  useEscape(onCancel, true); // Escape answers no here, and does not also close the dialog underneath
  return (
    <div className={styles.overlay}>
      <DialogBox className={styles.box} onClose={onCancel} closeOnEscape={false} labelledBy={`${id}-title`} aria-describedby={`${id}-text`} alert>
        <h3 id={`${id}-title`} className={styles.title}>{title}</h3>
        <p id={`${id}-text`} className={styles.text}>{message}</p>
        {children}
        <div className={styles.buttons}>
          <button type="button" className="btn-secondary" onClick={onCancel} data-autofocus>{cancelLabel || t('Cancel')}</button>
          <button type="button" className={danger ? 'btn-danger' : 'btn-primary'} onClick={onConfirm} disabled={confirmDisabled}>{confirmLabel}</button>
        </div>
      </DialogBox>
    </div>
  );
}

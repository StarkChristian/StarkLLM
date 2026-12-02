import React from 'react';
import { ShieldCheck, X } from 'lucide-react';
import { isolate } from '../utils/bidi';
import { t } from '../i18n';
import styles from './DocbankOffer.module.css';

// "This looks like a passport. Keep it in the document bank?" Shown after a document was added to a workspace, and
// only when the engine recognised its kind with certainty (fixed rules over the text read on this PC, no model).
// Nothing is stored by this card: "Yes" opens the bank and the sheet where the user checks the kind and the fields.
export default function DocbankOffer({ offer, onYes, onNo, onOtherKind, onNever }) {
  if (!offer) return null;
  return (
    <aside className={styles.card} role="region" aria-label={t('Document bank')}>
      <div className={styles.head}>
        <ShieldCheck size={20} className={styles.icon} />
        <p className={styles.text}>
          <strong>{t('{name} looks like this kind of document: {kind}.', { name: isolate(offer.name || ''), kind: isolate(offer.kindName || '') })}</strong>
          {' '}{t('Keep it in the document bank? There it is locked and the assistant cannot read it.')}
        </p>
        <button type="button" className={styles.close} onClick={onNo} aria-label={t('Close')} title={t('Close')}><X size={16} /></button>
      </div>
      <div className={styles.buttons}>
        <button type="button" className="btn-primary" onClick={onYes}>{t('Yes')}</button>
        <button type="button" className="btn-secondary" onClick={onNo}>{t('No')}</button>
        <button type="button" className="btn-secondary" onClick={onOtherKind}>{t('Another kind')}</button>
        <button type="button" className={styles.never} onClick={onNever}>{t('Do not ask again for this kind')}</button>
      </div>
    </aside>
  );
}

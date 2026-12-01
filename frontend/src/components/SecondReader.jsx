import React from 'react';
import { Check, ScanSearch, X } from 'lucide-react';
import { UI_LOCALE, gregorian } from '../utils/locale';
import { isolate } from '../utils/bidi';
import { isDay, toCheck } from '../utils/secondReader';
import { t } from '../i18n';
import styles from './SecondReader.module.css';

// "Please check" of a letter in the inbox: what the AI model on this PC found beside the rules (backend:
// second_reader_store.py). Each value links to its line in the letter. Nothing here counts until the user says so.
const FIELD_LABEL = {
  sender: t('From'),
  letter_date: t('Letter date'),
  amount_due: t('Sum due'),
  deadlines: t('Deadline'),
  references: t('Reference'),
};

const fmtDate = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString(UI_LOCALE);

function Value({ item, value }) {
  if (!isDay(item)) return <bdi>{value.value}</bdi>;
  if (value.ambiguous) return <bdi>{value.literal}</bdi>;
  return <span title={gregorian(value.value)}>{fmtDate(value.value)}</span>;
}

export default function SecondReader({ doc, onOpen, onDecide }) {
  const items = toCheck(doc);
  if (items.length === 0) return null;
  const link = (item, value, key) => (
    <button key={key} type="button" className={styles.value} dir="auto" onClick={() => onOpen(value)} title={t('Show on page {page}: {text}', { page: value.page, text: isolate(value.text) })}>
      <Value item={item} value={value} />
    </button>
  );
  return (
    <section className={styles.box} aria-label={t('Please check')}>
      <strong className={styles.head}><ScanSearch size={14} /> {t('Please check')}</strong>
      <p className={styles.hint}>
        {t('The AI model on this PC also read this letter and found the values below in it. Until you confirm a value, it is used for no deadline, reminder or calendar entry.')}
      </p>
      <ul className={styles.list}>
        {items.map((item) => {
          const name = `${FIELD_LABEL[item.field]}: ${item.ambiguous ? item.literal : isDay(item) ? fmtDate(item.value) : item.value}`;
          return (
            <li key={`${item.field}-${item.key}`} className={styles.item}>
              <span className={styles.label}>{FIELD_LABEL[item.field]}</span>
              {link(item, item, 'second')}
              {item.status === 'conflict' && (
                <span className={styles.other}>
                  {t('The rules read:')} {item.rule.map((r, i) => link(item, r, i))}
                </span>
              )}
              <span className={styles.actions}>
                <button type="button" className={styles.yes} onClick={() => onDecide(item, true)} aria-label={`${t('Right')}: ${name}`}><Check size={13} /> {t('Right')}</button>
                <button type="button" className={styles.no} onClick={() => onDecide(item, false)} aria-label={`${t('Not right')}: ${name}`}><X size={13} /> {t('Not right')}</button>
              </span>
            </li>
          );
        })}
      </ul>
      {items.some((i) => i.status === 'conflict') && (
        <p className={styles.hint}>{t('The two readings of this letter disagree. Please look in the letter which value is right.')}</p>
      )}
    </section>
  );
}

// the small mark behind a value of the rules that the second reader contradicts
export function CheckMark({ value }) {
  if (!value?.check) return null;
  return <span className={styles.mark} title={t('The two readings of this letter disagree. Please look in the letter which value is right.')}>{t('Please check')}</span>;
}

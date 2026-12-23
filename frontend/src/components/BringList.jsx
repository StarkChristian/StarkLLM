// The checklist of an appointment letter in the inbox: what to bring (engine: services/what_to_bring.py). What the
// letter asks for stands first, word for word, each with a link to its place in the letter; general hints stand apart
// under their own label, so nobody takes them for a demand of the letter. The ticks are the user's, kept on this PC.
import React, { useState } from 'react';
import { ClipboardList } from 'lucide-react';
import { t } from '../i18n';
import { bringRows, loadTicks, saveTicks } from '../utils/whatToBring';
import styles from './Inbox.module.css';

export default function BringList({ letterKey, bring, onOpen }) {
  const [ticks, setTicks] = useState(() => loadTicks(letterKey, localStorage));
  const rows = bringRows(bring, t);
  if (!bring) return null;
  const toggle = (key) => {
    const next = new Set(ticks);
    if (next.has(key)) next.delete(key); else next.add(key);
    setTicks(next);
    saveTicks(letterKey, next, localStorage);
  };
  const row = (r) => (
    <li key={r.key} className={styles.bringRow}>
      <label>
        <input type="checkbox" checked={ticks.has(r.key)} onChange={() => toggle(r.key)} />
        <bdi dir="auto" className={ticks.has(r.key) ? styles.bringTicked : undefined}>{r.text}</bdi>
      </label>
      {r.fromLetter && onOpen && (
        <button type="button" className={styles.bringSource} onClick={() => onOpen(r.item)} title={r.item.quote}>
          {t('Page {page}', { page: r.item.page })}
        </button>
      )}
    </li>
  );
  const fromLetter = rows.filter((r) => r.fromLetter);
  const general = rows.filter((r) => !r.fromLetter);
  return (
    <section className={styles.bring} aria-label={t('What to bring')}>
      <h3 className={styles.bringTitle}><ClipboardList size={14} aria-hidden="true" /> {t('What to bring')}</h3>
      {fromLetter.length > 0 ? (
        <>
          <p className={styles.bringLabel}>{t('The letter asks for:')}</p>
          <ul className={styles.bringList}>{fromLetter.map(row)}</ul>
        </>
      ) : <p className={styles.bringLabel}>{t('The letter does not say what to bring.')}</p>}
      {general.length > 0 && (
        <>
          <p className={styles.bringLabel}>{t('General hints, not from the letter:')}</p>
          <ul className={styles.bringList}>{general.map(row)}</ul>
        </>
      )}
    </section>
  );
}

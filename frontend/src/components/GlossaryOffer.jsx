// Under the newest answer: the user's message asked "always translate Nebenkosten as service charges". The engine finds
// the pair (POST /glossary/offer, services/glossary.py); the card asks before anything is saved. Yes adds it to My words
// (Settings > Answers and AI model); No closes the card.
import React, { useEffect, useState } from 'react';
import styles from './SiteOffer.module.css';
import { t } from '../i18n';
import { glossaryOfferAnswered, offerQuestion, rejectionText, rememberGlossaryOffer } from '../utils/glossary';

export default function GlossaryOffer({ token, question }) {
  const [offers, setOffers] = useState([]);
  const [state, setState] = useState('');   // '' asking, 'saving', 'saved', or the text of a problem
  useEffect(() => {
    setOffers([]); setState('');
    if (!token || !question || glossaryOfferAnswered(question, sessionStorage)) return undefined;
    let live = true;
    fetch('/api/v1/glossary/offer', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ message: question }) })
      .then((r) => (r.ok ? r.json() : { offers: [] }))
      .then((d) => { if (live) setOffers(d.offers || []); })
      .catch(() => {});
    return () => { live = false; };
  }, [token, question]);
  if (!offers.length) return null;

  const close = () => { rememberGlossaryOffer(question, sessionStorage); setOffers([]); };
  const save = async () => {
    setState('saving');
    for (const o of offers) {
      try {
        const r = await fetch('/api/v1/glossary', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ source: o.source, target: o.target }) });
        if (!r.ok) {
          const d = await r.json().catch(() => ({}));
          setState(rejectionText(d?.detail?.code, t));
          return;
        }
      } catch { setState(rejectionText('', t)); return; }
    }
    rememberGlossaryOffer(question, sessionStorage);
    setState('saved');
  };
  if (state === 'saved') {
    return <div className={styles.box} role="status"><p className={styles.note}>{t('Saved in My words. You can change it in Settings > Answers and AI model.')}</p></div>;
  }
  const busy = state === 'saving';
  return (
    <div className={styles.box} role="group" aria-label={t('Save in My words?')}>
      {offers.map((o) => <p key={o.source} className={styles.note}><bdi>{offerQuestion(o, t)}</bdi></p>)}
      <p className={styles.note}><strong>{t('Save in My words?')}</strong></p>
      <div className={styles.buttons}>
        <button type="button" className={styles.primary} disabled={busy} onClick={save}>{t('Yes, save')}</button>
        <button type="button" disabled={busy} onClick={close}>{t('No, thanks')}</button>
      </div>
      {state && !busy && <p className={styles.problem} role="alert">{state}</p>}
    </div>
  );
}

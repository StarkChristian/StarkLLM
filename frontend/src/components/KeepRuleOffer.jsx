// Under the newest answer: the user's message set something for all chats ("always answer me in Persian", "call me
// Hossein Agha"). The engine finds it (POST /auth/rule-offer, services/answer_persona.py); the card asks "Keep this for
// all chats?". Yes saves only that value in Settings > Answers; No closes the card. Nothing is ever saved silently.
import React, { useEffect, useState } from 'react';
import styles from './SiteOffer.module.css';
import { t, language } from '../i18n';
import { offerAnswered, offerBody, offerText, rememberOfferAnswered } from '../utils/answerPersona';

export default function KeepRuleOffer({ token, question }) {
  const [offers, setOffers] = useState([]);
  const [state, setState] = useState('');   // '' asking, 'saving', 'saved', 'failed'
  useEffect(() => {
    setOffers([]); setState('');
    if (!token || !question || offerAnswered(question, sessionStorage)) return undefined;
    let live = true;
    fetch('/api/v1/auth/rule-offer', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ message: question }) })
      .then((r) => (r.ok ? r.json() : { offers: [] }))
      .then((d) => { if (live) setOffers(d.offers || []); })
      .catch(() => {});
    return () => { live = false; };
  }, [token, question]);
  if (!offers.length) return null;

  const close = () => { rememberOfferAnswered(question, sessionStorage); setOffers([]); };
  const keep = async () => {
    setState('saving');
    const body = Object.assign({}, ...offers.map(offerBody));
    try {
      const r = await fetch('/api/v1/auth/instructions', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify(body) });
      if (!r.ok) throw new Error(String(r.status));
      rememberOfferAnswered(question, sessionStorage);
      setState('saved');
    } catch { setState('failed'); }
  };
  if (state === 'saved') {
    return <div className={styles.box} role="status"><p className={styles.note}>{t('Saved. You can change it in Settings > Answers and AI model.')}</p></div>;
  }
  return (
    <div className={styles.box} role="group" aria-label={t('Keep this for all chats?')}>
      {offers.map((o) => <p key={o.kind} className={styles.note}>{offerText(o, t, language())}</p>)}
      <p className={styles.note}><strong>{t('Keep this for all chats?')}</strong></p>
      <div className={styles.buttons}>
        <button type="button" className={styles.primary} disabled={state === 'saving'} onClick={keep}>{t('Yes, for all chats')}</button>
        <button type="button" disabled={state === 'saving'} onClick={close}>{t('No, thanks')}</button>
      </div>
      {state === 'failed' && <p className={styles.problem} role="alert">{t('This could not be saved. Please try again.')}</p>}
    </div>
  );
}

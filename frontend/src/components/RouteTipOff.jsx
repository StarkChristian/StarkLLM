// Under the newest answer: the tip that names a better model for the language of the message comes back in every new
// chat while only the model with tools is installed (Persian, Turkish; backend/app/services/model_route.py). The engine
// tells whether this answer holds it (POST /chat/route-tip); "Don't show again" turns it off (PUT /chat/route-tips).
// Nothing is downloaded from here.
import React, { useEffect, useState } from 'react';
import styles from './SiteOffer.module.css';
import { t } from '../i18n';

export default function RouteTipOff({ token, answer }) {
  const [state, setState] = useState('');   // '' nothing to offer, 'offer', 'saving', 'saved', 'failed'
  useEffect(() => {
    setState('');
    if (!token || !answer) return undefined;
    let live = true;
    fetch('/api/v1/chat/route-tip', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ text: answer.slice(0, 2000) }) })
      .then((r) => (r.ok ? r.json() : {}))
      .then((d) => { if (live && d.offer) setState('offer'); })
      .catch(() => {});
    return () => { live = false; };
  }, [token, answer]);
  if (!state) return null;
  if (state === 'saved') {
    return <div className={styles.box} role="status"><p className={styles.note}>{t('Saved')}</p></div>;
  }
  const off = async () => {
    setState('saving');
    try {
      const r = await fetch('/api/v1/chat/route-tips', { method: 'PUT', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ show: false }) });
      if (!r.ok) throw new Error(String(r.status));
      setState('saved');
    } catch { setState('failed'); }
  };
  return (
    <div className={styles.box}>
      <div className={styles.buttons}>
        <button type="button" disabled={state === 'saving'} onClick={off}>{t("Don't show again")}</button>
      </div>
      {state === 'failed' && <p className={styles.problem} role="alert">{t('This could not be saved. Please try again.')}</p>}
    </div>
  );
}

import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle, Search } from 'lucide-react';
import styles from './Settings.module.css';
import { t } from '../i18n';
import { foundText } from './N8nSetupSteps';
import { ltr, checkWhileTyping } from '../utils/n8nSetup';

// The address of the user's n8n, the first thing in Settings › Local Tools › Your own n8n: it is checked by itself, and
// only when n8n is there the panel shows the sign-in (owner's case, 19 Dec 2026: the field had port 5678, n8n was on 5679).
// setup: what is at the address (bridge.setup), null while it is not known. onCheck looks again; onUse takes a found one.
export default function N8nAddress({ url, hosts, setup, checking, errorText, onUrl, onHosts, onCheck, onUse, find }) {
  const [looking, setLooking] = useState(false);
  const [here, setHere] = useState(null); // the n8n found on this PC: addresses; null: not looked
  const check = useRef(onCheck);
  useEffect(() => { check.current = onCheck; });
  // an address of this PC, or pasted JSON, is checked shortly after the typing; any other when the user leaves the field,
  // so that no half-typed address of the home network is asked
  const typed = useRef(false);
  useEffect(() => {
    if (!typed.current || !checkWhileTyping(url)) return undefined;
    const timer = setTimeout(() => check.current(), 800);
    return () => clearTimeout(timer);
  }, [url]);
  const change = (v) => { typed.current = true; setHere(null); onUrl(v); };
  const take = (address) => { typed.current = false; setHere(null); onUse(address); };
  const look = async () => {
    setLooking(true);
    try {
      const r = await find();
      const found = (r && r.found) || [];
      if (found.length === 1) take(found[0]); else setHere(found);
    } catch { setHere([]); } finally { setLooking(false); }
  };
  const found = setup && !setup.error ? setup.found : '';
  const text = setup && setup.error ? errorText(setup.error) : foundText(found, setup ? setup.origin : '');
  const good = found === 'n8n';
  return (
    <div style={{ display: 'grid', gap: '0.5rem', maxWidth: 560, margin: '0.6rem 0 0.9rem' }}>
      <label className={styles.label} htmlFor="n8n-url">{t('Address of n8n')}</label>
      <input id="n8n-url" placeholder="http://127.0.0.1:5678" value={url} onChange={(e) => change(e.target.value)} spellCheck={false} dir="ltr"
        aria-describedby="n8n-url-state" onBlur={onCheck} onKeyDown={(e) => { if (e.key === 'Enter') onCheck(); }} />
      <div id="n8n-url-state" role="status" style={{ fontSize: '0.88rem', color: good ? 'var(--success, #10b981)' : text ? 'var(--warning, #b45309)' : 'var(--text-secondary)' }}>
        {text ? <>{good ? <CheckCircle size={14} aria-hidden="true" /> : <AlertTriangle size={14} aria-hidden="true" />} {text}</> : checking ? t('Checking…') : ''}
      </div>
      {find && setup && !setup.running && setup.error !== 'offline' && (
        <div style={{ display: 'grid', gap: 6, justifyItems: 'start' }}>
          <button type="button" className="btn-secondary" onClick={look} disabled={looking}><Search size={14} /> {looking ? t('Looking…') : t('Look for n8n on this PC')}</button>
          {here && here.length === 0 && <span role="status" style={{ fontSize: '0.85rem' }}>{t('No n8n found on the usual ports of this PC (5678 to 5680). Open n8n in your browser and copy the address from its address bar.')}</span>}
          {here && here.map((a) => <button key={a} type="button" className="btn-secondary" onClick={() => take(a)}>{t('Use {address}', { address: ltr(a) })}</button>)}
        </div>
      )}
      <label className={styles.label} htmlFor="n8n-hosts">{t('Other hosts (optional)')}</label>
      <textarea id="n8n-hosts" rows={2} spellCheck={false} dir="ltr" value={hosts} onChange={(e) => onHosts(e.target.value)} onBlur={onCheck} placeholder="n8n.example.org" />
      <span style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
        {t('Only if your n8n runs outside this PC and your home network: one host name per line. Such a host must use https://.')}
      </span>
    </div>
  );
}

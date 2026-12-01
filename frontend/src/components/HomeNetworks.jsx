import React, { useCallback, useEffect, useState } from 'react';
import { Check, Home } from 'lucide-react';
import styles from './WhatWorks.module.css';
import { t } from '../i18n';
import ConfirmDialog from './ConfirmDialog';

// Settings > Privacy & network (desktop app): the networks the user confirmed as home, for "Home network only".
export const homeBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.homeNetworks) || null;

export default function HomeNetworks() {
  const bridge = homeBridge();
  const [data, setData] = useState(null);
  const [asking, setAsking] = useState(null);
  const load = useCallback(() => { if (bridge) bridge.get().then((d) => d && !d.error && setData(d)).catch(() => {}); }, [bridge]);
  useEffect(() => { load(); return bridge && bridge.onChange ? bridge.onChange(load) : undefined; }, [bridge, load]);
  if (!bridge || !data) return null;
  const take = (p) => p.then((d) => (d && !d.error ? setData(d) : load())).catch(load);
  return (
    <section className={styles.box} aria-labelledby="home-networks-title">
      <h3 id="home-networks-title">{t('Home networks')}</h3>
      <p className={styles.note}>{t('"Home network only" lets your phone and devices at home through, only in networks you confirm here. Anywhere else it refuses them too.')}</p>
      <ul className={styles.list}>
        {data.here.length === 0 && <li><span className={styles.name}>{t('No network that could be a home was found.')}</span></li>}
        {data.here.map((n) => (
          <li key={n.id}>
            <span className={styles.name}><bdi>{n.name}</bdi>
              <span className={styles.sub}>{n.known && n.allowed ? t('You are in this network now. It is confirmed as home.') : t('You are in this network now.')}</span>
              {!n.allowed && <span className={styles.sub}>{t('Windows treats this network as public, so it cannot be a home network.')}</span>}
            </span>
            {n.known && n.allowed
              ? <span className={styles.state}><Check size={14} aria-hidden="true" /> {t('at home')}</span>
              : n.allowed && <button type="button" className="btn-secondary" onClick={() => setAsking(n)}><Home size={14} aria-hidden="true" /> {t('This is my home network')}</button>}
            {n.known && <button type="button" className="btn-secondary" onClick={() => take(bridge.forget(n.id))}>{t('Remove')}</button>}
          </li>
        ))}
        {data.homes.filter((h) => !h.here).map((h) => (
          <li key={h.id}>
            <span className={styles.name}><bdi>{h.name}</bdi><span className={styles.sub}>{t('Confirmed as home. You are not there now.')}</span></span>
            <button type="button" className="btn-secondary" onClick={() => take(bridge.forget(h.id))}>{t('Remove')}</button>
          </li>
        ))}
      </ul>
      {asking && (
        <ConfirmDialog title={t('Is this your home network?')} danger={false}
          message={t('With "Home network only", devices in the network "{name}" can then reach StarkLLM. Say yes only at home, not in a cafe, a hotel or an office.', { name: asking.name })}
          confirmLabel={t('Yes, my home')} cancelLabel={t('No')}
          onConfirm={() => { take(bridge.confirm(asking.id)); setAsking(null); }} onCancel={() => setAsking(null)} />
      )}
    </section>
  );
}

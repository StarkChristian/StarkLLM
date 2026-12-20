import React, { useState, useEffect } from 'react';
import styles from './SettingsParts.module.css';
import { t } from '../i18n';
import { isolate } from '../utils/bidi';
import { hostOf, keyStatus, originOf, removeKey } from '../utils/cloudKey';

// Settings > Answers and AI model > For experts: the key of an online AI service. The field is only for a new key; a saved one is never shown.
// reload: changes when the settings were saved; failed: the key could not be saved.
export default function CloudKeyField({ token, address, value, onChange, reload, failed }) {
  const [state, setState] = useState(null);
  const [removed, setRemoved] = useState(0);
  useEffect(() => {
    let here = true;
    keyStatus(token).then((s) => { if (here) setState(s); });
    return () => { here = false; };
  }, [token, reload, removed]);

  const place = state ? state.place : '';
  const host = state && state.address ? isolate(hostOf(state.address)) : '';
  const other = Boolean(place && place !== 'old' && originOf(state.address) !== originOf(address));
  return (
    <div className={styles.field}>
      <label htmlFor="set-field-7"><b>{t('Key')}</b> <span className={styles.technical} dir="ltr">{'API Key'}</span></label>
      <input id="set-field-7" type="password" className={styles.input} autoComplete="off" dir="ltr"
        placeholder={place ? '••••••••' : 'sk-...'} value={value} onChange={(e) => onChange(e.target.value)} aria-describedby="set-field-7-state" />
      <div id="set-field-7-state" role="status">
        {place === 'store' && <p className={styles.hint}>{t('A key for {host} is saved in the protected key store of this computer. It is not shown again; a new key replaces it.', { host })}</p>}
        {place === 'old' && <p className={styles.hint}>{t('A key of an earlier version is still kept in this window, because there is no protected place for it here. You can remove it.')}</p>}
        {state && !state.safe && place !== 'old' && (
          <p className={styles.hint}>{window.starkllmDesktop?.cloudKey
            ? t('This computer has no protected place for the key. It is kept only until StarkLLM is closed.')
            : t('This page has no protected place for the key; the StarkLLM desktop app has one. The key is kept only until this page is closed or loaded again.')}</p>
        )}
        {other && <p className={styles.hint}>{t('The saved key is for {host} and is sent to no other address. Enter the key for the new address.', { host })}</p>}
        {failed && <p className={styles.hint} role="alert">{t('The key could not be saved. Check it and try again.')}</p>}
      </div>
      {place && <button type="button" className={styles.button} style={{ justifySelf: 'start' }} onClick={async () => { await removeKey(token); setRemoved((n) => n + 1); }}>{t('Remove key')}</button>}
    </div>
  );
}

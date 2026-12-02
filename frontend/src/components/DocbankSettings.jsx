import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ShieldCheck, Loader } from 'lucide-react';
import styles from './Settings.module.css';
import { t, language } from '../i18n';
import { kindIndex } from '../utils/docbank';
import { bankCall, openBank, lockBank, desktopBank } from '../utils/docbankApi';
import { countryName, problemText } from './DocumentBank';

// Settings > Document bank: the lock the user chooses, the country packs, and the kinds StarkLLM no longer asks about.

const card = { background: 'var(--bg-tertiary)', border: '1px solid var(--border-color)', borderRadius: 12, padding: 20, display: 'flex', flexDirection: 'column', gap: 12 };
const choice = { display: 'flex', alignItems: 'flex-start', gap: 10, lineHeight: 1.5 };

export default function DocbankSettings({ token }) {
  const [status, setStatus] = useState(null);
  const [packs, setPacks] = useState([]);
  const [device, setDevice] = useState(null);       // { available } from the desktop app; null in a browser
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const index = useMemo(() => kindIndex(packs), [packs]);

  const load = useCallback(async () => {
    const [s, k] = await Promise.all([bankCall(token, '/status'), bankCall(token, `/kinds?lang=${encodeURIComponent(language())}`)]);
    if (s.ok) setStatus(s.data);
    if (k.ok) setPacks(k.data.packs);
  }, [token]);

  useEffect(() => {
    load();
    const bridge = desktopBank();
    if (bridge) bridge.lockInfo().then((info) => setDevice(info && !info.error ? info : null)).catch(() => setDevice(null));
  }, [load]);

  const put = async (json) => {
    const r = await bankCall(token, '/settings', { method: 'PUT', json });
    if (r.ok) setStatus((old) => ({ ...old, ...r.data }));
    return r;
  };

  // The lock is changed from inside the open bank only: the lock in use is passed first, then the new one is set.
  const chooseLock = async (mode) => {
    if (busy || !status || status.lock_mode === mode) return;
    setBusy(true);
    setNote('');
    let problem = '';
    if (status.lock_mode) {
      const opened = await openBank(token, status.lock_mode, t('StarkLLM: change the lock of the document bank'));
      if (!opened.ok) problem = opened.reason;
    }
    if (!problem) {
      const r = await put({ lock_mode: mode });
      if (!r.ok) problem = r.code;
    }
    await lockBank(token);
    setNote(problem ? problemText(problem) : '');
    setBusy(false);
  };

  if (!status) {
    return <div className={styles.panel}><div className={styles.panelHeader}><ShieldCheck size={20} /><h2>{t('Document bank')}</h2></div><Loader size={18} className="spinner" /></div>;
  }
  const canConfirm = Boolean(device && device.available);
  const mode = status.lock_mode;
  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <ShieldCheck size={20} />
        <h2>{t('Document bank')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('The document bank keeps lasting personal documents, encrypted with a key of its own. The assistant, the search, web tasks, tools, other programs and your phone cannot read it. A copy leaves it only when you export one document yourself.')}
      </p>

      <div style={card}>
        <strong>{t('Lock of the document bank')}</strong>
        <label style={choice}>
          <input type="radio" name="docbank-lock" checked={mode === 'device'} disabled={busy || (!canConfirm && mode !== 'device')} onChange={() => chooseLock('device')} />
          <span>
            {t('Confirm with this PC every time the bank is opened')}
            <span className={styles.hint} style={{ display: 'block' }}>{t('Windows asks for your fingerprint, your face or your Windows PIN (Windows Hello). StarkLLM never sees them; it only learns that Windows said yes.')}</span>
          </span>
        </label>
        {!canConfirm && (
          <div className={styles.hint}>
            {device
              ? t('This PC has no Windows Hello set up. You can set it up in the Windows settings under Accounts › Sign-in options. Until then the protection of StarkLLM is the lock.')
              : t('The confirmation by this PC only works in the StarkLLM desktop app.')}
          </div>
        )}
        <label style={choice}>
          <input type="radio" name="docbank-lock" checked={mode === 'app'} disabled={busy} onChange={() => chooseLock('app')} />
          <span>
            {t('The protection of StarkLLM only')}
            <span className={styles.hint} style={{ display: 'block' }}>{t('The bank opens with one click. Whoever can use StarkLLM on this PC while it is unlocked can open the bank too.')}</span>
          </span>
        </label>
        {!mode && <div className={styles.hint}>{t('Nothing chosen yet: the first time you open the bank, StarkLLM uses the confirmation by this PC if the PC has one.')}</div>}
        <div className={styles.hint}>{t('The bank locks itself after {minutes} minutes without use, and whenever you leave its page.', { minutes: status.idle_minutes })}</div>
        {note && <div className={styles.hint} role="status" style={{ color: 'var(--danger)' }}>{note}</div>}
      </div>

      <div style={card}>
        <strong>{t('Countries')}</strong>
        <div className={styles.hint}>{t('Each country brings its own kinds of documents (for Germany: tax number, payslip, residence permit and more). General kinds such as contracts are always there.')}</div>
        {packs.filter((p) => p.country).map((p) => (
          <label key={p.pack} style={choice}>
            <input type="checkbox" checked={status.packs.includes(p.pack)} disabled={busy}
              onChange={(e) => put({ packs: e.target.checked ? [...status.packs, p.pack] : status.packs.filter((x) => x !== p.pack) }).then(load)} />
            <span>{countryName(p.country)}</span>
          </label>
        ))}
      </div>

      <div style={card}>
        <strong>{t('Questions after adding a document')}</strong>
        <div className={styles.hint}>{t('When you add a document to a workspace and StarkLLM is sure what kind it is, it asks whether to keep it in the document bank. It never stores anything there without your yes.')}</div>
        {status.muted_kinds.length === 0
          ? <div className={styles.hint}>{t('StarkLLM asks for every kind it recognises.')}</div>
          : status.muted_kinds.map((id) => (
            <div key={id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
              <span>{t('No question for: {kind}', { kind: (index[id] || {}).name || id })}</span>
              <button type="button" className="btn-secondary" disabled={busy} onClick={() => put({ unmute_kind: id })}>{t('Ask again')}</button>
            </div>
          ))}
      </div>
    </div>
  );
}

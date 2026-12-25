import React, { useEffect, useRef, useState } from 'react';
import { X, ScanLine, RotateCw, ArrowLeft, ArrowRight, Trash2, Search, Loader, Check } from 'lucide-react';
import { t } from '../i18n';
import { withShownNames } from '../utils/givenNames';
import { useEscape } from '../utils/useEscape';
import { count } from '../utils/locale';
import { errorCode, startChoices, moved, parseAddress, POLL_MS } from '../utils/scanWindow';
import { errorText, defaultName } from '../utils/scanTexts';
import HelpButton from './HelpButton';
import styles from './ScanDialog.module.css';

// Inbox > "Scan a letter" (docs/design/eyes.md 2.2): a scanner on the home network (eSCL, no driver) scans the pages,
// the user checks, turns, orders or removes them, and "Add to inbox" makes one PDF that is read like an upload. The
// pages stay in the engine's memory until then; closing the window drops them. Nothing goes beyond the home network.

const API = '/api/v1/scanner';

export default function ScanDialog({ token, workspace = null, onClose, onAdded }) {
  const headers = { Authorization: `Bearer ${token}` };
  const json = { ...headers, 'Content-Type': 'application/json' };
  const [devices, setDevices] = useState(null);      // { saved: [], found: [], offline }
  const [searching, setSearching] = useState(false);
  const [address, setAddress] = useState('');
  const [scanner, setScanner] = useState(null);      // { id, name, abilities, status }
  const [choices, setChoices] = useState(startChoices(null));
  const [workspaces, setWorkspaces] = useState([]);
  const [wsId, setWsId] = useState(workspace?.id || null);
  const [session, setSession] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const live = useRef(null);
  const sessionId = useRef(null);   // for closing: the session to drop
  useEffect(() => { sessionId.current = session?.id || null; }, [session]);

  const call = async (path, options = {}) => {
    const res = await fetch(`${API}${path}`, { headers: options.body ? json : headers, ...options });
    let body = null;
    try { body = await res.json(); } catch { body = null; }
    if (!res.ok) throw Object.assign(new Error('scanner'), { code: errorCode(res.status, body) });
    return body;
  };
  const fail = (e) => setError(errorText(e.code));

  const close = () => {
    if (sessionId.current && !result) fetch(`${API}/sessions/${sessionId.current}`, { method: 'DELETE', headers }).catch(() => {});
    onClose();
  };
  useEscape(close, true);

  const search = async () => {
    setSearching(true);
    setError('');
    try { setDevices(await call('/devices?search=1')); } catch (e) { fail(e); } finally { setSearching(false); }
  };

  useEffect(() => {
    let alive = true;
    call('/devices').then((d) => {
      if (!alive) return;
      setDevices(d);
      if (!d.saved.length && !d.offline) search();
    }).catch((e) => { if (alive) fail(e); });
    fetch('/api/v1/workspaces', { headers })
      .then((r) => (r.ok ? r.json() : []))
      .then((list) => {
        if (!alive) return;
        const spaces = withShownNames(list, t).map((w) => ({ id: w.id, name: w.name }));
        setWorkspaces(spaces);
        setWsId((cur) => cur || spaces[0]?.id || null);
      })
      .catch(() => {});
    return () => { alive = false; };
  }, [token]);

  // while the scanner works, the window asks the engine every second
  useEffect(() => {
    if (session?.state !== 'scanning') return undefined;
    const timer = setTimeout(async () => {
      try {
        const next = await call(`/sessions/${session.id}`);
        setSession(next);
        if (next.state === 'error') setError(errorText(next.error));
        if (next.state === 'ready') live.current?.focus();
      } catch (e) { fail(e); setSession(null); }
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [session]);

  const choose = async (id) => {
    setBusy(true);
    setError('');
    try {
      const st = await call(`/devices/${id}/status`);
      setScanner({ id, name: st.scanner.name || st.scanner.host, abilities: st.abilities, status: st.status });
      setChoices(startChoices(st.abilities));
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const add = async (device) => {
    setBusy(true);
    setError('');
    try {
      const body = device ? { host: device.host, port: device.port, https: device.https, rs: device.rs } : parseAddress(address);
      const r = await call('/devices', { method: 'POST', body: JSON.stringify(body) });
      setDevices((d) => ({ ...(d || {}), saved: [...((d && d.saved) || []), r.scanner], found: ((d && d.found) || []).filter((f) => f !== device) }));
      setBusy(false);
      await choose(r.scanner.id);
    } catch (e) { fail(e); setBusy(false); }
  };

  const forget = async (device) => {
    setBusy(true);
    setError('');
    try {
      await call(`/devices/${device.id}`, { method: 'DELETE' });
      setDevices((d) => ({ ...(d || {}), saved: ((d && d.saved) || []).filter((x) => x.id !== device.id) }));
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const scan = async () => {
    setError('');
    try {
      let s = session;
      if (!s) {
        s = await call('/sessions', { method: 'POST', body: JSON.stringify({ scanner_id: scanner.id, workspace_id: wsId, ...choices }) });
      }
      setSession(await call(`/sessions/${s.id}/scan`, { method: 'POST' }));
    } catch (e) { fail(e); }
  };

  const edit = async (change) => {
    try { setSession(await call(`/sessions/${session.id}`, { method: 'PATCH', body: JSON.stringify(change) })); } catch (e) { fail(e); }
  };

  const finish = async () => {
    setBusy(true);
    setError('');
    try {
      const r = await call(`/sessions/${session.id}/finish`, { method: 'POST', body: JSON.stringify({ name: defaultName() }) });
      setResult(r);
      if (onAdded) onAdded(r);
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const pages = session?.pages || [];
  const ids = pages.map((p) => p.id);
  const scanning = session?.state === 'scanning';
  const abilities = scanner?.abilities || {};
  const choice = (key, value) => setChoices((c) => ({ ...c, [key]: value, ...(key === 'source' && value !== 'Feeder' ? { duplex: false } : {}) }));

  return (
    <div className={styles.overlay} onClick={close}>
      <div className={styles.modal} role="dialog" aria-modal="true" aria-labelledby="scan-title" onClick={(e) => e.stopPropagation()}>
        <div className={styles.header}>
          <h3 id="scan-title" className={styles.title}><ScanLine size={18} /> {t('Scan a letter')}</h3>
          <HelpButton topic="scanning#scan" label={t('Scan a letter')} className={styles.close} size={18} />
          <button className={styles.close} onClick={close} aria-label={t('Close')}><X size={18} /></button>
        </div>

        <div className={styles.body}>
          {error && <p className={styles.error} role="alert">{error}</p>}

          {result ? (
            <p className={styles.done} role="status">
              <Check size={18} /> {result.duplicate ? t('This letter is already in the workspace.') : t('The letter was added to the inbox. StarkLLM is reading it now.')}
            </p>
          ) : !scanner ? (
            <section aria-labelledby="scan-which">
              <h4 id="scan-which" className={styles.step}>{t('Scanner')}</h4>
              {devices?.offline && <p className={styles.note}>{errorText('offline')}</p>}
              <ul className={styles.devices}>
                {(devices?.saved || []).map((d) => (
                  <li key={d.id} className={styles.savedRow}>
                    <button className={styles.device} disabled={busy} onClick={() => choose(d.id)}><bdi>{d.name || d.host}</bdi></button>
                    <button className={styles.forget} disabled={busy} onClick={() => forget(d)}
                      aria-label={`${t('Remove scanner')}: ${d.name || d.host}`} title={t('Remove scanner')}><Trash2 size={15} /></button>
                  </li>
                ))}
                {(devices?.found || []).map((d) => (
                  <li key={`${d.host}:${d.port}`}><button className={styles.device} disabled={busy} onClick={() => add(d)}><bdi>{d.name || d.host}</bdi> <span className={styles.muted}>{t('found on the network')}</span></button></li>
                ))}
              </ul>
              {searching ? (
                <p className={styles.note} role="status"><Loader size={14} className={styles.spin} /> {t('Searching for scanners…')}</p>
              ) : (
                <>
                  {devices && !devices.saved.length && !devices.found.length && (
                    <p className={styles.note}>{t('No scanner found. Check that the scanner is switched on and on the same home network, or type its address below.')}</p>
                  )}
                  <button className="btn-secondary" onClick={search} disabled={busy || devices?.offline}><Search size={15} /> {t('Search again')}</button>
                </>
              )}
              <form className={styles.address} onSubmit={(e) => { e.preventDefault(); if (address.trim()) add(null); }}>
                <label>
                  <span>{t('Address of the scanner, for example 192.168.1.40')}</span>
                  <input dir="ltr" value={address} onChange={(e) => setAddress(e.target.value)} maxLength={253} autoComplete="off" spellCheck={false} />
                </label>
                <button type="submit" className="btn-secondary" disabled={busy || !address.trim()}>{t('Add scanner')}</button>
              </form>
              <p className={styles.muted}>{t('Your scanner can also save into a folder: Settings > Letters from a folder.')}</p>
            </section>
          ) : (
            <section aria-labelledby="scan-place">
              <h4 id="scan-place" className={styles.step}><bdi>{scanner.name}</bdi></h4>
              <div className={styles.choices}>
                {abilities.flatbed && abilities.feeder && (
                  <fieldset className={styles.group} disabled={!!session}>
                    <legend>{t('Where is the letter?')}</legend>
                    <label className={styles.check}><input type="radio" name="scan-source" checked={choices.source === 'Platen'} onChange={() => choice('source', 'Platen')} /> {t('On the glass')}</label>
                    <label className={styles.check}><input type="radio" name="scan-source" checked={choices.source === 'Feeder'} onChange={() => choice('source', 'Feeder')} /> {t('In the feeder')}</label>
                  </fieldset>
                )}
                <fieldset className={styles.group} disabled={!!session}>
                  <legend>{t('Colour')}</legend>
                  <label className={styles.check}><input type="radio" name="scan-color" checked={choices.color === 'Grayscale8'} onChange={() => choice('color', 'Grayscale8')} /> {t('Grey (best for reading)')}</label>
                  {abilities.color && <label className={styles.check}><input type="radio" name="scan-color" checked={choices.color === 'RGB24'} onChange={() => choice('color', 'RGB24')} /> {t('Colour')}</label>}
                </fieldset>
                {abilities.two_sided && choices.source === 'Feeder' && (
                  <label className={styles.check}><input type="checkbox" checked={choices.duplex} disabled={!!session} onChange={(e) => choice('duplex', e.target.checked)} /> {t('Both sides')}</label>
                )}
                <label className={styles.field}>
                  <span>{t('Workspace')}</span>
                  <select value={wsId || ''} disabled={!!session} onChange={(e) => setWsId(Number(e.target.value))}>
                    {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                  </select>
                </label>
              </div>
              <p className={styles.note}>
                {choices.source === 'Feeder'
                  ? t('Put the pages into the feeder as the picture on the scanner shows.')
                  : t('Put the letter face down on the glass, its top edge at the corner mark.')}
              </p>

              {pages.length > 0 && (
                <ol className={styles.pages} aria-label={t('Pages')}>
                  {pages.map((p, i) => (
                    <li key={p.id} className={styles.page}>
                      <img src={p.preview} alt={t('Page {n} of {total}', { n: count(i + 1), total: count(pages.length) })} />
                      <div className={styles.pageActions}>
                        <button className={styles.iconBtn} disabled={scanning} onClick={() => edit({ rotate: { [p.id]: 90 } })} title={t('Turn')} aria-label={t('Turn')}><RotateCw size={15} /></button>
                        <button className={styles.iconBtn} disabled={scanning || i === 0} onClick={() => edit({ order: moved(ids, p.id, -1) })} title={t('Move earlier')} aria-label={t('Move earlier')}><ArrowLeft size={15} className={styles.flip} /></button>
                        <button className={styles.iconBtn} disabled={scanning || i === pages.length - 1} onClick={() => edit({ order: moved(ids, p.id, 1) })} title={t('Move later')} aria-label={t('Move later')}><ArrowRight size={15} className={styles.flip} /></button>
                        <button className={styles.iconBtn} disabled={scanning} onClick={() => edit({ remove: [p.id] })} title={t('Remove')} aria-label={t('Remove')}><Trash2 size={15} /></button>
                      </div>
                    </li>
                  ))}
                </ol>
              )}
              <p ref={live} tabIndex={-1} className={styles.srOnly} aria-live="polite">
                {scanning ? t('Scanning…') : pages.length ? t('Pages scanned: {count}', { count: count(pages.length) }) : ''}
              </p>
            </section>
          )}
        </div>

        <div className={styles.footer}>
          {result ? (
            <button className="btn-primary" onClick={onClose}>{t('Close')}</button>
          ) : scanner ? (
            <>
              <button className="btn-secondary" onClick={scan} disabled={scanning || busy || !wsId}>
                {scanning ? <><Loader size={15} className={styles.spin} /> {t('Scanning…')}</> : <><ScanLine size={15} /> {pages.length ? t('Scan more pages') : t('Scan')}</>}
              </button>
              <button className="btn-primary" onClick={finish} disabled={!pages.length || scanning || busy}>{t('Add to inbox')}</button>
            </>
          ) : (
            <button className="btn-secondary" onClick={close}>{t('Cancel')}</button>
          )}
        </div>
      </div>
    </div>
  );
}

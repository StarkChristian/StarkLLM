import React, { useEffect, useRef, useState } from 'react';
import { Check, Download, Square } from 'lucide-react';
import styles from './WhatWorks.module.css';
import { t } from '../i18n';
import { UI_LOCALE, count } from '../utils/locale';
import { sizeText } from '../utils/modelFit';
import { prepareItems, runPrepare, spaceProblem, totalBytes } from '../utils/prepare';
import { setOffline } from '../utils/privacy';
import { partName } from './WhatWorks';

// Settings > Privacy & network, while connected: download what the work without internet needs, then (when asked for)
// close by itself. The downloads are the same ones as in the model hub and the other settings pages.

const size = (n) => sizeText(n, UI_LOCALE);

function errorText(code) {
  switch (code) {
    case 'stopped': return t('stopped');
    case 'offline': return t('the connection was closed');
    case 'not_allowed': return t('only the administrator can download this');
    case 'interrupted': return t('the download was interrupted');
    default: return t('failed');
  }
}

export default function PrepareList({ token, data, onChanged, onClosed }) {
  const items = prepareItems(data);
  const missing = items.filter((i) => i.present === false);
  const [chosen, setChosen] = useState(() => new Set(missing.filter((i) => i.on).map((i) => i.key)));
  const [closeAfter, setCloseAfter] = useState(false);
  const [states, setStates] = useState({});
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState('');
  const stop = useRef(null);
  useEffect(() => () => { if (stop.current) stop.current.abort(); }, []); // leaving the page stops the downloads

  if (missing.length === 0) return <p className={styles.note}><Check size={14} aria-hidden="true" /> {t('Everything this list knows is on this PC.')}</p>;

  const toggle = (key) => setChosen((now) => { const next = new Set(now); if (!next.delete(key)) next.add(key); return next; });
  const todo = new Set(missing.filter((i) => chosen.has(i.key) && !i.locked && states[i.key]?.state !== 'done').map((i) => i.key));
  const space = spaceProblem(missing, todo, data.plan?.disk_free);

  const start = async () => {
    stop.current = new AbortController();
    setRunning(true);
    setResult('');
    let r = null;
    try {
      r = await runPrepare({
        items: missing, chosen: todo, token, signal: stop.current.signal,
        onState: (key, s) => setStates((now) => ({ ...now, [key]: s })),
        close: closeAfter ? () => setOffline(token, true) : null,
      });
      // closing takes this list away (it is for the connected state), so the page around it says so
      if (r.closed) onClosed();
      else if (r.ok) setResult(t('Everything you chose is here.'));
      else if (r.stopped) setResult(t('Stopped. The connection was left as it is.'));
      else setResult(t('Not everything could be downloaded, so the connection was left open.'));
    } catch (e) {
      setResult(t('The switch could not be changed: {error}', { error: e.message }));
    }
    setRunning(false);
    stop.current = null;
    if (r && !r.closed && onChanged) onChanged();
  };

  const word = (i) => {
    const s = states[i.key];
    if (!s) return t('about {size}', { size: size(i.bytes) });
    if (s.state === 'downloading') return s.percent === null || s.percent === undefined ? t('downloading') : t('downloading, {percent}%', { percent: count(s.percent) });
    if (s.state === 'done') return t('done');
    if (s.state === 'failed') return errorText(s.error);
    return t('waits');
  };

  return (
    <section className={styles.box} aria-labelledby="prepare-title">
      <h3 id="prepare-title">{t('Prepare for work without internet')}</h3>
      <p className={styles.note}>{t('Download this once while you are connected. Keep this page open meanwhile.')}</p>
      <fieldset className={styles.fieldset} disabled={running}>
        <legend className="sr-only">{t('What to download')}</legend>
        <ul className={styles.list}>
          {missing.map((i) => (
            <li key={i.key}>
              <label className={styles.check}>
                <input type="checkbox" checked={chosen.has(i.key) && !i.locked} disabled={i.locked || running} onChange={() => toggle(i.key)} />
                <span className={styles.name}>
                  {partName(i.key, i)}
                  {i.kind === 'model' && <span className={styles.sub}><bdi>{i.name}</bdi></span>}
                  {i.locked && <span className={styles.sub}>{t('only the administrator can download this')}</span>}
                </span>
              </label>
              <span className={styles.progress}>{word(i)}</span>
            </li>
          ))}
        </ul>
        <label className={styles.check}>
          <input type="checkbox" checked={closeAfter} disabled={running} onChange={() => setCloseAfter(!closeAfter)} />
          <span className={styles.name}>{t('Then turn on Fully offline by itself')}
            <span className={styles.sub}>{t('Only when everything you chose is here.')}</span></span>
        </label>
      </fieldset>
      {space && <p className={styles.note} role="alert">{t('Not enough free space: {need} needed, {free} free.', { need: size(space.need), free: size(space.free) })}</p>}
      <div className={styles.buttons}>
        {running
          ? <button type="button" className="btn-secondary" onClick={() => stop.current && stop.current.abort()}><Square size={14} aria-hidden="true" /> {t('Stop')}</button>
          : <button type="button" className="btn-primary" disabled={todo.size === 0 || Boolean(space)} onClick={start}><Download size={14} aria-hidden="true" /> {t('Download selected ({size})', { size: size(totalBytes(missing, todo)) })}</button>}
      </div>
      <p className={styles.note} role="status">{result}</p>
    </section>
  );
}

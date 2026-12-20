// The parts of a settings page (issue #704): a row with its name, one line of help and its control at the end; a
// switch; a few choices side by side; a list that reloads the page; and the closed part for experts.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle, ChevronDown, SlidersHorizontal } from 'lucide-react';
import styles from './SettingsParts.module.css';
import { t } from '../i18n';
import { SETTING_TEXT, TECHNICAL } from '../utils/settingsTexts';

export const nameOf = (id) => SETTING_TEXT[id][0];

/** One setting. id: the one of utils/settingsRegister.js; it gives the name and the technical word, and the search goes
 *  to it. below: something wide under the row. note: what useSaved says about it. htmlFor: the control the name is for. */
export function SettingRow({ id, name, technical = TECHNICAL[id], hint, icon: Icon, htmlFor, note, below, children }) {
  const label = name || nameOf(id);
  return (
    <div className={styles.setting} data-setting={id}>
      <div className={styles.line}>
        {Icon && <Icon size={20} className={styles.icon} aria-hidden="true" />}
        <div className={styles.text}>
          {htmlFor ? <label className={styles.name} htmlFor={htmlFor}>{label}</label> : <span className={styles.name} id={`name-${id}`}>{label}</span>}
          {technical && <span className={styles.technical} dir="ltr">{technical}</span>}
          {hint && <span className={styles.hint}>{hint}</span>}
        </div>
        {children && <div className={styles.control}>{children}</div>}
      </div>
      {note}
      {below && <div className={styles.below}>{below}</div>}
    </div>
  );
}

export function Switch({ checked, onChange, label, disabled }) {
  return (
    <button type="button" role="switch" aria-checked={Boolean(checked)} aria-label={label} disabled={disabled}
      className={`${styles.switch} ${checked ? styles.switchOn : ''}`} onClick={() => onChange(!checked)}>
      <span className={styles.thumb} />
    </button>
  );
}

/** A few choices side by side: [[value, label], ...] */
export function Segments({ choices, value, onChange, label, disabled }) {
  return (
    <div className={styles.segments} role="group" aria-label={label}>
      {choices.map(([v, text]) => (
        <button key={v} type="button" aria-pressed={v === value} disabled={disabled} className={v === value ? styles.segmentOn : ''} onClick={() => { if (v !== value) onChange(v); }}>{text}</button>
      ))}
    </div>
  );
}

/** A slider with its value beside it. */
export function Slider({ id, value, text, onChange, ...range }) {
  return (
    <div className={styles.slider}>
      <input id={id} type="range" value={value} aria-valuetext={text} onChange={(e) => onChange(Number(e.target.value))} {...range} />
      <output htmlFor={id}>{text}</output>
    </div>
  );
}

/** A list whose choice loads the page again (language, calendar). With the mouse the choice applies at once. The arrow
 *  keys change a closed list step by step, so with the keyboard a button appears and applies the choice. */
export function ReloadSelect({ id, value, onApply, children }) {
  const [wanted, setWanted] = useState(value);
  const byKey = useRef(false);
  return (
    <>
      <select id={id} className={styles.select} value={wanted} onKeyDown={() => { byKey.current = true; }} onPointerDown={() => { byKey.current = false; }}
        onChange={(e) => { setWanted(e.target.value); if (!byKey.current) onApply(e.target.value); }}>{children}</select>
      {wanted !== value && <button type="button" className={styles.button} onClick={() => onApply(wanted)}>{t('Apply')}</button>}
    </>
  );
}

/** What only experts need: closed, at the end of its page. what: one line that says what is in it. alert: a line that
 *  shows while it is closed too, when a value in it sends something off this PC or is not the usual one. open: something in
 *  it needs the user now (it opens then, and can be closed). */
export function Experts({ what, alert, open = false, children }) {
  const box = useRef(null);
  useEffect(() => { if (open && box.current) box.current.open = true; }, [open]);
  return (
    <details className={styles.experts} ref={box}>
      <summary>
        <SlidersHorizontal size={20} className={styles.icon} aria-hidden="true" />
        <span className={styles.text}>
          <span className={styles.name}>{t('For experts')}</span>
          <span className={styles.hint}>{what}</span>
          {alert && <span className={styles.alert}>{alert}</span>}
        </span>
        <ChevronDown size={18} className={styles.chevron} aria-hidden="true" />
      </summary>
      <div className={styles.rows}>{children}</div>
    </details>
  );
}

export function Card({ title, help, children }) {
  return (
    <section className={styles.section}>
      {title && <h2 className={styles.heading}>{title}{help}</h2>}
      <div className={`${styles.rows} ${styles.card}`}>{children}</div>
    </section>
  );
}

/** Values apply at once. save(id, work): runs work and says "Saved" (or that it failed) at the row of id, note(id).
 *  later(id, work): the same a moment after the last change of a slider or a number; leaving the page does not lose it. */
export function useSaved() {
  const [state, setState] = useState({ id: '', ok: true });
  const hide = useRef(null);
  const waiting = useRef(new Map());
  const save = useCallback(async (id, work) => {
    let ok;
    try { ok = (await work()) !== false; } catch { ok = false; }
    clearTimeout(hide.current);
    setState({ id, ok });
    if (ok) hide.current = setTimeout(() => setState({ id: '', ok: true }), 2500);
    return ok;
  }, []);
  const later = useCallback((id, work) => {
    const before = waiting.current.get(id);
    if (before) clearTimeout(before.timer);
    const run = () => { waiting.current.delete(id); save(id, work); };
    waiting.current.set(id, { timer: setTimeout(run, 500), work });
  }, [save]);
  useEffect(() => {
    const map = waiting.current;
    return () => {
      clearTimeout(hide.current);
      for (const { timer, work } of map.values()) { clearTimeout(timer); Promise.resolve().then(work).catch(() => {}); }
      map.clear();
    };
  }, []);
  const note = (id) => {
    if (state.id !== id) return null;
    return state.ok
      ? <p className={styles.saved} role="status"><CheckCircle size={14} aria-hidden="true" /> {t('Saved')}</p>
      : <p className={styles.failed} role="alert">{t('This could not be saved. Please try again.')}</p>;
  };
  return { save, later, note };
}

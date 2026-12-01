import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, Globe, House, Lock } from 'lucide-react';
import styles from './ConnectionSwitch.module.css';
import { t } from '../i18n';
import { LEVELS, isTighter, lastStopped, readLevel, setLevel, onOfflineChange } from '../utils/privacy';
import DialogBox from './DialogBox';
import { homeBridge } from './HomeNetworks';
import { featureLabel } from './PrivacyPanel';

// The one connection switch: a bar above every page with the state as a sentence and the big button at the end side.
// Closing acts at once; opening always asks, with the focus on "Keep closed". The state is a word, a sign, the side of
// the knob, the fill and the frame of the window, never only a colour.

const ICONS = { connected: Globe, home: House, confidential: Lock };
const levelName = (level) => ({ connected: t('Connected'), home: t('Home network only'), confidential: t('Confidential') })[level];
const levelNote = (level) => ({
  connected: t('What you turned on may connect'),
  home: t('Internet closed, your home network open'),
  confidential: t('New connections out of this PC are refused'),
})[level];

// the level in force; { level, offline, atHome } ("offline": any level but connected)
export function useLevel(token) {
  const [state, setState] = useState({ level: 'connected', atHome: false });
  useEffect(() => {
    if (!token) return undefined;
    let alive = true;
    const read = async () => {
      const { level } = await readLevel(token);
      let atHome = false;
      if (level === 'home' && homeBridge()) {
        try { atHome = Boolean((await homeBridge().get()).atHome); } catch (_) { /* not known: not at home */ }
      }
      if (alive) setState((now) => (now.level === level && now.atHome === atHome ? now : { level, atHome }));
    };
    read();
    const timer = setInterval(read, 20_000);
    const off = onOfflineChange(read);
    const home = homeBridge() && homeBridge().onChange ? homeBridge().onChange(read) : () => {};
    return () => { alive = false; clearInterval(timer); off(); home(); };
  }, [token]);
  return { ...state, offline: state.level !== 'connected' };
}

function Banner({ level, atHome, onWhatWorks }) {
  if (level === 'connected') return <div className={styles.text} />;
  const Icon = ICONS[level];
  return (
    <div className={styles.text}>
      <Icon size={18} aria-hidden="true" />
      <span>
        <b>{level === 'home' ? t('The internet is closed for this app.') : t('Confidential: StarkLLM refuses new connections to the internet and to other devices.')}</b>{' '}
        {level === 'home' && (atHome ? t('Your phone and devices in your home network work.') : t('This is not a confirmed home network, so other devices are refused too.'))}{' '}
        {t('Other programs and the operating system are not controlled by this switch.')}
      </span>
      {onWhatWorks && <button type="button" className={styles.link} onClick={onWhatWorks}>{t('What works now')}</button>}
    </div>
  );
}

// a radio group: arrow keys move and choose
function Levels({ options, value, onChange, labelledBy }) {
  const refs = useRef({});
  const key = (e) => {
    const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const next = options[(options.indexOf(value) + step + options.length) % options.length];
    onChange(next);
    refs.current[next]?.focus();
  };
  return (
    <div role="radiogroup" aria-labelledby={labelledBy} onKeyDown={key}>
      {options.map((level) => {
        const Icon = ICONS[level];
        return (
          <button key={level} type="button" role="radio" aria-checked={value === level} tabIndex={value === level ? 0 : -1}
            ref={(el) => { refs.current[level] = el; }} className={styles.option} onClick={() => onChange(level)}>
            <Icon size={20} aria-hidden="true" />
            <span><b>{levelName(level)}</b><span>{levelNote(level)}</span></span>
          </button>
        );
      })}
    </div>
  );
}

function LevelDialog({ current, onPick, onClose }) {
  const [pick, setPick] = useState(current);
  return (
    <div className={styles.overlay} onClick={(e) => e.target === e.currentTarget && onClose()}>
      <DialogBox className={styles.dialog} onClose={onClose} labelledBy="levels-title">
        <h3 id="levels-title">{t('Level of the connection')}</h3>
        <Levels options={LEVELS} value={pick} onChange={setPick} labelledBy="levels-title" />
        {pick === 'home' && !homeBridge() && <p className={styles.note}>{t('Home networks are confirmed in the desktop app. In a browser alone, other devices are refused too.')}</p>}
        <div className={styles.buttons}>
          <button type="button" className="btn-primary" onClick={() => onPick(pick)}>{t('Done')}</button>
          <button type="button" className="btn-secondary" onClick={onClose}>{t('Cancel')}</button>
        </div>
      </DialogBox>
    </div>
  );
}

function OpenDialog({ current, start, onOpen, onClose }) {
  const options = LEVELS.filter((l) => isTighter(current, l));
  const [pick, setPick] = useState(options.includes(start) ? start : options[0]);
  return (
    <div className={styles.overlay}>
      <DialogBox className={styles.dialog} onClose={onClose} labelledBy="open-title" alert aria-describedby="open-text">
        <h3 id="open-title">{t('Connect StarkLLM again?')}</h3>
        <p id="open-text">{pick === 'home' ? t('Your phone and devices in your home network can connect again. The internet stays closed.') : t('Update checks, downloads, web search, online AI and the phone become possible again, as far as you turned them on.')}</p>
        {options.length > 1 && <Levels options={options} value={pick} onChange={setPick} labelledBy="open-title" />}
        <p className={styles.note}>{t('Only the administrator, or the account that closed it, can open it; at this PC the desktop app too.')}</p>
        <div className={styles.buttons}>
          <button type="button" className="btn-secondary" onClick={onClose} data-autofocus>{t('Keep closed')}</button>
          <button type="button" className="btn-primary" onClick={() => onOpen(pick)}>{t('Connect')}</button>
        </div>
      </DialogBox>
    </div>
  );
}

const KEY = 'starkllm_last_closed';
const lastClosed = () => { try { return localStorage.getItem(KEY) === 'home' ? 'home' : 'confidential'; } catch (_) { return 'confidential'; } };

export default function ConnectionSwitch({ token, level, atHome, onWhatWorks }) {
  const [dialog, setDialog] = useState(null); // 'levels', or { open: level }
  const [error, setError] = useState('');
  const [stopped, setStopped] = useState([]);
  const [busy, setBusy] = useState(false);
  const [spoken, setSpoken] = useState(''); // read by screen readers after a change
  const Icon = ICONS[level] || Lock;

  const change = async (to) => {
    setDialog(null);
    setError('');
    setStopped([]);
    setBusy(true);
    try {
      const now = await setLevel(token, to);
      if (now !== 'connected') { try { localStorage.setItem(KEY, now); } catch (_) { /* private mode */ } }
      setStopped(now === 'connected' ? [] : lastStopped());
      setSpoken(`${levelName(now)}. ${levelNote(now)}`);
    } catch (e) {
      if (e.code === 'not_allowed') setError(t('Only the administrator, or the account that closed it, can open it; at this PC the desktop app too.'));
      else if (e.code === 'engine_unreachable') setError(t('The engine on this PC could not be reached, so its switch was not changed. Try again when StarkLLM has started.'));
      else setError(t('The switch could not be changed: {error}', { error: e.message }));
    }
    setBusy(false);
  };
  const want = (to) => {
    if (to === level) setDialog(null);
    else if (isTighter(to, level)) change(to); // at once, no question
    else setDialog({ open: to });
  };

  // the keys close, they never open
  const closing = useRef(null);
  closing.current = () => { if (level === 'connected') change(lastClosed()); };
  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.code === 'KeyL') { e.preventDefault(); closing.current(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <div className={styles.bar} data-level={level}>
      <Banner level={level} atHome={atHome} onWhatWorks={onWhatWorks} />
      <div className={styles.big} data-level={level} role="group" aria-label={t('Connection of StarkLLM')}>
        <button type="button" className={styles.main} role="switch" aria-checked={level === 'connected'} disabled={busy}
          aria-label={`${t('Connection of StarkLLM')}: ${levelName(level)}. ${levelNote(level)}`}
          onClick={() => (level === 'connected' ? change(lastClosed()) : setDialog({ open: 'connected' }))}>
          <span className={styles.track} aria-hidden="true"><span className={styles.knob}><Icon size={18} /></span></span>
          <span className={styles.words}><span className={styles.word}>{levelName(level)}</span><span className={styles.sub}>{levelNote(level)}</span></span>
        </button>
        <button type="button" className={styles.more} aria-haspopup="dialog" aria-label={t('Choose the level of the connection')} disabled={busy} onClick={() => setDialog('levels')}>
          <ChevronDown size={20} aria-hidden="true" />
        </button>
      </div>
      <span className="sr-only" role="status">{spoken}</span>
      {error && <p className={styles.message} role="alert">{error}</p>}
      {stopped.length > 0 && level !== 'connected' && <p className={styles.message} role="status">{t('Ended just now: {list}', { list: stopped.map(featureLabel).join(', ') })}</p>}
      {dialog === 'levels' && <LevelDialog current={level} onPick={want} onClose={() => setDialog(null)} />}
      {dialog && dialog.open && <OpenDialog current={level} start={dialog.open} onOpen={change} onClose={() => setDialog(null)} />}
    </div>
  );
}

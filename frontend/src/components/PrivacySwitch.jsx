import React, { useEffect, useState } from 'react';
import { Globe, WifiOff, Lock } from 'lucide-react';
import styles from './PrivacySwitch.module.css';
import { t } from '../i18n';
import ConfirmDialog from './ConfirmDialog';
import HelpButton from './HelpButton';
import { useToast } from './Toast';
import { LEVELS, isLoosening } from '../utils/privacyLevel';
import { readLevel, refreshLevel, setLevel, onLevelChange } from '../utils/privacy';

// The privacy switch, always visible in the top bar (and again in Settings > Privacy and permissions): Connected, Offline,
// Confidential. One control with an icon, a word and a colour for each level. A more private level is set at once; a
// less private one asks first. The level is kept and enforced by the desktop app and the engine, not by this page.

const ICONS = { connected: Globe, offline: WifiOff, confidential: Lock };

export function levelName(level) {
  if (level === 'confidential') return t('Confidential');
  if (level === 'offline') return t('Offline');
  return t('Connected');
}

// what the level allows and blocks, in one sentence (the tooltip, and the text under the switch in Settings)
export function levelHelp(level) {
  if (level === 'confidential') return t('Confidential: like Offline, and StarkLLM also runs no tasks in a project folder and copies nothing to the clipboard. StarkLLM never sends your documents out of this computer.');
  if (level === 'offline') return t('Offline: StarkLLM sends nothing to the internet. No web search, web tasks, updates, downloads, online AI providers, tool servers or phone link. Everything on this computer keeps working.');
  return t('Connected: the internet features you turned on are allowed (web search, web tasks, updates, model downloads, online AI providers, phone link). Every connection is listed in Settings > Privacy and permissions.');
}

// The level, read from the engine and the desktop app (the more private side wins), on every page.
export function usePrivacyLevel(token) {
  const [level, setLevelState] = useState('connected');
  useEffect(() => {
    if (!token) return undefined;
    let alive = true;
    const read = () => readLevel(token).then((s) => alive && setLevelState(s.level)).catch(() => {});
    read();
    const timer = setInterval(read, 20_000);
    const off = onLevelChange(setLevelState);
    // the tray menu of the desktop app, or a phone, changed it
    const bridge = typeof window !== 'undefined' ? window.starkllmDesktop : null;
    const offDesktop = bridge && bridge.onPrivacyLevel ? bridge.onPrivacyLevel(() => read()) : null;
    return () => { alive = false; clearInterval(timer); off(); if (offDesktop) offDesktop(); };
  }, [token]);
  return level;
}

export default function PrivacySwitch({ token, level }) {
  const toast = useToast();
  const [asking, setAsking] = useState(null); // the less private level the user clicked, until they answer
  const [busy, setBusy] = useState(false);

  const apply = async (target) => {
    setAsking(null);
    setBusy(true);
    try {
      await setLevel(token, target);
    } catch (e) {
      if (e.code === 'not_allowed') toast.error(t('Only the administrator of this StarkLLM, or the account that turned "Fully offline" on, can turn it off.'));
      else if (e.code === 'engine_unreachable') toast.error(t('The engine on this computer could not be reached, so its switch was not changed. Try again when StarkLLM has started.'));
      else toast.error(t('The switch could not be changed: {error}', { error: e.message }));
      // the switch shows what really is set, not what was asked for
      refreshLevel(token).catch(() => {});
    } finally {
      setBusy(false);
    }
  };

  const choose = (target) => {
    if (busy || target === level) return;
    if (isLoosening(level, target)) setAsking(target); // less private: ask first
    else apply(target); // more private: at once
  };

  return (
    <>
      <div className={`${styles.group} ${styles[level] || ''}`} data-tour="privacy-switch" role="radiogroup" aria-label={t('Privacy mode')} data-privacy-level={level}>
        {LEVELS.map((l) => {
          const Icon = ICONS[l];
          return (
            <button key={l} type="button" role="radio" aria-checked={l === level} title={levelHelp(l)}
              className={`${styles.option} ${l === level ? styles.active : ''}`} onClick={() => choose(l)}>
              <Icon size={15} aria-hidden="true" />
              <span className={styles.label}>{levelName(l)}</span>
            </button>
          );
        })}
      </div>
      {asking && (
        <ConfirmDialog
          title={t('Make StarkLLM less private?')}
          message={asking === 'connected'
            ? t('Connected allows the internet features you turned on again: web search, web tasks, updates, model downloads, online AI providers and the phone link.')
            : t('Offline still sends nothing to the internet, but tasks in a project folder and the copy buttons work again.')}
          confirmLabel={t('Switch to {mode}', { mode: levelName(asking) })}
          cancelLabel={t('Stay private')}
          onConfirm={() => apply(asking)}
          onCancel={() => setAsking(null)}
        />
      )}
    </>
  );
}

// The top bar: the switch at the end of the line (right; left in Arabic and Persian), on every page.
// Beside it the "?" of the page on screen: the help article that explains it (2.8.1).
export function PrivacyBar({ token, level, helpTopic, helpLabel }) {
  return (
    <div className={styles.bar}>
      {helpTopic !== undefined && <HelpButton topic={helpTopic} label={helpLabel} className={styles.help} />}
      <PrivacySwitch token={token} level={level} />
    </div>
  );
}

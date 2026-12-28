// Settings > Protection: lock StarkLLM with Windows Hello (Touch ID on a Mac). Off by default. The desktop app keeps the
// lock (desktop/hello-lock.js); turning it on or off asks Windows Hello first, and StarkLLM never stores a PIN.
import React, { useEffect, useState } from 'react';
import { Fingerprint } from 'lucide-react';
import { SettingRow, Switch, Segments, Card } from './SettingsParts';
import { t } from '../i18n';
import { appLockProblem } from '../utils/appLock';

const bridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.appLock) || null;

export default function AppLockSettings() {
  const [state, setState] = useState(null);   // { kind, available, enabled, minutes, locked }
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');

  useEffect(() => {
    const b = bridge();
    if (!b) return undefined;
    let alive = true;
    b.status().then((s) => { if (alive && s && !s.error) setState(s); }).catch(() => {});
    return () => { alive = false; };
  }, []);

  if (!state || state.kind === 'none') return null;

  const change = async (work) => {
    setBusy(true);
    setProblem('');
    try {
      const r = await work();
      if (r && r.ok) setState(r);
      else setProblem(appLockProblem(r && r.error));
    } catch {
      setProblem(appLockProblem('failed'));
    } finally {
      setBusy(false);
    }
  };

  const notSetUp = state.available !== 'available' && !state.enabled;
  const minutes = [[1, t('1 minute')], [5, t('5 minutes')], [15, t('15 minutes')], [60, t('1 hour')]];
  return (
    <Card>
      <SettingRow id="app-lock" icon={Fingerprint}
        hint={t('StarkLLM asks for Windows Hello when it starts and after you were away. Until then your chats stay hidden and your phone cannot use StarkLLM. StarkLLM never stores your PIN.')}
        note={busy ? <p role="status">{t('Windows Hello opens now. Confirm it to continue.')}</p>
          : (problem || notSetUp) ? <p role="alert">{problem || appLockProblem(state.available === 'blocked' ? 'blocked' : 'not-set-up')}</p> : null}>
        <Switch checked={Boolean(state.enabled)} disabled={busy} label={t('Lock StarkLLM with Windows Hello')}
          onChange={(on) => change(() => bridge().setEnabled(on))} />
      </SettingRow>
      {state.enabled && (
        <SettingRow id="app-lock-minutes" name={t('Lock again after')}
          hint={t('Counts while the computer is not used or the window is minimised or closed. When the computer is locked or goes to sleep, StarkLLM locks at once.')}>
          <Segments choices={minutes} value={state.minutes} label={t('Lock again after')} disabled={busy}
            onChange={(m) => change(() => bridge().setMinutes(m))} />
        </SettingRow>
      )}
    </Card>
  );
}

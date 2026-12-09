import React, { useEffect, useState } from 'react';
import { t } from '../i18n';
import { IDLE, startCheck, withStatus, withResult, withTime, isWorking } from '../utils/updateStatus';

// "Check for updates" in Settings > About (desktop app only): the state of the check, and the lines under the button.
// A step that hears nothing for too long ends as an error with "Try again" (utils/updateStatus.js).
export function useUpdateCheck(desktop) {
  const [update, setUpdate] = useState(IDLE);
  useEffect(() => {
    if (!desktop || !desktop.onUpdateStatus) return undefined;
    return desktop.onUpdateStatus((st) => setUpdate((s) => withStatus(s, st)));
  }, [desktop]);
  // no endless "Checking..." or "0 %": a step that hears nothing for too long ends as an error with "Try again"
  const updateWorking = isWorking(update);
  useEffect(() => {
    if (!updateWorking) return undefined;
    const timer = setInterval(() => setUpdate((s) => withTime(s)), 5000);
    return () => clearInterval(timer);
  }, [updateWorking]);
  const checkForUpdates = async () => {
    setUpdate(startCheck());
    try {
      const r = await desktop.checkForUpdates();
      setUpdate((s) => withResult(s, r));
    } catch (e) {
      setUpdate((s) => withResult(s, e instanceof Error ? e : new Error(String(e))));
    }
  };
  return { update, updateWorking, checkForUpdates };
}

const updateError = (u) => {
  if (u.timedOut) return u.stage === 'download' ? t('The download of the update stopped.') : t('The update check got no answer.');
  if (u.stage === 'download') return t('The update could not be downloaded: {error}', { error: u.error });
  if (u.stage === 'install') return t('The update could not be installed: {error}', { error: u.error });
  return t('Could not check: {error}', { error: u.error });
};

export function UpdateLines({ update, onRetry, className }) {
  return (
    <>
      {update.phase === 'downloading' && <p className={className}>{t('You can keep working. When the download is done, StarkLLM asks whether to restart now.')}</p>}
      {update.phase === 'available' && <p className={className}>{t('StarkLLM {version} is available. Answer the update window to go on.', { version: update.version })}</p>}
      {update.phase === 'busy' && <p className={className}>{t('An update window is already open. Answer it first.')}</p>}
      {update.phase === 'current' && <p className={className}>{t('StarkLLM is up to date.')}</p>}
      {update.phase === 'note' && <p className={className}>{update.text}</p>}
      {update.phase === 'error' && (
        <div role="alert">
          <p className={className}><strong>{updateError(update)}</strong></p>
          <p className={className}>
            <button type="button" className="btn-secondary" onClick={onRetry} style={{ marginInlineEnd: 8 }}>{t('Try again')}</button>
            {t('You can also install the newest version from the website:')}{' '}
            <a href="https://www.starkllm.com/download" target="_blank" rel="noreferrer">starkllm.com</a>
          </p>
        </div>
      )}
    </>
  );
}

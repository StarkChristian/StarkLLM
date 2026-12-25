import React, { useEffect, useState } from 'react';
import { Sunrise } from 'lucide-react';
import styles from './Settings.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { atFromInput, briefNotice, FIRST_START } from '../utils/routines';
import { RUN_NOW_EVENT } from './RoutineRunner';

// Settings > Privacy and permissions > Routines (docs/design/safe-agent.md section 8): the morning brief, when it
// runs, what it may do, its last runs; pause it, run it now, or pause every routine.
const OUTCOME = { done: () => t('Shown'), nothing_new: () => t('Nothing new'), failed: () => t('Did not work') };

function stamp(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

export default function RoutineSettings({ token }) {
  const toast = useToast();
  const [view, setView] = useState(null);
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

  const call = async (path, init) => {
    try {
      const res = await fetch(`/api/v1/routines${path}`, { headers, ...init });
      if (!res.ok) throw new Error(String(res.status));
      setView(await res.json());
      return true;
    } catch (_) {
      toast.error(t('The routines could not be loaded.'));
      return false;
    }
  };
  useEffect(() => { if (token) call(''); }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  const brief = view && (view.routines || []).find((r) => r.kind === 'morning_brief');
  const change = (body) => call(`/${brief.id}`, { method: 'PUT', body: JSON.stringify(body) });
  const setTime = (value) => {
    const at = atFromInput(value);
    if (at) change({ at });
  };

  return (
    <div className={styles.panel} data-setting="routines">
      <div className={styles.panelHeader}>
        <Sunrise size={18} />
        <h2>{t('Routines')}</h2>
      </div>
      <p className={styles.hint}>{t('Routines run only while StarkLLM is open. A time missed while it was closed runs once at the next start.')}</p>
      {brief && (
        <>
          <h3>{t('Morning brief')}</h3>
          <p className={styles.hint}>{t('Reads deadlines and new letters on this computer. Prepares nothing, sends nothing, uses no AI model, no memory and no internet.')}</p>
          <label className={styles.formGroup}>
            <span><input type="checkbox" checked={brief.state === 'on'} onChange={(e) => change({ state: e.target.checked ? 'on' : 'paused' })} /> {t('Show the morning brief')}</span>
          </label>
          {briefNotice() && (
            <label className={styles.formGroup}>
              <span><input type="checkbox" checked={brief.notify} onChange={(e) => { if (e.target.checked) briefNotice().allow(); change({ notify: e.target.checked }); }} /> {t('Tell me with a notice when it is ready')}</span>
              <span className={styles.hint}>{t('The notice only says that the brief is ready: no names, days, amounts or numbers, because it can be seen on the lock screen.')}</span>
            </label>
          )}
          <div className={styles.formGroup}>
            <label htmlFor="brief-at">{t('When')}</label>
            <select id="brief-at" value={brief.at === FIRST_START ? FIRST_START : 'time'}
              onChange={(e) => setTime(e.target.value === FIRST_START ? '' : '08:00')}>
              <option value="first_start">{t('At the first start of the day')}</option>
              <option value="time">{t('At a set time')}</option>
            </select>
            {brief.at !== FIRST_START && (
              <input type="time" aria-label={t('Time of the morning brief')} defaultValue={brief.at} key={brief.at}
                onBlur={(e) => setTime(e.target.value)} />
            )}
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button type="button" className="btn-secondary" onClick={() => window.dispatchEvent(new CustomEvent(RUN_NOW_EVENT, { detail: { id: brief.id } }))}>{t('Run now')}</button>
            <button type="button" className="btn-secondary" onClick={() => call('/pause-all', { method: 'POST' })}>{t('Pause all routines')}</button>
          </div>
          {brief.runs && brief.runs.length > 0 && (
            <>
              <h4>{t('Last runs')}</h4>
              <ul className={styles.hint}>
                {brief.runs.map((r) => <li key={r.started_at}>{stamp(r.started_at)}: {(OUTCOME[r.outcome] || OUTCOME.done)()}</li>)}
              </ul>
            </>
          )}
        </>
      )}
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { History, Download, Loader, Lock } from 'lucide-react';
import styles from './Settings.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { day } from '../utils/locale';
import { UI_LOCALE } from '../utils/locale';
import { localDay, serverDate } from '../utils/time';
import { downloadFile } from '../utils/download';
import { savedFileName } from '../utils/givenNames';
import { AUDIT_EVENTS, RETENTION_CHOICES, auditQuery } from '../utils/auditLog';

// The activity log (owner 29 Nov): what you and the AI did, on this PC only, append-only. Only events are kept (what,
// when, who, a short code), never the content of a document, a question or a web address.
export function eventLabel(event) {
  return {
    document_added: t('Document added'),
    document_deleted: t('Document deleted'),
    web_task_run: t('Web task run'),
    tool_used: t('Tool used'),
    settings_changed: t('Setting changed'),
    export: t('Export'),
    grant_changed: t('Permission changed'),
    web_research: t('Researched on the web'),
    routine_run: t('Routine ran'),
    routine_changed: t('Routine changed'),
    all_paused: t('All routines paused'),
  }[event] || event;
}

function retentionLabel(days) {
  if (days === 30) return t('30 days');
  if (days === 90) return t('90 days');
  if (days === 365) return t('1 year');
  return t('Keep everything');
}

function when(iso) {
  const d = serverDate(iso);
  if (Number.isNaN(d.getTime())) return '';
  return `${day(localDay(iso))} ${d.toLocaleTimeString(UI_LOCALE, { hour: '2-digit', minute: '2-digit' })}`;
}

export default function AuditLogSettings({ token }) {
  const toast = useToast();
  const headers = { Authorization: `Bearer ${token}` };
  const [filters, setFilters] = useState({ event: '', actor: '' });
  const [data, setData] = useState(null);
  const [retention, setRetention] = useState(null);

  const load = async () => {
    try {
      const q = auditQuery(filters);
      const res = await fetch(`/api/v1/audit${q ? `?${q}` : ''}`, { headers });
      if (!res.ok) throw new Error(String(res.status));
      const body = await res.json();
      setData(body);
      setRetention(body.retention_days);
    } catch (_) {
      toast.error(t('The activity log could not be loaded.'));
      setData({ total: 0, events: [] });
    }
  };

  useEffect(() => { load(); }, [filters.event, filters.actor]); // eslint-disable-line react-hooks/exhaustive-deps

  const changeRetention = async (days) => {
    try {
      const res = await fetch('/api/v1/audit/settings', {
        method: 'PUT',
        headers: { ...headers, 'Content-Type': 'application/json' },
        body: JSON.stringify({ retention_days: days }),
      });
      if (!res.ok) throw new Error(String(res.status));
      setRetention((await res.json()).retention_days);
      load();
    } catch (_) {
      toast.error(t('The setting could not be saved.'));
    }
  };

  const exportCsv = async () => {
    const q = auditQuery(filters);
    const ok = await downloadFile(`/api/v1/audit/export.csv${q ? `?${q}` : ''}`, headers, savedFileName(t('Activity log'), 'csv', new Date().toISOString().slice(0, 10)));
    if (!ok) toast.error(t('The activity log could not be exported.'));
    else load();
  };

  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <History size={18} />
        <h2>{t('Activity log')}</h2>
      </div>
      <p className={styles.hint}>
        <Lock size={12} /> {t('What you and the AI did in StarkLLM: documents added, web tasks, tools, settings and exports. Kept only on this computer. Only the events are written down, never the content of a document.')}
      </p>

      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'flex-end', marginBottom: 12 }}>
        <div className={styles.formGroup}>
          <label className={styles.label} htmlFor="audit-event">{t('What')}</label>
          <select id="audit-event" className="input-field" value={filters.event} onChange={(e) => setFilters({ ...filters, event: e.target.value })}>
            <option value="">{t('All')}</option>
            {AUDIT_EVENTS.map((ev) => <option key={ev} value={ev}>{eventLabel(ev)}</option>)}
          </select>
        </div>
        <div className={styles.formGroup}>
          <label className={styles.label} htmlFor="audit-actor">{t('Who')}</label>
          <select id="audit-actor" className="input-field" value={filters.actor} onChange={(e) => setFilters({ ...filters, actor: e.target.value })}>
            <option value="">{t('All')}</option>
            <option value="user">{t('You')}</option>
            <option value="ai">{t('AI')}</option>
          </select>
        </div>
        <button type="button" className="btn-secondary" onClick={exportCsv}>
          <Download size={14} /> {t('Export as CSV')}
        </button>
      </div>

      {!data ? <Loader size={18} className="spinner" /> : data.events.length === 0 ? (
        <p className={styles.hint}>{t('Nothing in the activity log yet.')}</p>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
          <thead>
            <tr style={{ textAlign: 'start', color: 'var(--text-secondary)' }}>
              <th style={{ textAlign: 'start', padding: '4px 6px' }}>{t('When')}</th>
              <th style={{ textAlign: 'start', padding: '4px 6px' }}>{t('Who')}</th>
              <th style={{ textAlign: 'start', padding: '4px 6px' }}>{t('What')}</th>
              <th style={{ textAlign: 'start', padding: '4px 6px' }}>{t('Detail')}</th>
            </tr>
          </thead>
          <tbody>
            {data.events.map((e) => (
              <tr key={e.id} style={{ borderTop: '1px solid var(--border-color)' }}>
                <td style={{ padding: '4px 6px', whiteSpace: 'nowrap' }}>{when(e.time)}</td>
                <td style={{ padding: '4px 6px' }}>{e.actor === 'ai' ? t('AI') : t('You')}</td>
                <td style={{ padding: '4px 6px' }}>{eventLabel(e.event)}</td>
                <td style={{ padding: '4px 6px' }}><code dir="ltr">{e.target || ''}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {data && data.total > data.events.length && (
        <p className={styles.hint}>{t('The newest {shown} of {total} events are shown; the CSV file has all of them.', { shown: data.events.length, total: data.total })}</p>
      )}

      <div className={styles.formGroup} style={{ marginTop: 16 }}>
        <label className={styles.label} htmlFor="audit-retention">{t('Keep events for')}</label>
        <select id="audit-retention" className="input-field" value={retention ?? 90} onChange={(e) => changeRetention(Number(e.target.value))}>
          {RETENTION_CHOICES.map((d) => <option key={d} value={d}>{retentionLabel(d)}</option>)}
        </select>
        <p className={styles.hint}>{t('Older events are removed for good. Events cannot be changed.')}</p>
      </div>
    </div>
  );
}

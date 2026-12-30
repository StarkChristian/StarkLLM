import React, { useEffect, useState } from 'react';
import styles from './PermissionsPage.module.css';
import { t } from '../i18n';

// "Who may do what" > Routines (docs/design/safe-agent.md section 8): one row per routine with what it may do. These
// rows are fixed in code (services/routines.py KINDS): the page shows them, nothing here can widen them. When and
// whether a routine runs is set under Routines in the same Settings page.
const NAMES = { morning_brief: () => t('Morning brief') };
const READS = { deadlines: () => t('deadlines'), inbox: () => t('new letters of the workspace') };

export function routineRows(view) {
  const list = Array.isArray(view && view.routines) ? view.routines : [];
  return list.filter((r) => r && NAMES[r.kind] && r.may).map((r) => ({
    id: r.id,
    name: NAMES[r.kind](),
    paused: r.state !== 'on',
    reads: (Array.isArray(r.may.reads) ? r.may.reads : []).filter((x) => READS[x]).map((x) => READS[x]()),
    prepares: Array.isArray(r.may.prepares) && r.may.prepares.length > 0,
  }));
}

export default function PermissionsRoutines({ token }) {
  const [rows, setRows] = useState([]);
  useEffect(() => {
    if (!token) return undefined;
    let live = true;
    fetch('/api/v1/routines', { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((v) => { if (live) setRows(routineRows(v)); })
      .catch(() => {}); // an engine without routines: no rows
    return () => { live = false; };
  }, [token]);
  if (!rows.length) return null;
  return (
    <table className={styles.table}>
      <caption className={styles.caption}>{t('Routines')}</caption>
      <thead>
        <tr>
          <th scope="col"><span className={styles.hidden}>{t('Routines')}</span></th>
          <th scope="col">{t('Look and read')}</th>
          <th scope="col">{t('Fill in and prepare')}</th>
          <th scope="col">{t('Send, pay and delete')}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.id}>
            <th scope="row">{r.name}{r.paused && <span className={styles.why}>{t('Paused')}</span>}</th>
            <td><span className={styles.fixed}>{r.reads.join(', ')}</span></td>
            <td><span className={styles.fixed}>{r.prepares ? t('Ask first') : t('Nothing')}</span></td>
            <td><span className={styles.fixed}>{t('Never')}</span><span className={styles.why}>{t('A routine never sends, pays or deletes.')}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

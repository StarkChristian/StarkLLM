import React, { useCallback, useEffect, useState } from 'react';
import styles from './PermissionsPage.module.css';
import { t } from '../i18n';
import PermissionsRoutines from './PermissionsRoutines';
import { permissionsBridge, CLASSES, choicesFor, fixedWhy, hostFromText, rowsOf, WEB_SUBJECTS } from '../utils/permissions';

// Settings > Privacy and permissions > "Who may do what" (docs/design/safe-agent.md, section 5): one table of what Lucy
// may do on each website and with each connection: allow (without asking), ask first, never. The desktop app decides;
// a choice that lets Lucy do more is asked once more in a dialog of the app, so a script in this page cannot widen it.
const levelName = (l) => ({ allow: t('Allow'), ask: t('Ask first'), never: t('Never') }[l] || '');
const className = (c) => ({ read: t('Look and read'), prepare: t('Fill in and prepare'), outward: t('Send, pay and delete') }[c] || '');
const whyText = (w) => ({
  closed: t('Closed: Lucy may not even look here.'),
  fields: t('Lucy fills in ordinary fields. Passwords, payment data and codes are always yours.'),
}[w] || '');

function Cell({ row, cls, onChange }) {
  const choices = choicesFor(row.subject.kind, cls);
  const why = fixedWhy(row.subject.kind, cls, row.levels);
  const level = row.levels[cls];
  if (!choices.length || why === 'closed') {
    return <td><span className={styles.fixed} title={whyText(why)}>{levelName(why === 'closed' ? 'never' : level)}</span>{why && <span className={styles.why}>{whyText(why)}</span>}</td>;
  }
  return (
    <td>
      <select value={choices.includes(level) ? level : ''} onChange={(e) => onChange(row.subject, cls, e.target.value)}
        aria-label={`${row.name}: ${className(cls)}`} className={styles.select}>
        {!choices.includes(level) && <option value="" disabled>{levelName(level)}</option>}
        {choices.map((c) => <option key={c} value={c}>{levelName(c)}</option>)}
      </select>
    </td>
  );
}

// "Search the web" and "Read web pages": one level each, for research (the search words are shown before they go out)
function WebTable({ rows, onChange }) {
  const name = (what) => (what === 'search' ? t('Search the web') : t('Read web pages'));
  return (
    <table className={styles.table}>
      <caption className={styles.caption}>{t('The web')}</caption>
      <tbody>
        {rows.map((row) => (
          <tr key={row.key}>
            <th scope="row">{name(row.subject.what)}</th>
            <td>
              <select value={row.level} onChange={(e) => onChange(row.subject, 'read', e.target.value)} aria-label={name(row.subject.what)} className={styles.select}>
                {choicesFor('web', 'read').map((c) => <option key={c} value={c}>{levelName(c)}</option>)}
              </select>
            </td>
          </tr>
        ))}
        <tr><td colSpan={2} className={styles.muted}>{t('Used by research. The search words are always shown to you before anything is sent, and nothing goes out unless StarkLLM is connected.')}</td></tr>
      </tbody>
    </table>
  );
}

function Table({ title, rows, onChange, onReset, empty, first }) {
  return (
    <table className={styles.table}>
      <caption className={styles.caption}>{title}</caption>
      <thead>
        <tr>
          <th scope="col"><span className={styles.hidden}>{title}</span></th>
          {CLASSES.map((c) => <th scope="col" key={c}>{className(c)}</th>)}
          <th scope="col"><span className={styles.hidden}>{t('Remove')}</span></th>
        </tr>
      </thead>
      <tbody>
        {first}
        {rows.length === 0 && !first && <tr><td colSpan={5} className={styles.muted}>{empty}</td></tr>}
        {rows.map((row) => (
          <tr key={row.key}>
            <th scope="row"><bdi dir="auto">{row.name}</bdi></th>
            {CLASSES.map((c) => <Cell key={c} row={row} cls={c} onChange={onChange} />)}
            <td>{row.set && <button type="button" className={styles.btn} onClick={() => onReset(row.subject)}>{t('Remove')}</button>}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function PermissionsPage({ token }) {
  const bridge = permissionsBridge();
  const [list, setList] = useState({ rows: [], persistent: true, unreadable: false });
  const [connections, setConnections] = useState([]);
  const [web, setWeb] = useState([]);
  const [typed, setTyped] = useState([]);
  const [hostText, setHostText] = useState('');
  const [message, setMessage] = useState('');

  const loadConnections = useCallback(async () => {
    const mcp = typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.mcp;
    if (!bridge || !mcp || !mcp.list) return;
    const servers = ((await mcp.list().catch(() => null)) || {}).servers || [];
    const subjects = servers.map((s) => ({ kind: 'connection', id: s.id }));
    const r = await bridge.levels(subjects).catch(() => null);
    const levels = (r && r.levels) || [];
    setConnections(servers.map((s, i) => ({ key: levels[i] && levels[i].key, subject: subjects[i], name: s.name, levels: levels[i] && levels[i].levels })));
  }, [bridge]);

  const loadWeb = useCallback(async () => {
    if (!bridge) return;
    const r = await bridge.levels(WEB_SUBJECTS).catch(() => null);
    const levels = (r && r.levels) || [];
    setWeb(WEB_SUBJECTS.map((s, i) => ({ key: levels[i] && levels[i].key, subject: s, level: levels[i] && levels[i].levels ? levels[i].levels.read : 'ask' })).filter((x) => x.key));
  }, [bridge]);

  const load = useCallback(async () => {
    if (!bridge) return;
    const r = await bridge.list().catch(() => null);
    if (r && Array.isArray(r.rows)) setList(r);
    await loadConnections();
    await loadWeb();
  }, [bridge, loadConnections, loadWeb]);
  useEffect(() => { load(); }, [load]);

  const answered = async (r) => {
    if (r && r.ok) {
      setMessage('');
      if (Array.isArray(r.rows)) setList(r);
      await loadConnections();
      await loadWeb();
      setTyped((prev) => prev.filter((x) => !(r.rows || []).some((row) => row.key === x.key)));
    } else {
      setMessage(r && r.error === 'cancelled' ? t('Nothing was changed.') : t('This could not be changed.'));
    }
  };
  const change = async (subject, cls, level) => answered(await bridge.set(subject, cls, level).catch(() => null));
  const reset = async (subject) => answered(await bridge.reset(subject).catch(() => null));

  const addSite = async (e) => {
    e.preventDefault();
    const host = hostFromText(hostText);
    if (!host) { setMessage(t('Type the address of a website, for example example.org.')); return; }
    const r = await bridge.levels([{ kind: 'site', host }]).catch(() => null);
    const one = r && r.levels && r.levels[0];
    if (!one || !one.key) { setMessage(t('Type the address of a website, for example example.org.')); return; }
    setTyped((prev) => [...prev.filter((x) => x.key !== one.key), { key: one.key, subject: { kind: 'site', host }, name: host, levels: one.levels }]);
    setHostText('');
    setMessage('');
  };

  if (!bridge) return null;
  const { sites, connections: conns } = rowsOf(list, typed, connections);
  const otherSites = (
    <tr>
      <th scope="row">{t('Any other site')}</th>
      <td><span className={styles.fixed}>{levelName('allow')}</span><span className={styles.why}>{t('Banks, payment, health and government sites ask first. Adult sites are blocked.')}</span></td>
      <td><span className={styles.fixed}>{levelName('allow')}</span></td>
      <td><span className={styles.fixed}>{levelName('ask')}</span></td>
      <td />
    </tr>
  );
  return (
    <section className={styles.page} aria-labelledby="who-may-do-what" data-setting="site-rules">
      <h3 id="who-may-do-what" className={styles.title}>{t('Who may do what')}</h3>
      <p className={styles.summary}>{t('Here you decide what Lucy may do on each website and with each connection. Allow: without asking. Ask first: Lucy asks you each time. Never: not at all.')}</p>
      <p className={styles.summary}>{t('Lucy never types passwords or payment data and never solves a CAPTCHA: those steps are always yours. Sending, paying and deleting always need your yes.')}</p>
      {!list.persistent && <p className={styles.notice}>{t('These choices last until StarkLLM closes, because they cannot be stored encrypted here.')}</p>}
      {list.unreadable && <p className={styles.notice} role="alert">{t('The saved choices could not be read. The standard levels apply.')}</p>}
      {message && <p className={styles.notice} role="status">{message}</p>}
      <Table title={t('Websites')} rows={sites} onChange={change} onReset={reset} first={otherSites} />
      <form className={styles.add} onSubmit={addSite}>
        <input type="text" dir="ltr" value={hostText} onChange={(e) => setHostText(e.target.value)} placeholder="example.org"
          aria-label={t('Address of the website')} spellCheck={false} autoComplete="off" maxLength={260} />
        <button type="submit" className={styles.btn} disabled={!hostText.trim()}>{t('Add a website')}</button>
      </form>
      <Table title={t('Connections')} rows={conns} onChange={change} onReset={reset} empty={t('No connection is set up.')} />
      {web.length > 0 && <WebTable rows={web} onChange={change} />}
      <PermissionsRoutines token={token} />
    </section>
  );
}

import React, { useCallback, useEffect, useState } from 'react';
import { Plug, Compass, AlertTriangle, CheckCircle, Loader, OctagonX, Package, ListChecks } from 'lucide-react';
import styles from './Settings.module.css';
import parts from './SettingsParts.module.css';
import { Experts } from './SettingsParts';
import McpServers, { TierBadge } from './McpServers';
import { t, language, locale } from '../i18n';
import { connectionsBridge, initialValues, missingRequired, formatBytes } from '../utils/connections';
import { Field, errorText } from './ConnectionsInstall';
import { mcpBridge } from '../utils/mcpBridge';
import { UI_LOCALE } from '../utils/locale';
import { isolate } from '../utils/bidi';

// Settings › Connections (docs/connections.md): popular apps through MCP with a few clicks. The desktop app installs
// the pinned package with its own runtimes, keeps secrets in Windows Credential Manager and starts the server with all
// its tools switched off.

function BundlePreview({ preview, onDone, onCancel }) {
  const bridge = connectionsBridge();
  const [values, setValues] = useState(() => initialValues(preview.fields));
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState('');
  const m = preview.manifest;
  const install = async () => {
    const missing = missingRequired(preview.fields, values);
    if (missing.length) { setErrors(Object.fromEntries(missing.map((id) => [id, 'required']))); return; }
    setBusy(true);
    const r = await bridge.installBundle(preview.token, values);
    setBusy(false);
    if (r && r.ok) { onDone(r); return; }
    if (r && (r.error === 'cancelled' || r.error === 'busy')) return;
    if (r && r.errors) setErrors(Object.fromEntries(r.errors.map((e) => [e.field || '', e.error])));
    setError(errorText(r));
  };
  return (
    <div style={{ border: '1px solid var(--border-color)', borderRadius: 8, padding: '0.8rem', marginTop: '0.6rem' }}>
      <strong>{m.name}</strong> <span style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{t('Version {version}', { version: m.version })}</span>
      {m.description && <p style={{ margin: '0.3rem 0', fontSize: '0.88rem' }}>{m.description}</p>}
      <ul style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', margin: '0.3rem 0', paddingInlineStart: '1.1rem' }}>
        {m.author && <li>{t('From: {author}', { author: isolate(m.author) })}</li>}
        {m.license && <li>{t('Licence: {license}', { license: isolate(m.license) })}</li>}
        <li>{t('Runs with: {type}', { type: m.serverType })} · <code>{[m.command, ...m.args].join(' ').slice(0, 200)}</code></li>
        <li>{t('{count} files, {size} unpacked', { count: m.fileCount, size: formatBytes(m.unpackedSize, UI_LOCALE) })}</li>
      </ul>
      {m.tools.length > 0 && (
        <>
          <strong style={{ fontSize: '0.88rem' }}>{t('Tools it offers')}</strong>
          <ul style={{ listStyle: 'none', padding: 0, margin: '0.3rem 0 0.6rem', fontSize: '0.85rem' }}>
            {m.tools.map((tool) => <li key={tool.name}><code>{tool.name}</code> <TierBadge tier={tool.tier} /></li>)}
          </ul>
        </>
      )}
      <div className={styles.infoBox} style={{ marginBottom: '0.6rem' }}>
        <AlertTriangle size={14} /> {t('StarkLLM has not checked this bundle. Install it only if you trust where it comes from. Its tools start switched off, and every call asks you.')}
      </div>
      {preview.fields.map((f) => (
        <Field key={f.id} field={f} value={values[f.id]} error={errors[f.id]} onChange={(v) => setValues({ ...values, [f.id]: v })}
          onPick={async () => { const r = await bridge.pickFolder(); if (r && r.path) setValues({ ...values, [f.id]: r.path }); }} />
      ))}
      {error && <p style={{ color: 'var(--danger-text)', fontSize: '0.85rem' }}>{error}</p>}
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" className="btn-primary" disabled={busy} onClick={install}>{busy ? <Loader size={14} className="spin" /> : <Package size={14} />} {t('Install bundle')}</button>
        <button type="button" className="btn-secondary" disabled={busy} onClick={onCancel}>{t('Cancel')}</button>
      </div>
    </div>
  );
}

function AuditLog() {
  const mcp = mcpBridge();
  const [rows, setRows] = useState(null);
  const toggle = async () => {
    if (rows) { setRows(null); return; }
    const r = await mcp.audit(100);
    setRows((r && r.entries) || []);
  };
  // invalid: the tool did not run (an argument rule, a missing or wrong argument); the server got nothing
  const notRun = (e) => (String(e.error || '').startsWith('argument rule:') ? t('not run: only a file in the chosen folders') : t('not run'));
  const outcome = (e) => (e.outcome === 'ok' ? t('{size} returned', { size: formatBytes(e.resultBytes, UI_LOCALE) }) : e.outcome === 'refused' ? t('refused') : e.outcome === 'invalid' ? notRun(e) : t('error'));
  return (
    <div>
      <button type="button" className="btn-secondary" onClick={toggle}><ListChecks size={14} /> {rows ? t('Hide the call log') : t('Show the call log')}</button>
      {rows && (rows.length === 0 ? <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{t('No calls yet.')}</p> : (
        <div style={{ overflowX: 'auto', marginTop: '0.5rem' }}>
          <table style={{ fontSize: '0.8rem', borderCollapse: 'collapse', width: '100%' }}>
            <thead>
              <tr>{[t('Time'), t('Connection'), t('Tool'), t('Risk'), t('Arguments'), t('Result')].map((h) => <th key={h} style={{ textAlign: 'start', padding: '2px 6px' }}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((e, i) => (
                <tr key={`${e.time}-${i}`} style={{ borderTop: '1px solid var(--border-color)' }}>
                  <td style={{ padding: '2px 6px', whiteSpace: 'nowrap' }}>{new Date(e.time).toLocaleString(locale())}</td>
                  <td style={{ padding: '2px 6px' }}>{e.server}</td>
                  <td style={{ padding: '2px 6px' }}><code>{e.tool}</code></td>
                  <td style={{ padding: '2px 6px' }}><TierBadge tier={e.tier} /></td>
                  <td style={{ padding: '2px 6px', maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={e.args} dir="ltr"><code>{e.args}</code></td>
                  <td style={{ padding: '2px 6px', minWidth: 120 }}>{outcome(e)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

export default function ConnectionsPanel({ onFind }) {
  const bridge = connectionsBridge();
  const mcp = mcpBridge();
  const [meta, setMeta] = useState({});
  const [notice, setNotice] = useState('');
  const [bundle, setBundle] = useState(null);
  const [bundleError, setBundleError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [dragging, setDragging] = useState(false);

  const load = useCallback(() => {
    if (!bridge) return;
    bridge.catalog(language()).then((r) => {
      if (r && r.entries) setMeta({ secretStore: r.secretStore, offline: r.offline });
    }).catch(() => {});
  }, [bridge]);
  useEffect(() => { load(); }, [load, refresh]);
  // a .mcpb file opened with StarkLLM: shown here, nothing is installed before the user says yes
  useEffect(() => {
    if (!bridge) return undefined;
    const take = () => bridge.pendingBundle().then((r) => { if (r && r.ok) setBundle(r); else if (r && r.error) setBundleError(errorText(r)); }).catch(() => {});
    take();
    return bridge.onOpenBundle(take);
  }, [bridge]);
  if (!bridge || !mcp) return null;

  const installed = (r) => {
    setBundle(null);
    setNotice(r.startError ? t('Installed, but it did not start yet: {message}', { message: r.startError }) : t('Installed. All its tools are switched off: turn on the ones you want below.'));
    setRefresh((n) => n + 1);
  };
  const preview = (r) => {
    if (!r || r.canceled) return;
    if (r.ok) { setBundle(r); setBundleError(''); } else setBundleError(errorText(r));
  };
  const onDrop = async (e) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!file) return;
    if (!/\.(mcpb|dxt)$/i.test(file.name)) { setBundleError(errorText({ error: 'not-a-bundle' })); return; }
    preview(await bridge.previewDroppedBundle(file));
  };
  const stopAll = async () => {
    await mcp.stopAll();
    setNotice(t('All connections are stopped.'));
    setRefresh((n) => n + 1);
  };

  return (
    <>
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <Plug size={18} />
        <h2>{t('Connections')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('Connect StarkLLM to apps on this computer with a few clicks. StarkLLM installs what is needed by itself. Every tool starts switched off, and every call asks you first.')}
      </p>
      {meta.offline && <div className={styles.infoBox}><AlertTriangle size={14} /> {errorText({ error: 'offline' })}</div>}
      {meta.secretStore === 'none' && <div className={styles.infoBox}><AlertTriangle size={14} /> {t('Secrets cannot be stored safely on this system, so connections with a password or key cannot be installed.')}</div>}
      {notice && <div className={styles.infoBox} style={{ marginTop: '0.6rem' }}><CheckCircle size={14} /> {notice}</div>}

      {/* the catalog is on the Connections page of the sidebar (ConnectionsDirectory.jsx); here what is installed */}
      {onFind && (
        <p style={{ marginTop: '1rem' }}>
          <button type="button" className="btn-primary" onClick={onFind}><Compass size={14} /> {t('Find connections')}</button>
        </p>
      )}

      <div className={styles.divider} />
      <h3 className={styles.h3}>{t('Your connections')}</h3>
      <McpServers kinds={['catalog', 'bundle']} allowAdd={false} refreshKey={refresh} onChange={() => setRefresh((n) => n + 1)} />

      <div className={styles.divider} />
      <h3 className={styles.h3}>{t('Safety')}</h3>
      <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
        {t('Tools that only read may be allowed for one session. Tools that change, run, send or delete ask every time and show all their arguments. Secrets stay in Windows Credential Manager.')}
      </p>
      <button type="button" className="btn-secondary" style={{ borderColor: 'var(--danger)', color: 'var(--danger-text)' }} onClick={stopAll}><OctagonX size={14} /> {t('Stop all connections')}</button>
      <span style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: 4 }}>{t('Ends every running connection at once and forgets the tools you allowed for this session.')}</span>
    </div>
    {/* a .mcpb file that was opened with StarkLLM waits for an answer: the part opens by itself */}
    <Experts what={t('Connections from a file, and a list of what the tools did')} open={Boolean(bundle || bundleError)}>
      <div className={parts.wide} data-setting="mcpb-file">
        <h3 className={styles.h3}>{t('Install from a .mcpb file')}</h3>
        <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
          {t('A .mcpb file is a packaged connection. StarkLLM shows what it contains and asks before installing it.')}
        </p>
        <div
          onDragOver={(ev) => { ev.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          style={{ border: `2px dashed ${dragging ? '#d4af37' : 'var(--border-color)'}`, borderRadius: 8, padding: '0.8rem', display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}
        >
          <button type="button" className="btn-secondary" disabled={meta.offline} onClick={async () => preview(await bridge.chooseBundle())}><Package size={14} /> {t('Choose a .mcpb file…')}</button>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{t('…or drop a .mcpb file here.')}</span>
        </div>
        {bundleError && <p style={{ color: 'var(--danger-text)', fontSize: '0.85rem' }}>{bundleError}</p>}
        {bundle && <BundlePreview key={bundle.token} preview={bundle} onDone={installed} onCancel={() => setBundle(null)} />}
      </div>
      <div className={parts.wide} data-setting="call-log"><AuditLog /></div>
    </Experts>
    </>
  );
}

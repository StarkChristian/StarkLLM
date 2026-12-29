import React, { useEffect, useState } from 'react';
import { Download, FolderOpen, AlertTriangle, Loader } from 'lucide-react';
import styles from './Settings.module.css';
import { t, language } from '../i18n';
import { connectionsBridge, initialValues, missingRequired } from '../utils/connections';

// The form that installs a catalog entry (docs/connections.md), used by the Connections page and Settings › Connections.
// The desktop app checks every answer again, asks in its own window and installs.

export const fieldErrorText = (code) => ({
  required: t('Required'),
  folder: t('Please choose a full folder path.'),
  'folder-plain': t('Please choose a folder on this computer whose path has no comma or semicolon.'),
  number: t('Please enter a number from 1 to 65535.'),
  'not-local': t('Only addresses on this computer are allowed here.'),
  'lan-not-allowed': t('Only addresses on this computer are allowed here.'),
  'binds-all': t('Refused: this would listen on every network interface (0.0.0.0).'),
  'needs-https': t('An address on the internet must start with https://.'),
  'invalid-url': t('Please enter an address such as http://127.0.0.1:8188.'),
}[code] || t('This value is not valid.'));

export function errorText(r) {
  const code = r && r.error;
  return ({
    offline: t('StarkLLM is fully offline: connections cannot be installed or started.'),
    'runtime-missing': t('The runtime for this connection is missing from this StarkLLM installation. Please install the current StarkLLM version.'),
    'needs-acknowledgement': t('Please confirm first that you understand the risk.'),
    'too-many': t('There are too many connections. Please remove one first.'),
    expired: t('The preview of the bundle expired. Please open the file again.'),
    'not-on-mac': t('Connections that start a program are not available on the Mac yet.'),
    'not-a-bundle': t('This is not a .mcpb file.'),
    'binds-all': t('Refused: this would listen on every network interface (0.0.0.0).'),
    invalid: t('Please check the marked fields.'),
  }[code]) || t('That did not work: {message}', { message: (r && (r.message || r.error)) || '?' });
}

export function Field({ field, value, error, onChange, onPick }) {
  const id = `conn-field-${field.id}`;
  const common = { id, 'aria-invalid': error ? 'true' : undefined };
  let input;
  if (field.kind === 'checkbox') {
    input = (
      <label htmlFor={id} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <input {...common} type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} /> {field.label}
      </label>
    );
  } else if (field.kind === 'folder') {
    input = (
      <div style={{ display: 'flex', gap: 6 }}>
        <input {...common} value={value} readOnly placeholder={t('No folder chosen')} style={{ flex: 1 }} />
        <button type="button" className="btn-secondary" onClick={onPick}><FolderOpen size={14} /> {t('Choose folder…')}</button>
      </div>
    );
  } else {
    input = (
      <input
        {...common}
        type={field.kind === 'secret' ? 'password' : field.kind === 'number' ? 'number' : 'text'}
        autoComplete="off"
        value={value}
        placeholder={field.placeholder || ''}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }
  return (
    <div className={styles.formGroup} style={{ marginBottom: '0.6rem' }}>
      {field.kind !== 'checkbox' && <label className={styles.label} htmlFor={id}>{field.label}{field.required ? ' *' : ''}</label>}
      {input}
      {field.hint && <span style={{ display: 'block', color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: 2 }}>{field.hint}</span>}
      {error && <span style={{ display: 'block', color: 'var(--danger-text)', fontSize: '0.82rem' }}>{fieldErrorText(error)}</span>}
    </div>
  );
}

export function InstallForm({ entry, onDone, onCancel }) {
  const bridge = connectionsBridge();
  const [values, setValues] = useState(() => initialValues(entry.fields));
  const [ack, setAck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(null);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState('');
  useEffect(() => bridge.onProgress((p) => { if (p && p.id === entry.id) setProgress(p); }), [bridge, entry.id]);

  const install = async () => {
    const missing = missingRequired(entry.fields, values);
    if (missing.length) { setErrors(Object.fromEntries(missing.map((id) => [id, 'required']))); return; }
    setBusy(true);
    setError('');
    setErrors({});
    const r = await bridge.install(entry.id, values, { acknowledged: ack, lang: language() });
    setBusy(false);
    setProgress(null);
    if (r && r.ok) { onDone(r); return; }
    if (r && (r.error === 'cancelled' || r.error === 'busy')) return; // the user said no in the desktop app's own question
    if (r && r.errors) setErrors(Object.fromEntries(r.errors.map((e) => [e.field || '', e.error])));
    setError(errorText(r));
  };

  return (
    <div style={{ border: '1px solid var(--border-color)', borderRadius: 8, padding: '0.8rem', marginTop: '0.6rem' }}>
      {entry.steps.length > 0 && (
        <>
          <strong>{t('Before you start')}</strong>
          <ol style={{ margin: '0.3rem 0 0.8rem 1.2rem', padding: 0, fontSize: '0.88rem' }}>
            {entry.steps.map((s) => <li key={s}>{s}</li>)}
          </ol>
        </>
      )}
      {entry.readOnlyByDefault && <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{t('Read-only until you allow changes.')}</p>}
      {entry.network === 'lan' && (
        <div className={styles.infoBox} style={{ marginBottom: '0.6rem' }}>
          <AlertTriangle size={14} /> {entry.internet
            ? t('This connection leaves this computer: it talks to a device on your home network or to your own server on the internet. It is listed in Settings › Privacy and permissions.')
            : t('This connection leaves this computer: it talks to a device on your home network. It is listed in Settings › Privacy and permissions.')}
        </div>
      )}
      {entry.fields.map((f) => (
        <Field
          key={f.id}
          field={f}
          value={values[f.id]}
          error={errors[f.id] || (f.kind === 'url' && errors.url)}
          onChange={(v) => setValues({ ...values, [f.id]: v })}
          onPick={async () => { const r = await bridge.pickFolder(); if (r && r.path) setValues({ ...values, [f.id]: r.path }); }}
        />
      ))}
      {entry.advanced && (
        <div className={styles.infoBox} style={{ margin: '0.6rem 0', borderColor: 'var(--danger-text)' }}>
          <AlertTriangle size={14} color="var(--danger)" /> {entry.advancedWarning}
          <label style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 6 }}>
            <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} /> {t('I understand the risk and want to turn this on.')}
          </label>
        </div>
      )}
      {progress && <p style={{ fontSize: '0.85rem' }}><Loader size={13} className="spin" /> {t('Installing… step {step} of {total}', { step: progress.step, total: progress.total })}</p>}
      {busy && !progress && <p style={{ fontSize: '0.85rem' }}><Loader size={13} className="spin" /> {t('Installing…')}</p>}
      {error && <p style={{ color: 'var(--danger-text)', fontSize: '0.85rem' }}>{error}</p>}
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" className="btn-primary" disabled={busy || (entry.advanced && !ack)} onClick={install}><Download size={14} /> {t('Install and connect')}</button>
        <button type="button" className="btn-secondary" disabled={busy} onClick={onCancel}>{t('Cancel')}</button>
      </div>
    </div>
  );
}

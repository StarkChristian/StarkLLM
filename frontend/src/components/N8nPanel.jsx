import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle, AlertTriangle, FolderOpen, Unplug, PlugZap, LogIn } from 'lucide-react';
import styles from './Settings.module.css';
import { t } from '../i18n';
import HelpButton from './HelpButton';
import ConfirmDialog from './ConfirmDialog';

// The user's own n8n (docs/connections.md, "n8n"; desktop/n8n.js): its address, and the sign-in with n8n in the browser
// (OAuth, desktop/n8n-oauth.js; it survives a restart of n8n) or an access token the user makes in n8n.
// The assistant then lists, explains, creates, edits and test-runs workflows without clicking in n8n's page; switching
// a workflow on and deleting one wait for a yes in the chat. Only in the desktop app.
export const n8nBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.n8n) || null;

export const n8nErrorText = (code) => ({
  invalid: t('This is not a web address such as http://127.0.0.1:5678.'),
  'binds-all': t('0.0.0.0 is not an address to connect to. Use http://127.0.0.1:5678.'),
  own: t('This is an address of StarkLLM itself, not of n8n.'),
  'not-local': t('Only an address on this PC or in your home network, or a host you added below.'),
  'needs-https': t('A host you added must use https://, so that the token is sent encrypted.'),
  'bad-json': t('This text has no n8n address with an access token. Copy it again from n8n.'),
  'bad-token': t('The token has spaces or line breaks. Copy it again from n8n.'),
  secrets: t('This system has no protected place for the token.'),
  'no-token': t('Sign in with n8n, or paste an access token from n8n.'),
  unauthorized: t("n8n refused the token. This happens after n8n restarts. In n8n, open the MCP access, click \"Generate new token\", then paste the new token here."),
  'no-mcp': t('n8n answers, but its MCP access is off. In n8n, open Settings › AI › Instance level MCP and click Enable.'),
  'n8n-error': t('n8n answered with an error. Please check n8n.'),
  unreachable: t('n8n does not answer at this address. Is it running?'),
  'no-tools': t('This n8n offers no workflow tools. Please update n8n.'),
  offline: t('StarkLLM is fully offline: tool servers are off.'),
  'oauth-expired': t('The sign-in to n8n has ended. Click “Sign in with n8n” again.'),
  'oauth-unsupported': t('This n8n does not offer the sign-in. Update n8n, or use an access token.'),
  'oauth-foreign': t("n8n's sign-in points to another address. StarkLLM did not use it."),
  'oauth-denied': t('The sign-in was not allowed in n8n.'),
  'oauth-timeout': t('The sign-in took too long. Please try again.'),
  'oauth-failed': t('The sign-in to n8n did not work. Please try again.'),
  'oauth-cancelled': '', // the user clicked Cancel
}[code] ?? (code ? t('Something went wrong. Please try again.') : ''));

export default function N8nPanel() {
  const bridge = n8nBridge();
  const [state, setState] = useState(null);
  const [url, setUrl] = useState('');
  const [token, setToken] = useState('');
  const [hosts, setHosts] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [forgetting, setForgetting] = useState(false);
  const [signing, setSigning] = useState(false);
  const take = useCallback((r, fill = false) => {
    if (!r) return;
    setState(r);
    setError(r.error ? n8nErrorText(r.error) : '');
    if (fill) { setUrl(r.url || ''); setHosts((r.hosts || []).join('\n')); }
  }, []);
  useEffect(() => { if (bridge) bridge.get().then((r) => take(r, true)).catch(() => {}); }, [bridge, take]);
  if (!bridge) return null;

  const save = async () => {
    setBusy(true);
    try {
      const r = await bridge.save({ url, token, hosts: hosts.split(/\s+/).filter(Boolean) });
      take(r, !!(r && !r.error));
      if (r && !r.error) setToken('');
    } finally {
      setBusy(false);
    }
  };
  // the sign-in with n8n: the browser opens n8n's page; this waits until n8n sends the user back (or Cancel)
  const signIn = async () => {
    setSigning(true);
    setError('');
    try {
      const r = await bridge.signIn({ url, hosts: hosts.split(/\s+/).filter(Boolean) });
      take(r, !!(r && !r.error));
      if (r && !r.error) setToken('');
    } finally {
      setSigning(false);
    }
  };
  const forget = async () => {
    setForgetting(false);
    const r = await bridge.disconnect();
    take(r, true);
    setToken('');
  };

  return (
    <div style={{ marginTop: '1.6rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <h3 style={{ margin: 0 }}>{t('Your own n8n')}</h3>
        <HelpButton topic="connections#n8n" label={t('Your own n8n')} />
      </div>
      <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem' }}>
        {t('The assistant can list, explain, create, change and test your n8n workflows, through the MCP access of your own n8n. It does not click in n8n. Switching a workflow on and deleting one always wait for your yes in the chat. Before every change, StarkLLM saves a backup.')}
      </p>
      <p style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
        {t('n8n is a separate program of its own makers. StarkLLM does not include or install it; you run your own n8n.')}
      </p>
      <ol style={{ fontSize: '0.86rem', paddingInlineStart: '1.2rem', margin: '0.4rem 0 0.8rem' }}>
        <li>{t('In n8n, open Settings › AI › Instance level MCP and click Enable.')}</li>
        <li>{t('In each workflow the assistant may see, turn on “Available in MCP” in the workflow settings. New workflows the assistant creates have it.')}</li>
        <li>{t('Enter the address of n8n and click “Sign in with n8n”. Your browser opens n8n: sign in there and allow StarkLLM. This connection keeps working when n8n restarts.')}</li>
      </ol>
      <p style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
        {t('Or use an access token: in n8n, under “Connect a client”, choose the access token and copy it (n8n shows it only once). Paste it below and click Connect; the whole JSON n8n shows there also works in the address field. After n8n restarts, you need a new token.')}
      </p>

      <div style={{ display: 'grid', gap: '0.5rem', maxWidth: 560 }}>
        <label className={styles.label} htmlFor="n8n-url">{t('Address of n8n')}</label>
        <input id="n8n-url" placeholder="http://127.0.0.1:5678" value={url} onChange={(e) => setUrl(e.target.value)} spellCheck={false} dir="ltr" />
        <label className={styles.label} htmlFor="n8n-token">{t('Access token (MCP)')}</label>
        <input id="n8n-token" type="password" autoComplete="off" spellCheck={false} dir="ltr" value={token} onChange={(e) => setToken(e.target.value)}
          placeholder={state && state.configured && state.auth === 'token' ? t('Saved. Paste a new one to replace it.') : ''} />
        <label className={styles.label} htmlFor="n8n-hosts">{t('Other hosts (optional)')}</label>
        <textarea id="n8n-hosts" rows={2} spellCheck={false} dir="ltr" value={hosts} onChange={(e) => setHosts(e.target.value)} placeholder="n8n.example.org" />
        <span style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
          {t('Only if your n8n runs outside this PC and your home network: one host name per line. Such a host must use https://.')}
        </span>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="btn-primary" onClick={signIn} disabled={busy || signing}><LogIn size={14} /> {t('Sign in with n8n')}</button>
          <button type="button" className="btn-secondary" onClick={save} disabled={busy || signing}><PlugZap size={14} /> {busy ? t('Connecting…') : t('Connect')}</button>
          {state && state.configured && (
            <button type="button" className="btn-secondary" onClick={() => setForgetting(true)}><Unplug size={14} /> {t('Disconnect')}</button>
          )}
        </div>
      </div>

      {signing && (
        <p style={{ fontSize: '0.88rem', marginTop: '0.6rem' }} role="status">
          {t('Waiting for you in the browser…')}{' '}
          <button type="button" className="btn-secondary" onClick={() => bridge.cancelSignIn()}>{t('Cancel')}</button>
        </p>
      )}
      {state && state.connected && (
        <p style={{ color: 'var(--success, #10b981)', fontSize: '0.88rem', marginTop: '0.6rem' }} role="status">
          <CheckCircle size={14} /> {t('Connected to n8n: {count} tools for the assistant.', { count: (state.tools || []).length })}
          {state.auth === 'oauth' && <> {t('Signed in with n8n.')}</>}
        </p>
      )}
      {error && <p style={{ color: 'var(--danger)', fontSize: '0.85rem', marginTop: '0.6rem' }} role="alert"><AlertTriangle size={14} /> {error}</p>}

      <div className={styles.infoBox} style={{ marginTop: '0.8rem' }}>
        {t('Backups: StarkLLM keeps the last {keep} versions of each workflow from before a change, deletion or restore, in its data folder. In the chat, ask the assistant to restore one.', { keep: (state && state.keep) || 20 })}
        <div style={{ marginTop: 6 }}>
          <button type="button" className="btn-secondary" onClick={() => bridge.openBackups()}><FolderOpen size={14} /> {t('Open the backup folder')}</button>
          {' '}<span style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>{t('{count} backups', { count: (state && state.backups) || 0 })}</span>
        </div>
      </div>

      {forgetting && (
        <ConfirmDialog
          title={t('Disconnect n8n?')}
          message={t('StarkLLM forgets the address and deletes the saved token. Your workflows in n8n and the backups stay as they are.')}
          confirmLabel={t('Disconnect')}
          onConfirm={forget}
          onCancel={() => setForgetting(false)}
        />
      )}
    </div>
  );
}

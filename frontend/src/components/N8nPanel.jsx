import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle, AlertTriangle, FolderOpen, Unplug, PlugZap, LogIn, RefreshCw, RotateCcw } from 'lucide-react';
import styles from './Settings.module.css';
import { t, locale } from '../i18n';
import HelpButton from './HelpButton';
import ConfirmDialog from './ConfirmDialog';
import { list } from '../utils/locale';
import N8nAddress from './N8nAddress';
import N8nSetupSteps, { otherAddressText, foundText } from './N8nSetupSteps';
import { canSignIn, firstMode, askForLocalTool, otherAddress } from '../utils/n8nSetup';

// The user's own n8n (docs/connections.md, "n8n"; desktop/n8n.js): its address and a way to sign in. Recommended:
// "Sign in with n8n" (OAuth, desktop/n8n-oauth.js): n8n's own page opens in the browser, and the sign-in survives a
// restart of n8n. Else an access token the user makes in n8n (it becomes invalid when n8n restarts).
// The assistant then lists, explains, creates, edits and test-runs workflows without clicking in n8n's page; switching
// a workflow on and deleting one wait for a yes in the chat. Only in the desktop app.
// 2.8.2 (#577): opening the panel checks the connection (desktop/n8n.js health), "Reconnect" checks it again; a token
// n8n refused is removed by the app ('token-cleared'); the backups are listed per workflow and one can be restored after
// a yes here (a deleted workflow comes back as a new one, written from its backup). In the chat a restore is the undo
// and runs without a question (owner, 12 Dec 2026).
// 2.8.3: the address comes first and is checked by itself (N8nAddress.jsx); the sign-in shows only when n8n is there.
// The first steps are a checklist in order (N8nSetupSteps.jsx); it looks again when the user comes back from n8n.
export const n8nBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.n8n) || null;

export const n8nErrorText = (code) => ({
  invalid: t('This is not a web address such as http://127.0.0.1:5678.'),
  'binds-all': t('0.0.0.0 is not an address to connect to. Use http://127.0.0.1:5678.'),
  own: t('This is an address of StarkLLM itself, not of n8n.'),
  'not-local': t('Only an address on this PC or in your home network, or a host you added below.'),
  'needs-https': t('A host you added must use https://, so that the token is sent encrypted.'),
  'bad-json': t('This text has no n8n address with an access token. Copy it again from n8n.'),
  'bad-token': t('This cannot be an access token of n8n: it has spaces, line breaks or other characters that do not belong in it. Copy it again from n8n.'),
  secrets: t('This system has no protected place for the token.'),
  'no-token': t('Paste the access token from n8n.'),
  'token-cleared': t('n8n refused the saved token, so StarkLLM removed it. This happens after n8n restarts. In n8n, open the MCP access, click "Generate new token", then paste the new token here.'),
  'not-running': t('Connect to n8n first.'),
  'no-backup': t('This backup is no longer there.'),
  unauthorized: t("n8n refused the token. This happens after n8n restarts. In n8n, open the MCP access, click \"Generate new token\", then paste the new token here."),
  'no-mcp': t('n8n answers, but its MCP access is off. In n8n, open Settings › AI › Instance level MCP and click Enable.'),
  'n8n-error': t('n8n answered with an error. Please check n8n.'),
  unreachable: t('n8n does not answer at this address. Is it running?'),
  unexpected: t('StarkLLM could not finish the request to n8n. n8n may be running: this is not a missing answer. Please try again; the log of StarkLLM has the kind of error.'),
  'no-tools': t('This n8n offers no workflow tools. Please update n8n.'),
  offline: t('StarkLLM is fully offline: tool servers are off.'),
  'signin-needed': t('n8n no longer accepts the sign-in. Sign in to n8n again.'),
  'oauth-unavailable': t('This n8n offers no sign-in for apps. Use an access token instead.'),
  'oauth-registration-refused': t('n8n does not let StarkLLM register for the sign-in. Use an access token instead.'),
  'oauth-other-origin': t('n8n names a different address for its sign-in than the one entered here. Enter the address n8n itself uses, or use an access token instead.'),
  'oauth-denied': t('The sign-in was not allowed in n8n.'),
  'oauth-timeout': t('The sign-in took longer than 5 minutes. Please try again.'),
  'oauth-state': t('The answer from the browser does not belong to this sign-in, so StarkLLM refused it. Please try again.'),
  'oauth-failed': t('n8n did not finish the sign-in. Please try again.'),
  'oauth-cancelled': t('Sign-in cancelled.'),
  busy: t('A sign-in is already waiting in the browser.'),
}[code] || (code ? t('Something went wrong. Please try again.') : ''));

export default function N8nPanel({ onOpenPrivacy = null }) {
  const bridge = n8nBridge();
  const [state, setState] = useState(null);
  const [url, setUrl] = useState('');
  const [token, setToken] = useState('');
  const [hosts, setHosts] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [forgetting, setForgetting] = useState(false);
  const [mode, setMode] = useState('token'); // 'oauth' (Sign in with n8n) or 'token'
  const [oauthOk, setOauthOk] = useState(false);
  const chosen = useRef(false); // the user picked the method: discovery no longer switches it
  const [signingIn, setSigningIn] = useState(false);
  const [checking, setChecking] = useState(false);
  const [saved, setSaved] = useState(null); // { workflows: [{ workflowId, name, inN8n, backups: [{ id, action, time }] }], connected }
  const [open, setOpen] = useState(''); // the workflow whose backups are shown
  const [asking, setAsking] = useState(null); // { backup, workflow }: the restore waiting for the yes
  const [restored, setRestored] = useState(null); // { id, ok, workflowId }
  const [restoring, setRestoring] = useState('');
  const [setup, setSetup] = useState(null); // the checklist: what is done (bridge.setup)
  const [other, setOther] = useState(null); // n8n names another address for itself: { named, address }
  const [looking, setLooking] = useState(false);
  const lookNo = useRef(0); // only the newest answer counts
  const take = useCallback((r, fill = false) => {
    if (!r) return;
    setState(r);
    setError(r.error || '');
    if (fill) { setUrl(r.url || ''); setHosts((r.hosts || []).join('\n')); }
  }, []);
  const probe = useCallback(async (address, hostList, configured, auth) => {
    const no = ++lookNo.current;
    setLooking(true);
    const [found, seen] = await Promise.all([
      bridge && bridge.discover ? bridge.discover({ url: address, hosts: hostList }).catch(() => null) : null,
      bridge && bridge.setup ? bridge.setup({ url: address, hosts: hostList }).catch(() => null) : null,
    ]);
    if (no !== lookNo.current) return;
    const ok = Boolean(found && found.oauth);
    setLooking(false);
    setOauthOk(ok);
    setOther(otherAddress(found));
    setSetup(seen);
    if (!chosen.current) setMode(firstMode({ configured, auth, oauth: ok, mcp: seen ? seen.mcp : true }));
    if (!chosen.current && seen && seen.pasted) setMode('token'); // the JSON copied from n8n has its token in it
  }, [bridge]);
  const loadBackups = useCallback(async () => {
    if (!bridge || !bridge.backups) return;
    try { setSaved(await bridge.backups()); } catch { /* the list stays as it was */ }
  }, [bridge]);
  useEffect(() => {
    if (!bridge) return;
    bridge.get().then((r) => take(r, true)).catch(() => {});
    // is n8n still there? (one cheap request; a lost connection is tried again)
    if (bridge.health) {
      setChecking(true);
      bridge.health().then((r) => take(r)).catch(() => {}).finally(() => { setChecking(false); loadBackups(); });
    } else loadBackups();
  }, [bridge, take, loadBackups]);
  const lookAgain = () => probe(url, hosts.split(/\s+/).filter(Boolean), state && state.configured, state && state.auth);
  const again = useRef(lookAgain);
  useEffect(() => { again.current = lookAgain; });
  // the connection changed (signed in, connected, disconnected), or the user comes back from n8n's page: look again
  const connected = Boolean(state && state.connected);
  const loaded = Boolean(state);
  useEffect(() => { if (loaded) again.current(); }, [connected, loaded]);
  useEffect(() => {
    if (!bridge || !bridge.setup) return undefined;
    const back = () => { if (loaded) again.current(); };
    window.addEventListener('focus', back);
    return () => window.removeEventListener('focus', back);
  }, [bridge, loaded]);
  if (!bridge) return null;

  const hostList = () => hosts.split(/\s+/).filter(Boolean);
  const save = async () => {
    setBusy(true);
    try {
      const r = await bridge.save({ url, token, hosts: hostList(), auth: 'token' });
      take(r, !!(r && !r.error));
      if (r && !r.error) setToken('');
    } finally {
      setBusy(false);
    }
  };
  const signIn = async () => {
    setSigningIn(true);
    setError('');
    try {
      const r = await bridge.signIn({ url, hosts: hostList() });
      setOther(otherAddress(r));
      take(r, !!(r && !r.error));
      if (r && !r.error) { setMode('oauth'); chosen.current = true; }
    } finally {
      setSigningIn(false);
    }
  };
  // the same n8n under the name that is allowed for StarkLLM's browser (localhost or 127.0.0.1), after the user's click
  const takeAllowed = async (address) => {
    setUrl(address);
    let s = state;
    if (state && state.configured) {
      setBusy(true);
      try { s = await bridge.save({ url: address, hosts: hostList() }); take(s); } finally { setBusy(false); }
    }
    probe(address, hostList(), s && s.configured, s && s.auth);
  };
  // another address in the field: what was found belongs to the old one, also an answer still on its way
  const changeUrl = (v) => { lookNo.current++; setLooking(false); setSetup(null); setOther(null); setError(''); setUrl(v); };
  // an n8n found on this PC: only the field changes and is checked; nothing is saved or sent there before the next click
  const useFound = (address) => { changeUrl(address); probe(address, hostList(), state && state.configured, state && state.auth); };
  const reconnect = async () => {
    setChecking(true);
    setError('');
    try {
      take(await (bridge.health ? bridge.health() : bridge.connect()));
    } finally {
      setChecking(false);
      loadBackups();
    }
  };
  const restore = async () => {
    const b = asking && asking.backup;
    setAsking(null);
    if (!b) return;
    setRestoring(b.id);
    setRestored(null);
    try {
      const r = await bridge.restore(b.id);
      setRestored({ id: b.id, ok: Boolean(r && r.ok && r.verified), workflowId: (r && r.workflowId) || '' });
      if (r && (r.code || (r.error && r.error !== 'failed'))) setError(r.code || r.error);
    } finally {
      setRestoring('');
      loadBackups();
    }
  };
  const when = (iso) => (iso ? new Date(iso).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' }) : '');
  const actionText = (a) => ({
    edit: t('before a change'), delete: t('before deleting'), restore: t('before a restore'), create: t('right after it was made'),
  }[a] || '');
  const pick = (m) => { setMode(m); chosen.current = true; setError(''); };
  const forget = async () => {
    setForgetting(false);
    const r = await bridge.disconnect();
    take(r, true);
    setToken('');
  };
  // how the connection was made counts (real n8n, 16 Dec 2026: signed in with OAuth, the panel showed the token help
  // "... not OAuth"): a sign-in with n8n shows its own steps unless the user chose the token way just now
  const oauthMode = mode === 'oauth' || Boolean(state && state.configured && state.auth === 'oauth' && !(chosen.current && mode === 'token'));
  const guided = Boolean(setup && !setup.error); // the checklist is shown
  const ready = !bridge.setup || canSignIn(setup, state && state.configured);
  const signInLabel = error === 'signin-needed' ? t('Sign in to n8n again') : t('Sign in with n8n (recommended)');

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
      <N8nAddress url={url} hosts={hosts} setup={setup} checking={looking} errorText={n8nErrorText} onUrl={changeUrl} onHosts={setHosts} onCheck={lookAgain}
        onUse={useFound} find={bridge.find ? () => bridge.find() : null} />
      <N8nSetupSteps setup={setup} checking={looking} signingIn={signingIn || busy} tokenOnly={!oauthMode && !oauthOk} other={other} onSignIn={signIn} onCheck={lookAgain}
        onUse={takeAllowed} onOpen={(step) => bridge.setupOpen(step, { url, hosts: hostList() })}
        onLocal={(origin) => { askForLocalTool(origin); if (onOpenPrivacy) onOpenPrivacy(); }} />
      {ready && <>
      <ol style={{ fontSize: '0.86rem', listStyle: guided && oauthMode ? 'none' : undefined, paddingInlineStart: guided && oauthMode ? 0 : '1.2rem', margin: '0.4rem 0 0.8rem' }}>
        {oauthMode
          ? !guided && <li>{t('In n8n, open Settings › AI › Instance level MCP and click Enable.')}</li>
          : oauthOk
            ? <li>{t('In n8n, open Settings › AI › Instance level MCP and click Enable. Under “Connect a client”, choose the access token (API key) and copy it. n8n shows it only once.')}</li>
            : <li>{t('In n8n, open Settings › AI › Instance level MCP and click Enable. Under “Connect a client”, choose the access token (API key), not OAuth, and copy it. n8n shows it only once.')}</li>}
        <li>{t('In each workflow the assistant may see, turn on “Available in MCP” in the workflow settings. New workflows the assistant creates have it.')}</li>
        {oauthMode
          ? !guided && <li>{t('Click “Sign in with n8n”. Your browser opens n8n: sign in there and allow StarkLLM. StarkLLM never sees your n8n password, and the sign-in stays valid when n8n restarts.')}</li>
          : <li>{t('Paste the address and the token here and click Connect. You can also paste the whole JSON that n8n shows under “Connect a client” into the address field.')}</li>}
      </ol>

      <div style={{ display: 'grid', gap: '0.5rem', maxWidth: 560 }}>
        {!oauthMode && (
          <>
            <label className={styles.label} htmlFor="n8n-token">{t('Access token (MCP)')}</label>
            <input id="n8n-token" type="password" autoComplete="off" spellCheck={false} dir="ltr" value={token} onChange={(e) => setToken(e.target.value)}
              placeholder={state && state.configured && state.auth !== 'oauth' ? t('Saved. Paste a new one to replace it.') : ''} />
          </>
        )}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          {oauthMode
            ? <button type="button" className="btn-primary" onClick={signIn} disabled={signingIn || busy}><LogIn size={14} /> {signInLabel}</button>
            : <button type="button" className="btn-primary" onClick={save} disabled={busy || signingIn}><PlugZap size={14} /> {busy ? t('Connecting…') : t('Connect')}</button>}
          {!oauthMode && oauthOk && (
            <button type="button" className="btn-secondary" onClick={() => pick('oauth')} disabled={signingIn}><LogIn size={14} /> {t('Sign in with n8n (recommended)')}</button>
          )}
          {signingIn && <button type="button" className="btn-secondary" onClick={() => bridge.cancelSignIn()}>{t('Cancel')}</button>}
          {state && state.configured && !signingIn && (
            <button type="button" className="btn-secondary" onClick={reconnect} disabled={checking || busy}><RefreshCw size={14} className={checking ? 'spin' : ''} /> {checking ? t('Checking…') : t('Reconnect')}</button>
          )}
          {state && state.configured && !signingIn && (
            <button type="button" className="btn-secondary" onClick={() => setForgetting(true)}><Unplug size={14} /> {t('Disconnect')}</button>
          )}
        </div>
        {oauthMode && !signingIn && (
          <button type="button" className="btn-secondary" style={{ justifySelf: 'start' }} onClick={() => pick('token')}>{t('Use an access token instead')}</button>
        )}
        {signingIn && <span role="status" style={{ fontSize: '0.85rem' }}>{t('Waiting for your approval in n8n in the browser…')}</span>}
      </div>
      </>}

      {state && state.connected && (
        <p style={{ color: 'var(--success, #10b981)', fontSize: '0.88rem', marginTop: '0.6rem' }} role="status">
          <CheckCircle size={14} /> {t('Connected to n8n: {count} tools for the assistant.', { count: (state.tools || []).length })}
          {state.checkedAt && <>{' '}<span style={{ color: 'var(--text-secondary)' }}>{t('Checked: {time}', { time: when(state.checkedAt) })}</span></>}
        </p>
      )}
      {/* n8n's protected instance refused a change (n8n 2.49.9: "This instance is protected") */}
      {state && state.connected && state.protected && (
        <p style={{ color: 'var(--warning, #b45309)', fontSize: '0.85rem', marginTop: '0.4rem' }} role="status">
          <AlertTriangle size={14} /> {t('This n8n is protected: it allows only reading and production runs, so StarkLLM cannot create or change workflows. The n8n admin can lift the protection in n8n; then try again.')}
        </p>
      )}
      {/* n8n serves only its reading tools (real n8n 2.49.9 with OAuth, 16 Dec 2026): say so, why, and what to do */}
      {state && state.connected && state.readOnly && (
        <div style={{ color: 'var(--warning, #b45309)', fontSize: '0.85rem', marginTop: '0.4rem' }} role="status">
          <AlertTriangle size={14} /> <strong>{t('n8n allows only reading: creating or changing workflows is not available on this connection.')}</strong>
          {state.readOnly.missing && state.readOnly.missing.length > 0 && <div dir="auto">{t('Not offered by n8n: {tools}.', { tools: list(state.readOnly.missing) })}</div>}
          {state.readOnly.scopes && state.readOnly.scopes.length > 0 && <div dir="auto">{t('Not granted at the sign-in: {scopes}.', { scopes: list(state.readOnly.scopes) })}</div>}
          <div>{state.readOnly.oauth
            ? t('What to do: sign in to n8n again and allow all the access StarkLLM asks for, or update n8n. Until then the assistant can only read workflows and will say so.')
            : t('What to do: check in n8n that this MCP access may create and change workflows, or update n8n; then press Reconnect. Until then the assistant can only read workflows and will say so.')}</div>
        </div>
      )}
      {error && !(error === 'unreachable' && setup && !setup.error && !setup.running) && (
        <p style={{ color: 'var(--danger)', fontSize: '0.85rem', marginTop: '0.6rem' }} role="alert">
          <AlertTriangle size={14} /> {error === 'oauth-other-origin' && other ? otherAddressText(other) : error === 'unreachable' ? foundText('none', (setup && setup.origin) || url || 'http://127.0.0.1:5678') : n8nErrorText(error)}
          {error === 'signin-needed' && !oauthMode && (
            <>{' '}<button type="button" className="btn-secondary" onClick={signIn} disabled={signingIn}><LogIn size={14} /> {t('Sign in to n8n again')}</button></>
          )}
        </p>
      )}

      <div className={styles.infoBox} style={{ marginTop: '0.8rem' }}>
        {t('Backups: StarkLLM keeps the last {keep} versions of each workflow from before a change, deletion or restore, in its data folder. Restore one here or ask the assistant in the chat. A deleted workflow comes back as a new workflow, switched off.', { keep: (state && state.keep) || 20 })}
        <div style={{ marginTop: 6 }}>
          <button type="button" className="btn-secondary" onClick={() => bridge.openBackups()}><FolderOpen size={14} /> {t('Open the backup folder')}</button>
          {' '}<span style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>{t('{count} backups', { count: (state && state.backups) || 0 })}</span>
        </div>
        {saved && saved.workflows && saved.workflows.length > 0 && (
          <ul style={{ listStyle: 'none', padding: 0, margin: '0.6rem 0 0', display: 'grid', gap: 4 }} aria-label={t('Backups by workflow')}>
            {saved.workflows.map((w) => (
              <li key={w.workflowId}>
                <button type="button" className="btn-secondary" aria-expanded={open === w.workflowId} onClick={() => setOpen(open === w.workflowId ? '' : w.workflowId)}
                  style={{ width: '100%', textAlign: 'start', justifyContent: 'flex-start' }}>
                  <span dir="auto"><strong>{w.name || w.workflowId}</strong></span>
                  {' '}<span style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
                    {t('{count} backups', { count: w.backups.length })} · {when(w.backups[0] && w.backups[0].time)}
                    {w.inN8n === false && <> · {t('deleted in n8n')}</>}
                  </span>
                </button>
                {open === w.workflowId && (
                  <ul style={{ listStyle: 'none', paddingInlineStart: '1rem', margin: '0.3rem 0', display: 'grid', gap: 4 }}>
                    {w.backups.map((b) => (
                      <li key={b.id} style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: '0.85rem' }}>
                        <span>{when(b.time)}</span>
                        <span style={{ color: 'var(--text-secondary)' }}>{actionText(b.action)}</span>
                        <button type="button" className="btn-secondary" onClick={() => setAsking({ backup: b, workflow: w })}
                          disabled={!saved.connected || Boolean(restoring)} title={saved.connected ? '' : t('Connect to n8n first.')}>
                          <RotateCcw size={13} /> {restoring === b.id ? t('Restoring…') : t('Restore')}
                        </button>
                        {restored && restored.id === b.id && (
                          <div role="status"
                            style={{ flexBasis: '100%', whiteSpace: 'pre-wrap', color: restored.ok ? 'var(--success, #10b981)' : 'var(--danger)' }}>
                            {restored.ok ? t('Restored and read back from n8n.') : t('Not restored, or not verified. The call log in Settings › Tools has the details.')}
                            {restored.ok && restored.workflowId && <>{' '}<span dir="ltr" style={{ color: 'var(--text-secondary)' }}>{t('Workflow id: {id}', { id: restored.workflowId })}</span></>}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        )}
        {saved && !saved.connected && saved.workflows && saved.workflows.length > 0 && (
          <div style={{ color: 'var(--text-secondary)', fontSize: '0.82rem', marginTop: 4 }}>{t('Connect to n8n first.')}</div>
        )}
      </div>

      {asking && (
        <ConfirmDialog
          title={t('Restore this backup?')}
          message={asking.workflow.inN8n === false
            ? t('“{name}” is deleted in n8n. StarkLLM creates it again from the backup of {time} as a new workflow. It stays switched off until you switch it on.', { name: asking.workflow.name || asking.workflow.workflowId, time: when(asking.backup.time) })
            : t('“{name}” in n8n goes back to the backup of {time}. StarkLLM saves the current version as a backup first.', { name: asking.workflow.name || asking.workflow.workflowId, time: when(asking.backup.time) })}
          confirmLabel={t('Restore')}
          danger={false}
          onConfirm={restore}
          onCancel={() => setAsking(null)}
        />
      )}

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

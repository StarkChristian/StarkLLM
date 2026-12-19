import React, { useState, useEffect, useRef } from 'react';
import { User, Shield, Cpu, Database, Palette, Save, CheckCircle, Archive, FileText, Info, Terminal, BrainCircuit, ShieldCheck, Lock, Smartphone, Plug, LayoutGrid, ArrowLeft } from 'lucide-react';
import styles from './Settings.module.css';
import BackupRestoreSettings from './BackupRestoreSettings';
import OcrSettings from './OcrSettings';
import WatchedFolders from './WatchedFolders';
import RerankerSettings from './RerankerSettings';
import LetterProfileSettings from './LetterProfileSettings';
import MailImportSettings from './MailImportSettings';
import ProtectionSettings from './ProtectionSettings';
import EncryptedBackupSettings from './EncryptedBackupSettings';
import AutomaticBackupSettings from './AutomaticBackupSettings';
import { UPLOAD_EXTENSIONS } from '../utils/uploadTypes';
import OtherAppsPanel from './OtherAppsPanel';
import PrivacyPanel from './PrivacyPanel';
import McpServers from './McpServers';
import N8nPanel from './N8nPanel';
import ConnectionsPanel from './ConnectionsPanel';
import { hasConnections } from '../utils/connections';
import PhoneSettings, { hasPhoneLink } from './PhoneSettings';
import { engineText } from '../utils/engineTexts';
import { useUpdateCheck, UpdateLines } from './UpdateCheck';
import SettingsLook from './SettingsLook';
import SettingsShortcuts from './SettingsShortcuts';
import SettingsAnswers from './SettingsAnswers';
import { InstructionsPanel, WorkspaceInstructionsPanel } from './SettingsInstructions';
import { currentCloudHost } from '../utils/cloud';
import { t } from '../i18n';
import { SettingsList, SettingsPick, Results, Row, Rows } from './SettingsNav';
import { pagesHere, placeOf, shownPanel, up, searchItems } from '../utils/settingsPages';
import { searchSettings } from '../utils/settingsSearch';
import { settingsHere } from '../utils/settingsRegister';
import { SETTING_TEXT } from '../utils/settingsTexts';
import { jumpToSetting } from '../utils/settingsJump';
import { webTaskBridge } from '../utils/webTask';

// the pages of the list (utils/settingsPages.js), with one line under the title
const PAGES = [
  { id: 'overview', label: t('Overview'), title: t('Settings'), desc: t('Choose a page, or search for a setting.'), icon: LayoutGrid },
  { id: 'look', label: t('Look and language'), desc: t('How StarkLLM looks and which language it speaks'), icon: Palette },
  { id: 'answers', label: t('Answers and AI model'), desc: t('Which AI answers, and how'), icon: BrainCircuit },
  { id: 'documents', label: t('Documents and letters'), desc: t('What StarkLLM reads and where letters come from'), icon: FileText },
  { id: 'privacy', label: t('Privacy and permissions'), desc: t('What may leave this PC, what StarkLLM may do, and what it did'), icon: ShieldCheck },
  { id: 'safety', label: t('Protection and backup'), desc: t('How your data is locked and kept safe'), icon: Lock },
  { id: 'apps', label: t('Apps and tools'), desc: t('Other programs that work with StarkLLM'), icon: Plug },
  { id: 'phone', label: t('Phone'), desc: t('Use StarkLLM on this PC from your phone'), icon: Smartphone },
  { id: 'account', label: t('Account'), desc: t('Your user name and your password'), icon: User },
  { id: 'about', label: t('Updates and about'), desc: t('Version, updates, licence and contact'), icon: Info },
];

// the panels a page opens one step below it
const SECTIONS = [
  { id: 'shortcuts', label: t('Keyboard Shortcuts'), desc: t('All shortcuts at a glance') },
  { id: 'instructions', label: t('About you and how to answer'), desc: t('What StarkLLM should know about you, and the tone you like') },
  { id: 'workspace-prompt', label: t('Instructions for this workspace'), desc: t('Only for the workspace you are in') },
  { id: 'ocr', label: t('Reading photos and scans'), desc: t('Which languages StarkLLM can read on paper') },
  { id: 'kb', label: t('Knowledge Base'), desc: t('Which files StarkLLM can read') },
  { id: 'watch', label: t('Letters from a folder'), desc: t('For example the folder your scanner saves to') },
  { id: 'mail', label: t('Letters from e-mail'), desc: t('Takes the attachments of the e-mails you choose') },
  { id: 'letters', label: t('Your details for letters'), desc: t('Your name and address, as the sender of reply letters') },
  { id: 'rag', label: t('Document search'), desc: t('How passages are found in your documents') },
  { id: 'privacy', label: t('Privacy & network') },
  { id: 'protection', label: t('Protection'), desc: t('Locks your documents and chats on this PC') },
  { id: 'system', label: t('Backup & Restore'), desc: t('Make, test and restore a backup') },
  { id: 'connections', label: t('Connections'), desc: t('Programs StarkLLM may use, for example your files') },
  { id: 'mcp', label: t('Local Tools'), desc: t('Your own n8n, and tools of the AI on this PC') },
  { id: 'dev-api', label: t('Other apps'), desc: t('Programs that may use StarkLLM, for example VS Code') },
  { id: 'phone', label: t('Phone') },
  { id: 'account', label: t('Account') },
  { id: 'about', label: t('About StarkLLM') },
];
// pages that draw their settings themselves; the others show their panels as rows
const DRAWN = ['look', 'answers'];
const NAMES = Object.fromEntries([...SECTIONS, ...PAGES].map((x) => [x.id, x.label]));

function Toggle({ checked, onChange, label, hint }) {
  return (
    <div className={styles.toggleRow}>
      <div className={styles.toggleText}>
        <span className={styles.toggleLabel}>{label}</span>
        {hint && <span className={styles.toggleHint}>{hint}</span>}
      </div>
      <button
        className={`${styles.toggle} ${checked ? styles.toggleOn : ''}`}
        onClick={() => onChange(!checked)}
        role="switch"
        aria-checked={checked}
        aria-label={typeof label === 'string' ? label : undefined}
      >
        <span className={styles.toggleThumb} />
      </button>
    </div>
  );
}

export default function Settings({ token, onSession, username, activeWorkspace, currentModel, onModel, section, onShown, onLeave, onNavigate }) {
  // The About page showed a fixed "v1.0.0-beta"; the engine reports its real version.
  const [appVersion, setAppVersion] = useState('');
  const [exampleKey, setExampleKey] = useState(false);
  // Only in the desktop app (preload.js): starts the same update check as the tray menu.
  const desktop = typeof window !== 'undefined' ? window.starkllmDesktop : undefined;
  // the update line: checking, waiting for the update window, downloading, or why it failed (UpdateCheck.jsx)
  const { update, updateWorking, checkForUpdates } = useUpdateCheck(desktop);
  useEffect(() => {
    fetch('/api/v1/version')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d && d.version) { setAppVersion(d.version); setExampleKey(d.own_key === false); } })
      .catch(() => {});
  }, []);
  // Account
  const [newPassword, setNewPassword] = useState('');
  const [currentPw, setCurrentPw] = useState('');
  const [hasPassword, setHasPassword] = useState(true);   // the "local" account has none until one is chosen here
  const [confirmPw, setConfirmPw] = useState('');
  const [pwMsg, setPwMsg] = useState(null);
  const [pwLoading, setPwLoading] = useState(false);

  // Backup and restore are for the administrator of this StarkLLM only (the engine refuses everyone else).
  // null while unknown, so the controls do not flash up for an account that may not use them.
  const [isAdmin, setIsAdmin] = useState(null);

  useEffect(() => {
    fetch('/api/v1/auth/me', { headers: { Authorization: `Bearer ${token}` } })
      .then(res => res.json())
      .then(data => {
        setIsAdmin(data.is_admin !== false);
        setHasPassword(data.has_password !== false);
      })
      .catch(err => { setIsAdmin(true); console.error('Failed to load user profile', err); });
  }, [token]);

  // RAG
  const [hybridSearch, setHybridSearch] = useState(
    localStorage.getItem('rag_hybrid_search') !== 'false'
  );
  const [queryRewriting, setQueryRewriting] = useState(
    localStorage.getItem('rag_query_rewriting') !== 'false'
  );
  const [contextCompression, setContextCompression] = useState(
    localStorage.getItem('rag_context_compression') !== 'false'
  );
  const [ragSaved, setRagSaved] = useState(false);

  // MCP Host
  const [mcpEnabled, setMcpEnabled] = useState(true);
  const [mcpTools, setMcpTools] = useState({
    list_workspace_files: true,
    search_local_kb: true,
    fetch_cited_chunk: true
  });
  const [mcpServers, setMcpServers] = useState([]);

  useEffect(() => {
    fetch('/api/v1/mcp/config', { headers: { Authorization: `Bearer ${token}` } })
      .then(res => res.json())
      .then(data => {
        if (data.config) {
          if (typeof data.config.enabled === 'boolean') setMcpEnabled(data.config.enabled);
          if (data.config.tools) setMcpTools(data.config.tools);
          if (data.config.servers) setMcpServers(data.config.servers);
        }
      })
      .catch(err => console.error('Failed to load MCP config:', err));
  }, [token]);

  const saveMcpSettings = async (override) => {
    const payload = {
      enabled: override && override.enabled !== undefined ? override.enabled : mcpEnabled,
      tools: override && override.tools !== undefined ? override.tools : mcpTools,
      servers: mcpServers
    };
    try {
      await fetch('/api/v1/mcp/config', {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify(payload)
      });
    } catch (err) {
      console.error('Failed to save MCP config:', err);
    }
  };

  // The local user of the desktop app has no account to manage (no password, nothing to sign out of)
  const isLocal = username === 'local';
  // the phone link exists only in the desktop app
  const sections = SECTIONS.filter((s) => !(isLocal && s.id === 'account') && !(s.id === 'phone' && !hasPhoneLink()) && !(s.id === 'connections' && !hasConnections()));
  const pages = pagesHere(sections.map((s) => s.id));

  // Where one is: a page, or a panel one step below it (utils/settingsPages.js). Asked for from elsewhere (section, or
  // the one-time page of sessionStorage: the reply letter of the inbox opens "Your details for letters"), it opens there.
  const [place, setPlace] = useState(() => {
    let wanted = section;
    try {
      wanted = wanted || sessionStorage.getItem('starkllm_settings_section');
      sessionStorage.removeItem('starkllm_settings_section');
    } catch { /* private mode */ }
    return placeOf(pages, wanted || 'overview');
  });
  useEffect(() => { if (section) setPlace(placeOf(pages, section)); }, [section]); // eslint-disable-line react-hooks/exhaustive-deps
  const shown = shownPanel(pages, place);
  const page = PAGES.find((p) => p.id === place.page);
  // the page on screen (null: the overview), for the help of the top bar's "?" and F1
  const helpId = shown || (place.page === 'overview' ? null : place.page);
  useEffect(() => { if (onShown) onShown(helpId); }, [helpId, onShown]);

  // The back key (Alt+Left, the mouse back button) goes one step up, like Esc. For that there is one step in the
  // history as long as one is below the overview; it is taken back when Settings is left another way.
  const content = useRef(null);
  const [focus, setFocus] = useState(null);   // what gets the keyboard after a step: a row of a page, or the way back
  const pushed = useRef(false);
  const here = useRef(place);
  here.current = place;
  const push = () => { try { window.history.pushState({ starkllmSettings: true }, ''); pushed.current = true; } catch { /* no history */ } };
  const goUp = () => {
    const to = up(here.current);
    if (!to) return;
    setPlace(to);
    setFocus(here.current.panel ? `panel-${here.current.panel}` : `page-${here.current.page}`);
    if (to.page !== 'overview') push();
  };
  const back = () => { if (pushed.current) window.history.back(); else goUp(); };   // popstate goes up
  const goUpRef = useRef(goUp);
  goUpRef.current = goUp;
  useEffect(() => {
    const onPop = () => { if (pushed.current) { pushed.current = false; goUpRef.current(); } };
    window.addEventListener('popstate', onPop);
    return () => {
      window.removeEventListener('popstate', onPop);
      if (pushed.current) { pushed.current = false; try { window.history.back(); } catch { /* no history */ } }
    };
  }, []);
  useEffect(() => {
    if (!focus) return;
    (document.getElementById(focus) || document.getElementById('settings-back'))?.focus();
    setFocus(null);
  }, [focus]);

  const [query, setQuery] = useState('');
  // the setting to show on the page that opens (the notice about an online AI in the chat leads to the provider); { id } is
  // new each time: the same one can be chosen twice
  const [target, setTarget] = useState(() => (section === 'model' && currentCloudHost() ? { id: 'provider' } : null));
  const open = (id, how) => {
    const to = placeOf(pages, id);
    if (!pushed.current && to.page !== 'overview') push();
    setPlace(to);
    setQuery('');
    setTarget(null);
    if (how === 'row') setFocus(to.panel ? 'settings-back' : 'settings-title');
    if (onNavigate) onNavigate();
  };
  const items = searchItems(pages, NAMES, settingsHere({
    desktop: Boolean(desktop), web: Boolean(webTaskBridge()), connections: hasConnections(), phone: hasPhoneLink(), admin: isAdmin !== false,
  }), SETTING_TEXT);
  const hits = searchSettings(items, query);
  const openHit = (hit) => { open(hit.open, 'row'); if (hit.setting) { setFocus(null); setTarget({ id: hit.setting }); } };
  const search = { value: query, onChange: setQuery, onEnter: () => hits && hits[0] && openHit(hits[0]) };
  useEffect(() => (target ? jumpToSetting(() => content.current, target.id, SETTING_TEXT[target.id][0]) : undefined), [target]);
  // a page starts at its top
  const scroller = useRef(null);
  useEffect(() => { if (scroller.current) scroller.current.scrollTop = 0; }, [place.page, place.panel]);

  // Esc goes one step up, unless a field, a menu or a dialog uses it
  const onPageKey = (e) => {
    if (e.key !== 'Escape' || e.defaultPrevented || !up(place)) return;
    const el = e.target;
    if (el.closest && el.closest('input, textarea, select, [contenteditable="true"], [role="dialog"], [role="menu"], [role="listbox"]')) return;
    e.preventDefault();
    back();
  };
  const listed = pages.map((p) => ({ ...p, ...PAGES.find((x) => x.id === p.id) }));
  const panelsOf = (id) => pages.find((p) => p.id === id).panels.map((x) => SECTIONS.find((s) => s.id === x));

  const getHeaders = (extra = {}) => ({
    Authorization: `Bearer ${token}`,
    'Content-Type': 'application/json',
    ...extra
  });

  const handleChangePassword = async (e) => {
    e.preventDefault();
    if (newPassword !== confirmPw) {
      setPwMsg({ type: 'error', text: t('Passwords do not match.') });
      return;
    }
    if (newPassword.length < 6) {
      setPwMsg({ type: 'error', text: t('Password must be at least 6 characters.') });
      return;
    }
    setPwLoading(true);
    setPwMsg(null);
    try {
      const res = await fetch('/api/v1/auth/change-password', {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ new_password: newPassword, current_password: currentPw })
      });
      if (res.ok) {
        // the sessions of before have ended (other windows sign in again); this window gets a new one
        const data = await res.json().catch(() => ({}));
        if (data.access_token && onSession) onSession(data.access_token);
        setHasPassword(true);
        setCurrentPw('');
        setPwMsg({ type: 'success', text: t('Password changed successfully!') });
        setNewPassword('');
        setConfirmPw('');
      } else {
        const err = await res.json().catch(() => ({}));
        setPwMsg({ type: 'error', text: err.detail === 'The current password is not correct.'
          ? t('The current password is not correct.') : (engineText(err.detail) || t('Failed to change password.')) });
      }
    } catch {
      setPwMsg({ type: 'error', text: t('Network error. Please try again.') });
    }
    setPwLoading(false);
  };

  const saveRag = () => {
    localStorage.setItem('rag_hybrid_search', hybridSearch);
    localStorage.setItem('rag_query_rewriting', queryRewriting);
    localStorage.setItem('rag_context_compression', contextCompression);
    setRagSaved(true);
    setTimeout(() => setRagSaved(false), 2000);
  };

  return (
    <div className={styles.page} onKeyDown={onPageKey} ref={scroller}>
      <SettingsList pages={listed} current={hits ? '' : place.page} onOpen={open} onLeave={onLeave} search={search} />
      <div className={styles.inner}>
        <SettingsPick pages={listed} current={place.page} onOpen={open} search={search} />
        {place.panel && !hits ? (
          <h1 className={styles.crumb}>
            <button type="button" id="settings-back" onClick={back}><ArrowLeft size={17} aria-hidden="true" />{page.label}</button>
          </h1>
        ) : (
          <div className={styles.pageHeader}>
            <h1 className={styles.pageTitle} id="settings-title" tabIndex={-1}>{hits ? t('Results for “{query}”', { query: query.trim() }) : page.title || page.label}</h1>
            {!hits && <p className={styles.pageSubtitle}>{page.desc}</p>}
          </div>
        )}
        {hits && <Results hits={hits} query={query} pages={listed} onOpen={openHit} />}
        {!hits && place.page === 'overview' && (
          <Rows>{listed.slice(1).map((p) => <Row key={p.id} id={`page-${p.id}`} label={p.label} hint={p.desc} icon={p.icon} onOpen={() => open(p.id, 'row')} />)}</Rows>
        )}
        {!hits && !shown && place.page !== 'overview' && !DRAWN.includes(place.page) && (
          <Rows>{panelsOf(place.page).map((s) => <Row key={s.id} id={`panel-${s.id}`} label={s.label} hint={s.desc} onOpen={() => open(s.id, 'row')} />)}</Rows>
        )}

        {/* ── the panels (hidden, not closed, while the search shows its results: what was typed there stays) ── */}
        <div className={styles.content} ref={content} hidden={Boolean(hits)}>

          {/* ───── Account ───── */}
          {shown === 'account' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <User size={18} />
                <h2>{t('Account Settings')}</h2>
              </div>
              {exampleKey && (
                <div className={`${styles.msg} ${styles.msgError}`} role="alert">
                  {t('This StarkLLM runs with the published example key (SECRET_KEY). Set a key of your own before you keep personal documents in it.')}
                </div>
              )}

              <div className={styles.formGroup}>
                <label className={styles.label}>{t('Username')}</label>
                <div className={styles.staticField}>{username ? <bdi>{username}</bdi> : '—'}</div>
                <p className={styles.hint}>{t('Your username cannot be changed after registration.')}</p>
              </div>

              <div className={styles.divider} />

              <form onSubmit={handleChangePassword} className={styles.form}>
                <div className={styles.panelSubheader}>
                  <Shield size={15} />
                  {t('Change Password')}
                </div>

                {hasPassword && (
                  <div className={styles.formGroup}>
                    <label className={styles.label} htmlFor="set-field-0">{t('Current Password')}</label>
                    <input id="set-field-0"
                      type="password"
                      className="input-field"
                      placeholder={t('Enter your current password')}
                      value={currentPw}
                      onChange={e => setCurrentPw(e.target.value)}
                      autoComplete="current-password"
                      required
                    />
                  </div>
                )}

                <div className={styles.formGroup}>
                  <label className={styles.label} htmlFor="set-field-1">{t('New Password')}</label>
                  <input id="set-field-1"
                    type="password"
                    className="input-field"
                    placeholder={t('Enter new password')}
                    value={newPassword}
                    onChange={e => setNewPassword(e.target.value)}
                    minLength={6}
                    required
                  />
                </div>

                <div className={styles.formGroup}>
                  <label className={styles.label} htmlFor="set-field-2">{t('Confirm Password')}</label>
                  <input id="set-field-2"
                    type="password"
                    className="input-field"
                    placeholder={t('Re-enter new password')}
                    value={confirmPw}
                    onChange={e => setConfirmPw(e.target.value)}
                    required
                  />
                </div>

                {pwMsg && (
                  <div className={`${styles.msg} ${pwMsg.type === 'success' ? styles.msgSuccess : styles.msgError}`}>
                    {pwMsg.text}
                  </div>
                )}

                <button type="submit" className="btn-primary" disabled={pwLoading} style={{ marginTop: 4 }}>
                  {pwLoading ? t('Saving…') : <><Save size={14} /> {t('Change Password')}</>}
                </button>
              </form>
            </div>
          )}

          {/* ───── RAG ───── */}
          {shown === 'rag' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Cpu size={18} />
                <h2>{t('Document search')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('Configure how StarkLLM processes and retrieves documents. These settings affect retrieval quality and performance.')}
              </p>

              <div className={styles.toggleGroup}>
                <Toggle
                  checked={hybridSearch}
                  onChange={setHybridSearch}
                  label={t('Hybrid Search (Vector + TF-IDF)')}
                  hint={t('Combines vector similarity and keyword relevance using Reciprocal Rank Fusion.')}
                />
                <Toggle
                  checked={queryRewriting}
                  onChange={setQueryRewriting}
                  label={t('Query Rewriting')}
                  hint={t('Generates expanded query variants using the LLM to improve recall.')}
                />
                <Toggle
                  checked={contextCompression}
                  onChange={setContextCompression}
                  label={t('Context Compression')}
                  hint={t('Removes duplicate sentences across retrieved chunks before sending to the LLM.')}
                />
              </div>

              <button className="btn-primary" onClick={saveRag}>
                {ragSaved ? <><CheckCircle size={14} /> {t('Saved!')}</> : <><Save size={14} /> {t('Save')}</>}
              </button>

              <div className={styles.infoBox}>
                <strong>{t('Note:')}</strong> {t('These settings are stored on this PC.')}
              </div>

              <RerankerSettings token={token} />
            </div>
          )}

          {/* ───── KB ───── */}
          {shown === 'kb' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Database size={18} />
                <h2>{t('Knowledge Base Settings')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('StarkLLM reads every document you add by itself. You do not have to start anything.')}
              </p>

              <div className={styles.formGroup}>
                <label className={styles.label}>{t('Supported File Types')}</label>
                <div className={styles.tagList}>
                  {UPLOAD_EXTENSIONS.map(ext => (
                    <span key={ext} className="badge badge-accent">{ext.toUpperCase()}</span>
                  ))}
                </div>
                <p className={styles.hint}>{t('Only the formats listed above can be indexed in the Knowledge Base.')}</p>
              </div>
            </div>
          )}

          {/* ───── Connections (desktop app only; docs/connections.md) ───── */}
          {shown === 'connections' && <ConnectionsPanel />}

          {/* ───── MCP Host ───── */}
          {shown === 'mcp' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Terminal size={18} />
                <h2>{t('Local MCP Host (Model Context Protocol)')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('StarkLLM acts as a local, read-only MCP host for the model. All tool calls require explicit manual confirmation in the UI before execution, with arguments visible and editable.')}
              </p>

              <div className={styles.toggleGroup}>
                <Toggle
                  checked={mcpEnabled}
                  onChange={(val) => {
                    setMcpEnabled(val);
                    saveMcpSettings({ enabled: val });
                  }}
                  label={t('Enable Local MCP Host')}
                  hint={t('Allow the model to request local read-only tool calls (Workspace file listing, KB search, chunk inspection).')}
                />
              </div>

              <div className={styles.divider} />

              <h3 className={styles.h3} style={{ marginTop: '1.2rem', marginBottom: '0.6rem' }}>{t('Active Read-Only Tools')}</h3>
              <div className={styles.toggleGroup}>
                <Toggle
                  checked={mcpTools.list_workspace_files !== false}
                  onChange={(val) => {
                    const updated = { ...mcpTools, list_workspace_files: val };
                    setMcpTools(updated);
                    saveMcpSettings({ tools: updated });
                  }}
                  label={t('list_workspace_files')}
                  hint={t('Lists files and document metadata in the user\'s active workspace.')}
                />
                <Toggle
                  checked={mcpTools.search_local_kb !== false}
                  onChange={(val) => {
                    const updated = { ...mcpTools, search_local_kb: val };
                    setMcpTools(updated);
                    saveMcpSettings({ tools: updated });
                  }}
                  label={t('search_local_kb')}
                  hint={t('Performs hybrid retrieval against the local Knowledge Base and returns passage locators.')}
                />
                <Toggle
                  checked={mcpTools.fetch_cited_chunk !== false}
                  onChange={(val) => {
                    const updated = { ...mcpTools, fetch_cited_chunk: val };
                    setMcpTools(updated);
                    saveMcpSettings({ tools: updated });
                  }}
                  label={t('fetch_cited_chunk')}
                  hint={t('Fetches the exact text chunk for a cited document locator.')}
                />
              </div>

              <div className={styles.divider} />

              <div className={styles.formGroup}>
                <label className={styles.label}>{t('Configured Servers (Local Only)')}</label>
                <div className={styles.serverBox}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong>{t('StarkLLM Builtin (In-Process)')}</strong>
                    <span className="badge badge-success" style={{ fontSize: '0.75rem' }}>{t('CONNECTED (READ-ONLY)')}</span>
                  </div>
                  <p style={{ color: 'var(--text-secondary)', margin: '0.4rem 0 0', fontSize: '0.82rem' }}>
                    {t('Type: in-process • Zero network egress • Localhost only')}
                  </p>
                </div>
              </div>

              <div className={styles.infoBox} style={{ marginTop: '1.2rem' }}>
                <strong>{t('Zero-Cloud Guarantee:')}</strong> {t('Tool execution runs 100% on your local machine. No external MCP registry is contacted, and every tool call requires manual user confirmation before running.')}
              </div>
              <McpServers />
              <N8nPanel />
            </div>
          )}

          {/* ───── Local API Server (OpenAI-Compatible) ───── */}
          {shown === 'dev-api' && <OtherAppsPanel token={token} />}

          {/* ───── Privacy: fully offline switch and the list of connections ───── */}
          {shown === 'privacy' && <PrivacyPanel token={token} />}

          {shown === 'phone' && <PhoneSettings />}

          {/* ───── Look and language, Answers and AI model ───── */}
          {place.page === 'look' && !shown && <SettingsLook onOpen={(id) => open(id, 'row')} />}
          {shown === 'shortcuts' && <SettingsShortcuts />}
          {place.page === 'answers' && !shown && <SettingsAnswers token={token} currentModel={currentModel} onModel={onModel} activeWorkspace={activeWorkspace} onOpen={(id) => open(id, 'row')} />}
          {shown === 'instructions' && <InstructionsPanel token={token} />}
          {shown === 'workspace-prompt' && <WorkspaceInstructionsPanel token={token} activeWorkspace={activeWorkspace} />}

          {shown === 'ocr' && <OcrSettings token={token} />}{/* reading photos and scans */}
          {/* ───── Watched folders for letters ───── */}
          {shown === 'watch' && <WatchedFolders token={token} />}
          {/* ───── Your details for reply letters ───── */}
          {shown === 'letters' && <LetterProfileSettings token={token} />}
          {shown === 'mail' && <MailImportSettings token={token} />}

          {/* ───── System ───── */}
          {shown === 'protection' && <ProtectionSettings token={token} />}

          {shown === 'system' && isAdmin === false && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Archive size={18} />
                <h2>{t('Backup & Restore')}</h2>
              </div>
              <p className={styles.panelDesc}>{t('Only the administrator of this StarkLLM can make or restore backups.')}</p>
            </div>
          )}
          {shown === 'system' && isAdmin && (
            <>
              <EncryptedBackupSettings token={token} />
              <AutomaticBackupSettings />
              <BackupRestoreSettings token={token} />
            </>
          )}

          {/* ───── About ───── */}
          {shown === 'about' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Info size={18} />
                <h2>{t('About StarkLLM')}</h2>
              </div>
              
              <div className={styles.aboutCard}>
                <div className={styles.aboutHeader} data-setting="version">
                  <h4>StarkLLM</h4>
                  <span className={styles.aboutVersion}>{appVersion ? t('Version {version}', { version: appVersion }) : t('Version unknown')}</span>
                  {desktop && (
                    <button type="button" className="btn-primary" style={{ marginInlineStart: 'auto', alignSelf: 'center' }} onClick={checkForUpdates} disabled={updateWorking}>
                      {update.phase === 'downloading'
                        ? t('Downloading update: {percent} %', { percent: update.percent })
                        : update.phase === 'checking' ? t('Checking...') : t('Check for updates')}
                    </button>
                  )}
                </div>
                <UpdateLines update={update} onRetry={checkForUpdates} className={styles.aboutText} />

                <p className={styles.aboutText}>
                  {t('StarkLLM is')} <strong>{t('free')}</strong> {t('and')} <strong>{t('open source')}</strong> {t('under the')} <strong>{t('Apache License 2.0')}</strong>. 
                  {' '}{t('It is built local-first: your data stays on your PC.')}
                </p>

                <p className={styles.aboutText}>
                  {t('Because the code is open, you can check what the app sends over the network. It connects to the internet only for what you turn on or ask for yourself: downloads (the engine, AI models, speech and OCR files), an online AI model, web search, imports from the web (web pages, YouTube, GitHub), the live prices widget and, if you agree, the update check. Only an online AI model receives your questions and passages from your documents; web search receives your question. Settings > Privacy and permissions lists every connection.')}
                </p>

                <div className={styles.aboutGrid}>
                  <div className={styles.aboutGridItem}>
                    <span className={styles.aboutLabel}>{t('Created by')}</span>
                    <span className={styles.aboutValue}>{t('Christian Stark')}</span>
                  </div>
                  <div className={styles.aboutGridItem} data-setting="contact">
                    <span className={styles.aboutLabel}>{t('Contact Email')}</span>
                    <span className={styles.aboutValue}>
                      <a href="mailto:info@starkllm.com">{t('info@starkllm.com')}</a>
                    </span>
                  </div>
                  <div className={styles.aboutGridItem}>
                    <span className={styles.aboutLabel}>{t('Official Website')}</span>
                    <span className={styles.aboutValue}>
                      <a href="https://starkllm.com" target="_blank" rel="noreferrer">https://starkllm.com</a>
                    </span>
                  </div>
                  <div className={styles.aboutGridItem}>
                    <span className={styles.aboutLabel}>{t('Location')}</span>
                    <span className={styles.aboutValue}>{t('Maxstr. 14')}<br/><span className={styles.aboutMuted}>{t('52070 Aachen')}</span></span>
                  </div>
                </div>

                <div className={styles.aboutLegal}>
                  <strong>{t('No Warranty / No Liability:')}</strong>{' '}
                  {t('This software is provided "as is", without warranty of any kind, express or implied. In no event shall the authors be liable for any claim, damages or other liability.')}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

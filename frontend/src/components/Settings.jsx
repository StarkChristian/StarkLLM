import React, { useState, useEffect, useRef } from 'react';
import { User, Shield, Cpu, Database, Palette, Save, CheckCircle, Archive, FileText, Info, Terminal, BrainCircuit, Globe, Keyboard, ShieldCheck, Lock, Smartphone, Plug, LayoutGrid, ArrowLeft } from 'lucide-react';
import styles from './Settings.module.css';
import BackupRestoreSettings from './BackupRestoreSettings';
import OcrSettings from './OcrSettings';
import ChatSettings from './ChatSettings';
import WatchedFolders from './WatchedFolders';
import RerankerSettings from './RerankerSettings';
import LetterProfileSettings from './LetterProfileSettings';
import MailImportSettings from './MailImportSettings';
import { useLucyVisible } from './Lucy';
import { setHidden as setLucyHidden } from '../utils/lucy';
import ProtectionSettings from './ProtectionSettings';
import EncryptedBackupSettings from './EncryptedBackupSettings';
import AutomaticBackupSettings from './AutomaticBackupSettings';
import { keyName } from '../utils/shortcuts';
import { AVAILABLE_THEMES, applyTheme, getCurrentTheme, themeText } from '../utils/themes';
import { schemeOf } from '../utils/themeIds';
import { UPLOAD_EXTENSIONS } from '../utils/uploadTypes';
import OtherAppsPanel from './OtherAppsPanel';
import PrivacyPanel from './PrivacyPanel';
import McpServers from './McpServers';
import N8nPanel from './N8nPanel';
import ModelFitBadge from './ModelFitBadge';
import { fitLabel, recommendationSentence, hardwareSummary } from '../utils/modelFitText';
import ConnectionsPanel from './ConnectionsPanel';
import { hasConnections } from '../utils/connections';
import PhoneSettings, { hasPhoneLink } from './PhoneSettings';
import { engineText } from '../utils/engineTexts';
import { useUpdateCheck, UpdateLines } from './UpdateCheck';
import { t, language, setLanguage, calendar, setCalendar, calendarExample } from '../i18n';
import { languageName, CALENDARS } from '../i18n/locales';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { cloudHostFor } from '../utils/cloud';
import { SettingsList, SettingsPick, Results, Row, Rows } from './SettingsNav';
import { pagesHere, placeOf, shownPanel, up, searchItems } from '../utils/settingsPages';
import { searchSettings } from '../utils/settingsSearch';
import { settingsHere } from '../utils/settingsRegister';
import { SETTING_TEXT } from '../utils/settingsTexts';
import { jumpToSetting } from '../utils/settingsJump';
import { webTaskBridge } from '../utils/webTask';
import { installedChoice } from '../utils/modelChoice';
import { isolate } from '../utils/bidi';

const CALENDAR_NAMES = {
  auto: t('Automatic, by language'),
  gregory: t('Gregorian'),
  persian: t('Solar Hijri (Iran, Afghanistan)'),
  'islamic-umalqura': t('Islamic (Hijri)'),
};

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
  { id: 'ui', label: t('Appearance'), desc: t('Colour theme, font size and Lucy') },
  { id: 'language', label: t('Language & Locale'), desc: t('The language of StarkLLM and the calendar') },
  { id: 'shortcuts', label: t('Keyboard Shortcuts'), desc: t('All shortcuts at a glance') },
  { id: 'model', label: t('Model Settings'), desc: t('Which AI model answers, and where it runs') },
  { id: 'instructions', label: t('Custom Instructions'), desc: t('What StarkLLM should know about you, and the tone you like') },
  { id: 'workspace-prompt', label: t('Instructions for this workspace'), desc: t('Only for the workspace you are in') },
  { id: 'chat', label: t('Chat'), desc: t('How long chats are kept in mind') },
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

// Embedding models only turn text into numbers for the search; they cannot answer, so the chat model list leaves them out
// (image models like llava stay: they can chat).
const isEmbeddingModel = (m) => /embed/i.test(m);

const FONT_SIZES = [['small', t('Small')], ['medium', t('Medium')], ['large', t('Large')]];

export default function Settings({ token, onSession, username, activeWorkspace, currentModel, section, onShown, onLeave, onNavigate }) {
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

  // Custom Instructions
  const [profileContext, setProfileContext] = useState('');
  const [customInstructions, setCustomInstructions] = useState('');
  const [instructionsSaved, setInstructionsSaved] = useState(false);
  const [instructionsLoading, setInstructionsLoading] = useState(false);
  // Backup and restore are for the administrator of this StarkLLM only (the engine refuses everyone else).
  // null while unknown, so the controls do not flash up for an account that may not use them.
  const [isAdmin, setIsAdmin] = useState(null);

  useEffect(() => {
    fetch('/api/v1/auth/me', { headers: { Authorization: `Bearer ${token}` } })
      .then(res => res.json())
      .then(data => {
        setIsAdmin(data.is_admin !== false);
        setHasPassword(data.has_password !== false);
        if (data.profile_context) setProfileContext(data.profile_context);
        if (data.custom_instructions) setCustomInstructions(data.custom_instructions);
        
        if (data.default_model) setModelName(data.default_model);
        if (data.temperature !== null) setTemperature(data.temperature);
        if (data.top_p !== null) setTopP(data.top_p);
        if (data.max_tokens !== null) setMaxTokens(data.max_tokens);
      })
      .catch(err => { setIsAdmin(true); console.error('Failed to load user profile', err); });
  }, [token]);

  const saveInstructions = async () => {
    setInstructionsLoading(true);
    try {
      const res = await fetch('/api/v1/auth/instructions', {
        method: 'PUT',
        headers: getHeaders(),
        body: JSON.stringify({
          profile_context: profileContext,
          custom_instructions: customInstructions,
        })
      });
      if (res.ok) {
        setInstructionsSaved(true);
        setTimeout(() => setInstructionsSaved(false), 2000);
      }
    } catch (err) {
      console.error('Failed to save instructions', err);
    }
    setInstructionsLoading(false);
  };

  // Model & Generation
  const [availableModels, setAvailableModels] = useState([]);
  const [modelName, setModelName] = useState('');
  const [temperature, setTemperature] = useState(0.7);
  const [topP, setTopP] = useState(0.9);
  const [maxTokens, setMaxTokens] = useState('');
  const [modelSaved, setModelSaved] = useState(false);
  const [modelLoading, setModelLoading] = useState(false);
  const [modelFits, setModelFits] = useState({});
  const [pcInfo, setPcInfo] = useState(null);
  const [bestChat, setBestChat] = useState(null); // the best installed chat model for this PC
  const [missingModel, setMissingModel] = useState(''); // the chosen model, when it is not installed

  // Multi-Provider & Cloud API
  const [provider, setProvider] = useState(localStorage.getItem('llm_provider') || 'ollama');
  const [baseUrl, setBaseUrl] = useState(localStorage.getItem('llm_base_url') || '');
  const [apiKey, setApiKey] = useState(localStorage.getItem('llm_api_key') || '');
  const [customModel, setCustomModel] = useState(localStorage.getItem('llm_custom_model') || '');

  useEffect(() => {
    fetch('/api/v1/chat/models', { headers: getHeaders() })
      .then(res => res.json())
      .then(data => {
        if (data.models) {
          setAvailableModels(data.models);
          // The model the chat uses, not simply the first one: that was llava, an image model (2.0.11),
          // and Save would have switched the chat to it.
          setModelName(prev => prev || currentModel);
        }
      })
      .catch(err => console.error('Failed to load models', err));
    // the model picker: whether each installed model fits this PC, and the model recommended for it
    fetch('/api/v1/chat/models/detailed', { headers: getHeaders() })
      .then(res => (res.ok ? res.json() : null))
      .then(data => {
        setBestChat(data?.best_chat || null);
        if (data?.models) setModelFits(Object.fromEntries(data.models.filter(m => m?.name && m.fit).map(m => [m.name, m.fit])));
      })
      .catch(() => {});
    fetch('/api/v1/chat/models/hardware', { headers: getHeaders() })
      .then(res => (res.ok ? res.json() : null))
      .then(data => { if (data) setPcInfo(data); })
      .catch(() => {});
  }, []);

  // a saved model that is not installed (any more): the best installed one is shown, with a note
  useEffect(() => {
    if (provider !== 'ollama' || !modelName) return;
    const choice = installedChoice(modelName, availableModels, availableModels.includes(currentModel) ? currentModel : bestChat);
    if (choice.replaced) setMissingModel(modelName);
    if (choice.model !== modelName) setModelName(choice.model);
  }, [provider, modelName, availableModels, bestChat, currentModel]);

  const saveModelSettings = async () => {
    setModelLoading(true);
    try {
      localStorage.setItem('llm_provider', provider);
      localStorage.setItem('llm_base_url', baseUrl);
      localStorage.setItem('llm_api_key', apiKey);
      localStorage.setItem('llm_custom_model', customModel);

      const res = await fetch('/api/v1/auth/generation-settings', {
        method: 'PUT',
        headers: getHeaders(),
        body: JSON.stringify({
          default_model: provider === 'openai_compatible' ? (customModel || modelName || null) : (modelName || null),
          temperature: parseFloat(temperature),
          top_p: parseFloat(topP),
          max_tokens: maxTokens ? parseInt(maxTokens, 10) : null
        })
      });
      if (res.ok) {
        setModelSaved(true);
        setTimeout(() => setModelSaved(false), 2000);
      }
    } catch (err) {
      console.error('Failed to save generation settings', err);
    }
    setModelLoading(false);
  };

  const resetModelSettings = () => {
    setTemperature(0.7);
    setTopP(0.9);
    setMaxTokens('');
    if (availableModels.length > 0) {
      setModelName(installedChoice(currentModel, availableModels, bestChat).model);
    }
  };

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
  const [mcpLoading, setMcpLoading] = useState(false);
  const [mcpSaved, setMcpSaved] = useState(false);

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
    setMcpLoading(true);
    const payload = {
      enabled: override && override.enabled !== undefined ? override.enabled : mcpEnabled,
      tools: override && override.tools !== undefined ? override.tools : mcpTools,
      servers: mcpServers
    };
    try {
      const res = await fetch('/api/v1/mcp/config', {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        setMcpSaved(true);
        setTimeout(() => setMcpSaved(false), 2000);
      }
    } catch (err) {
      console.error('Failed to save MCP config:', err);
    }
    setMcpLoading(false);
  };

  // UI
  const [fontSize, setFontSize] = useState(localStorage.getItem('ui_font_size') || 'medium');
  const [theme, setTheme] = useState(() => getCurrentTheme());
  const [uiSaved, setUiSaved] = useState(false);
  const lucyOn = useLucyVisible();

  // Workspace AI Persona
  const [wsSystemPrompt, setWsSystemPrompt] = useState('');
  const [wsPromptSaved, setWsPromptSaved] = useState(false);
  const [wsPromptLoading, setWsPromptLoading] = useState(false);

  useEffect(() => {
    if (!activeWorkspace) return;
    fetch(`/api/v1/workspaces/${activeWorkspace.id}/system-prompt`, {
      headers: { Authorization: `Bearer ${token}` }
    })
      .then(r => r.json())
      .then(d => setWsSystemPrompt(d.system_prompt || ''))
      .catch(() => {});
  }, [token, activeWorkspace]);

  // text: what is saved. "Clear" hands over the empty text itself: the state of this render still holds the old one.
  const saveWsSystemPrompt = async (text) => {
    if (!activeWorkspace) return;
    setWsPromptLoading(true);
    try {
      const res = await fetch(`/api/v1/workspaces/${activeWorkspace.id}/system-prompt`, {
        method: 'PUT',
        headers: getHeaders(),
        body: JSON.stringify({ system_prompt: text })
      });
      if (res.ok) {
        setWsPromptSaved(true);
        setTimeout(() => setWsPromptSaved(false), 2000);
      }
    } catch (e) { console.error(e); }
    setWsPromptLoading(false);
  };

  // Apply saved theme on mount
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.setAttribute('data-scheme', schemeOf(theme));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleThemeChange = (newTheme) => {
    setTheme(newTheme);
    applyTheme(newTheme);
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
  const [target, setTarget] = useState(null);   // the setting to show on the page that opens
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
  const openHit = (hit) => { open(hit.open, 'row'); if (hit.setting) { setFocus(null); setTarget(hit.setting); } };
  const search = { value: query, onChange: setQuery, onEnter: () => hits && hits[0] && openHit(hits[0]) };
  useEffect(() => (target ? jumpToSetting(() => content.current, target, SETTING_TEXT[target][0]) : undefined), [target]);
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

  const saveUi = () => {
    localStorage.setItem('ui_font_size', fontSize);
    localStorage.setItem('ui_theme', theme);
    document.documentElement.style.fontSize =
      fontSize === 'small' ? '14px' : fontSize === 'large' ? '18px' : '16px';
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.setAttribute('data-scheme', schemeOf(theme));
    setUiSaved(true);
    setTimeout(() => setUiSaved(false), 2000);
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
        {!hits && !shown && place.page !== 'overview' && (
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

          {/* ───── Custom Instructions ───── */}
          {shown === 'instructions' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <FileText size={18} />
                <h2>{t('Custom Instructions')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('Personalize how StarkLLM interacts with you globally. These settings shape the AI\'s default behavior and persona.')}
              </p>

              <div className={styles.formGroup}>
                <label className={styles.label} htmlFor="set-field-3">{t('Profile Context')}</label>
                <textarea id="set-field-3"
                  className="input-field"
                  placeholder={t('What would you like StarkLLM to know about you to provide better responses? (e.g. I work as a frontend developer, I live in Berlin...)')}
                  rows={4}
                  value={profileContext}
                  onChange={e => setProfileContext(e.target.value)}
                  style={{ resize: 'vertical' }}
                />
              </div>

              <div className={styles.formGroup}>
                <label className={styles.label} htmlFor="set-field-4">{t('Custom Instructions')}</label>
                <textarea id="set-field-4"
                  className="input-field"
                  placeholder={t('How would you like StarkLLM to respond? (e.g. Always be concise, use bullet points, adopt a formal tone...)')}
                  rows={4}
                  value={customInstructions}
                  onChange={e => setCustomInstructions(e.target.value)}
                  style={{ resize: 'vertical' }}
                />
              </div>

              <button 
                className="btn-primary" 
                onClick={saveInstructions} 
                disabled={instructionsLoading}
                style={{ marginTop: 12 }}
              >
                {instructionsLoading ? t('Saving…') : instructionsSaved ? <><CheckCircle size={14} /> {t('Saved!')}</> : <><Save size={14} /> {t('Save Instructions')}</>}
              </button>
            </div>
          )}

          {/* ───── Workspace AI Persona ───── */}
          {shown === 'workspace-prompt' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <BrainCircuit size={18} />
                <h2>{t('Instructions for this workspace')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {(() => {
                  // the workspace name is shown in bold where the translation puts {name}
                  const [before, after = ''] = t('Instructions for the workspace {name}: they replace StarkLLM\'s default instructions in this workspace only, for example for a coding assistant, a legal analyst or a language tutor.').split('{name}');
                  return <>{before}<strong>{activeWorkspace?.name || t('active workspace')}</strong>{after}</>;
                })()}
              </p>

              {!activeWorkspace ? (
                <div className={styles.msg}>
                  {t('No active workspace selected. Switch to a workspace to configure its AI persona.')}
                </div>
              ) : (
                <>
                  <div className={styles.formGroup}>
                    <label className={styles.label} htmlFor="set-field-5">{t('Workspace System Prompt')}</label>
                    <textarea id="set-field-5"
                      className="input-field"
                      placeholder={t('Example:') + '\n' + t('You are a senior Python software engineer specializing in data pipelines and ML systems. Always provide production-ready code with error handling. Prefer asyncio for I/O-bound tasks. When reviewing code, highlight security issues first.')}
                      rows={10}
                      value={wsSystemPrompt}
                      onChange={e => setWsSystemPrompt(e.target.value)}
                      style={{ resize: 'vertical', fontFamily: 'monospace', fontSize: '0.85rem' }}
                    />
                    <p className={styles.hint}>
                      {t('Leave empty to use the default StarkLLM personality. Changes apply to all new messages in this workspace.')}
                    </p>
                  </div>

                  <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginTop: 12 }}>
                    <button
                      className="btn-primary"
                      onClick={() => saveWsSystemPrompt(wsSystemPrompt)}
                      disabled={wsPromptLoading}
                    >
                      {wsPromptLoading ? t('Saving…') : wsPromptSaved ? <><CheckCircle size={14} /> {t('Saved!')}</> : <><Save size={14} /> {t('Save Instructions')}</>}
                    </button>
                    {wsSystemPrompt && (
                      <button
                        className="btn-secondary"
                        onClick={() => { setWsSystemPrompt(''); saveWsSystemPrompt(''); }}
                        style={{ opacity: 0.7 }}
                      >
                        {t('Clear')}
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          )}

          {/* ───── Model & Generation ───── */}
          {shown === 'model' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Cpu size={18} />
                <h2>{t('Model & Generation')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('Fine-tune the language model\'s output generation parameters.')}
              </p>

              <div className={styles.formGroup}>
                <label className={styles.label}>{t('AI Inference Provider')}</label>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 4 }}>
                  <button 
                    type="button"
                    onClick={() => setProvider('ollama')}
                    style={{
                      padding: '12px 14px',
                      borderRadius: 8,
                      border: provider === 'ollama' ? '1px solid var(--accent)' : '1px solid var(--border-color)',
                      background: provider === 'ollama' ? 'var(--bg-active)' : 'transparent',
                      color: provider === 'ollama' ? 'var(--text-primary)' : 'var(--text-secondary)',
                      cursor: 'pointer',
                      textAlign: 'start'
                    }}
                  >
                    <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 2 }}>{t('🏠 Local Ollama')}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{t('100% Private & Offline')}</div>
                  </button>

                  <button 
                    type="button"
                    onClick={() => setProvider('openai_compatible')}
                    style={{
                      padding: '12px 14px',
                      borderRadius: 8,
                      border: provider === 'openai_compatible' ? '1px solid var(--accent)' : '1px solid var(--border-color)',
                      background: provider === 'openai_compatible' ? 'var(--bg-active)' : 'transparent',
                      color: provider === 'openai_compatible' ? 'var(--text-primary)' : 'var(--text-secondary)',
                      cursor: 'pointer',
                      textAlign: 'start'
                    }}
                  >
                    <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 2 }}>{t('🌐 Custom / Cloud API')}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{t('DeepSeek, OpenRouter, Groq, LM Studio')}</div>
                  </button>
                </div>
              </div>

              {provider === 'openai_compatible' && (
                <div style={{
                  background: 'rgba(255, 255, 255, 0.025)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  borderRadius: 8,
                  padding: 16,
                  marginBottom: 16,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 12
                }}>
                  <div>
                    <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600, display: 'block', marginBottom: 6 }}>{t('Quick Presets')}</label>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <button 
                        type="button" 
                        className="badge badge-accent" 
                        style={{ cursor: 'pointer', padding: '5px 10px' }}
                        onClick={() => {
                          setBaseUrl('https://api.deepseek.com/v1');
                          setCustomModel('deepseek-chat');
                        }}
                      >
                        {t('DeepSeek (V3)')}
                      </button>
                      <button 
                        type="button" 
                        className="badge badge-accent" 
                        style={{ cursor: 'pointer', padding: '5px 10px' }}
                        onClick={() => {
                          setBaseUrl('https://api.deepseek.com/v1');
                          setCustomModel('deepseek-reasoner');
                        }}
                      >
                        {t('DeepSeek R1 (Reasoning)')}
                      </button>
                      <button 
                        type="button" 
                        className="badge badge-accent" 
                        style={{ cursor: 'pointer', padding: '5px 10px' }}
                        onClick={() => {
                          setBaseUrl('https://openrouter.ai/api/v1');
                          setCustomModel('anthropic/claude-3.5-sonnet');
                        }}
                      >
                        {t('OpenRouter (Claude 3.5)')}
                      </button>
                      <button 
                        type="button" 
                        className="badge badge-accent" 
                        style={{ cursor: 'pointer', padding: '5px 10px' }}
                        onClick={() => {
                          setBaseUrl('https://api.groq.com/openai/v1');
                          setCustomModel('llama-3.3-70b-versatile');
                        }}
                      >
                        {t('Groq Cloud (Fast)')}
                      </button>
                      <button 
                        type="button" 
                        className="badge badge-accent" 
                        style={{ cursor: 'pointer', padding: '5px 10px' }}
                        onClick={() => {
                          setBaseUrl('http://localhost:1234/v1');
                          setCustomModel('local-model');
                        }}
                      >
                        {t('LM Studio (Local)')}
                      </button>
                    </div>
                  </div>

                  <div className={styles.formGroup} style={{ marginBottom: 0 }}>
                    <label className={styles.label} htmlFor="set-field-6">{t('Base URL')}</label>
                    <input id="set-field-6" 
                      type="text" 
                      className="input-field" 
                      placeholder={t('e.g. https://api.deepseek.com/v1')}
                      value={baseUrl}
                      onChange={e => setBaseUrl(e.target.value)}
                    />
                    {cloudHostFor('openai_compatible', baseUrl) && (
                      <div style={{ fontSize: '0.78rem', color: 'var(--warning)', marginTop: 6 }}>
                        {t('Not local: your questions and the document passages found for them are sent to {host}. The chat shows this while it is active.', { host: cloudHostFor('openai_compatible', baseUrl) })}
                      </div>
                    )}
                  </div>

                  <div className={styles.formGroup} style={{ marginBottom: 0 }}>
                    <label className={styles.label} htmlFor="set-field-7">{t('API Key')}</label>
                    <input id="set-field-7" 
                      type="password" 
                      className="input-field" 
                      placeholder={t('sk-...')}
                      value={apiKey}
                      onChange={e => setApiKey(e.target.value)}
                    />
                  </div>

                  <div className={styles.formGroup} style={{ marginBottom: 0 }}>
                    <label className={styles.label} htmlFor="set-field-8">{t('Model ID')}</label>
                    <input id="set-field-8" 
                      type="text" 
                      className="input-field" 
                      placeholder={t('e.g. deepseek-chat, gpt-4o, claude-3-5-sonnet')}
                      value={customModel}
                      onChange={e => setCustomModel(e.target.value)}
                    />
                  </div>

                  <div style={{ fontSize: '0.75rem', color: '#f59e0b', background: 'rgba(245, 158, 11, 0.08)', padding: '6px 10px', borderRadius: 6, border: '1px solid rgba(245, 158, 11, 0.2)' }}>
                    🔒 <strong>{t('Privacy Note:')}</strong> {t('When using external cloud APIs, chat messages are transmitted to the external provider\'s servers.')}
                  </div>
                </div>
              )}

              {provider === 'ollama' && (
                <div className={styles.formGroup}>
                  <label className={styles.label} htmlFor="set-field-9">{t('Local Ollama Model')}</label>
                  <select id="set-field-9" 
                    className="input-field" 
                    value={modelName} 
                    onChange={(e) => setModelName(e.target.value)}
                  >
                    <option value="">{t('Default Backend Model')}</option>
                    {availableModels.filter(m => !isEmbeddingModel(m) || m === modelName).map(m => (
                      <option key={m} value={m}>{modelFits[m] ? `${m} · ${fitLabel(modelFits[m])}` : m}</option>
                    ))}
                  </select>
                  <p className={styles.hint}>{t('Choose the active local AI model to use for chat.')}</p>
                  {missingModel && modelName === bestChat && (
                    <p className={styles.hint} role="status">{t('The AI model {wanted} is not installed. {model} is used instead, the best installed model for this PC.', { wanted: isolate(missingModel), model: isolate(modelName) })}</p>
                  )}
                  {modelName && <ModelFitBadge fit={modelFits[modelName]} />}
                  {pcInfo?.recommendation?.text?.name && (
                    <p className={styles.hint}>
                      {recommendationSentence(pcInfo.recommendation, pcInfo.hardware, { name: modelName, fit: modelFits[modelName] })}{' '}
                      {t('This PC: {hardware}', { hardware: hardwareSummary(pcInfo.hardware) })}
                    </p>
                  )}
                </div>
              )}

              <div className={styles.divider} />

              <div className={styles.formGroup} data-setting="temperature">
                <label className={styles.label} htmlFor="set-field-10">
                  {t('Temperature ({value})', { value: temperature })}
                </label>
                <input id="set-field-10" 
                  type="range" 
                  min="0.0" 
                  max="1.5" 
                  step="0.1" 
                  value={temperature}
                  onChange={(e) => setTemperature(parseFloat(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--accent-color)' }}
                />
                <p className={styles.hint}>{t('Higher values make output more creative. Lower values make it more deterministic.')}</p>
              </div>

              <div className={styles.formGroup} data-setting="top-p">
                <label className={styles.label} htmlFor="set-field-11">
                  {t('Top P ({value})', { value: topP })}
                </label>
                <input id="set-field-11" 
                  type="range" 
                  min="0.0" 
                  max="1.0" 
                  step="0.05" 
                  value={topP}
                  onChange={(e) => setTopP(parseFloat(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--accent-color)' }}
                />
                <p className={styles.hint}>{t('Controls diversity via nucleus sampling.')}</p>
              </div>

              <div className={styles.formGroup}>
                <label className={styles.label} htmlFor="set-field-12">{t('Max Tokens')}</label>
                <input id="set-field-12" 
                  type="number" 
                  className="input-field" 
                  placeholder={t('e.g. 1024 (leave empty for model default)')}
                  value={maxTokens}
                  onChange={(e) => setMaxTokens(e.target.value)}
                />
                <p className={styles.hint}>{t('Maximum length of the generated response.')}</p>
              </div>

              <div style={{ display: 'flex', gap: '8px', marginTop: 12 }}>
                <button className="btn-primary" onClick={saveModelSettings} disabled={modelLoading}>
                  {modelLoading ? t('Saving…') : modelSaved ? <><CheckCircle size={14} /> {t('Saved!')}</> : <><Save size={14} /> {t('Save Settings')}</>}
                </button>
                <button className="btn-secondary" onClick={resetModelSettings} disabled={modelLoading}>
                  {t('Reset to Defaults')}
                </button>
              </div>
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

          {/* ───── UI ───── */}
          {shown === 'ui' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Palette size={18} />
                <h2>{t('Appearance')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('Customize the visual experience of StarkLLM.')}
              </p>

              <div className={styles.formGroup}>
                <label className={styles.label}>{t('Font Size')}</label>
                <div className={styles.segmentedControl}>
                  {FONT_SIZES.map(([size, label]) => (
                    <button
                      key={size}
                      className={`${styles.segment} ${fontSize === size ? styles.segmentActive : ''}`}
                      onClick={() => setFontSize(size)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div className={styles.formGroup}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '8px' }}>
                  <label className={styles.label} style={{ margin: 0 }}>{t('Color Theme & Palette')}</label>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    {t('{count} themes available', { count: AVAILABLE_THEMES.length })}
                  </span>
                </div>
                <div className={styles.themeGrid}>
                  {AVAILABLE_THEMES.map(th => {
                    const isSelected = theme === th.id;
                    const text = themeText(th.id);
                    return (
                      <div
                        key={th.id}
                        className={`${styles.themeCard} ${isSelected ? styles.themeCardActive : ''}`}
                        onClick={() => handleThemeChange(th.id)}
                        role="button"
                        tabIndex={0}
                      >
                        {/* Visual Preview Banner */}
                        <div
                          className={styles.themePreviewBanner}
                          data-theme={th.pattern ? th.id : undefined}
                          style={th.pattern ? {
                            // the theme's own pattern: its CSS variables apply to this element
                            backgroundColor: th.bg,
                            backgroundImage: 'var(--bg-pattern)',
                            backgroundSize: 'var(--bg-pattern-size)',
                            borderInlineStart: `4px solid ${th.accent}`
                          } : {
                            background: th.card,
                            borderInlineStart: `4px solid ${th.accent}`
                          }}
                        >
                          <div className={styles.themeDotGroup}>
                            <span className={styles.themeDot} style={{ background: th.bg }} title={t('Background')} />
                            <span className={styles.themeDot} style={{ background: th.card }} title={t('Surface')} />
                            <span className={styles.themeDot} style={{ background: th.accent, boxShadow: `0 0 8px ${th.accent}` }} title={t('Accent')} />
                          </div>
                          <div
                            style={{
                              width: '28px',
                              height: '14px',
                              borderRadius: '4px',
                              background: th.gradient,
                              opacity: 0.95
                            }}
                          />
                        </div>

                        {/* Text info */}
                        <div className={styles.themeCardBody}>
                          <div className={styles.themeTitleRow}>
                            <span className={styles.themeName}>{text.name}</span>
                            <span className={styles.themeBadge}>{text.badge}</span>
                          </div>
                          <p className={styles.themeDesc}>{text.desc}</p>
                        </div>

                        {isSelected && <CheckCircle size={18} className={styles.themeCheck} />}
                      </div>
                    );
                  })}
                </div>
              </div>

              <Toggle
                checked={lucyOn}
                onChange={(on) => setLucyHidden(!on)}
                label={t('Show Lucy, the helper robot')}
                hint={t('Lucy explains the first steps and shows up on empty pages. She never covers buttons and never appears in error messages.')}
              />

              <button className="btn-primary" onClick={saveUi}>
                {uiSaved ? <><CheckCircle size={14} /> {t('Applied!')}</> : <><Save size={14} /> {t('Apply Settings')}</>}
              </button>
            </div>
          )}

          {/* ───── Language & Locale ───── */}
          {shown === 'language' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Globe size={24} className={styles.panelIcon} />
                <h2>{t('Language & Locale')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('Without a choice here, StarkLLM uses the language of Windows. The page reloads when you change it.')}
              </p>

              <div className={styles.languageGrid} data-setting="language">
                {SUPPORTED_LANGUAGES.map(lang => {
                  const isActive = lang.code === language();
                  const nameHere = languageName(lang.code, language());
                  return (
                    <div
                      key={lang.code}
                      className={`${styles.languageCard} ${isActive ? styles.languageCardActive : ''}`}
                      onClick={() => setLanguage(lang.code)}
                    >
                      <div className={styles.languageHeaderRow}>
                        <div className={styles.languageTitleGroup}>
                          <span className={styles.languageFlag}>{lang.code.toUpperCase()}</span>
                          <div className={styles.languageNames}>
                            <span className={styles.languageNative}>{lang.nativeName}</span>
                            {nameHere !== lang.nativeName && <span className={styles.languageEnglish}>{nameHere}</span>}
                          </div>
                        </div>
                        {isActive ? (
                          <span className={styles.languageBadgeActive}>{t('Active')}</span>
                        ) : (
                          <span className={styles.languageBadgeRoadmap}>{t('Select')}</span>
                        )}
                      </div>

                    </div>
                  );
                })}
              </div>

              <h3 id="calendar-title" className={styles.calendarTitle}>{t('Calendar')}</h3>
              <p className={styles.panelDesc}>
                {t('The calendar of the dates StarkLLM writes. Your language and your documents stay as they are. The page reloads when you change it.')}
              </p>
              <div className={styles.languageGrid} role="group" aria-labelledby="calendar-title">
                {CALENDARS.map((choice) => {
                  const active = choice === calendar();
                  return (
                    <button
                      key={choice}
                      type="button"
                      aria-pressed={active}
                      className={`${styles.languageCard} ${styles.calendarCard} ${active ? styles.languageCardActive : ''}`}
                      onClick={() => setCalendar(choice)}
                    >
                      <span className={styles.languageNative}>{CALENDAR_NAMES[choice]}</span>
                      <span className={styles.languageEnglish}>{calendarExample(choice)}</span>
                    </button>
                  );
                })}
              </div>

              <div className={styles.languageRoadmapNotice}>
                <strong>{t('Answers')}</strong>
                <span>
                  {t('The AI answers in the language of your question, whatever the interface language.')}
                </span>
              </div>
            </div>
          )}

          {shown === 'ocr' && <OcrSettings token={token} />}{/* reading photos and scans */}
          {shown === 'chat' && <ChatSettings token={token} currentModel={currentModel} />}
          {/* ───── Watched folders for letters ───── */}
          {shown === 'watch' && <WatchedFolders token={token} />}
          {/* ───── Your details for reply letters ───── */}
          {shown === 'letters' && <LetterProfileSettings token={token} />}
          {shown === 'mail' && <MailImportSettings token={token} />}

          {/* ───── Keyboard Shortcuts ───── */}
          {shown === 'shortcuts' && (
            <div className={styles.panel}>
              <div className={styles.panelHeader}>
                <Keyboard size={18} />
                <h2>{t('Keyboard Shortcuts')}</h2>
              </div>
              <p className={styles.panelDesc}>
                {t('Quick reference for all keyboard shortcuts available in StarkLLM.')}
              </p>

              {[
                {
                  category: t('Navigation & Search'),
                  shortcuts: [
                    { keys: [keyName('Ctrl'), 'K'], desc: t('Open Global Search / Command Palette') },
                    { keys: ['Esc'], desc: t('Close modal, dialog, or dropdown') },
                    { keys: ['F1'], desc: t('Help centre') },
                  ]
                },
                {
                  category: t('Chat'),
                  shortcuts: [
                    { keys: ['Enter'], desc: t('Send message') },
                    { keys: ['Shift', 'Enter'], desc: t('Insert new line in message') },
                    { keys: [keyName('Ctrl'), 'Z'], desc: t('Undo text in input field') },
                  ]
                },
                {
                  category: t('Message Actions'),
                  shortcuts: [
                    { keys: [t('Copy button')], desc: t('Copy message content to clipboard') },
                    { keys: [t('Edit button ✏️')], desc: t('Edit a user message (re-runs from that point)') },
                    { keys: [t('Regenerate button ↺')], desc: t('Regenerate the last AI response') },
                  ]
                },
                {
                  category: t('Input Bar'),
                  shortcuts: [
                    { keys: [t('Paperclip 📎')], desc: t('Attach a file') },
                    { keys: [t('Microphone 🎙️')], desc: t('Start / stop voice input') },
                    { keys: [t('Templates button 📝')], desc: t('Open Prompt Templates library') },
                    { keys: [t('Knowledge base button 🗃️')], desc: t('Toggle Knowledge Base retrieval') },
                    { keys: [t('Web search button 🌐')], desc: t('Toggle Web Search') },
                  ]
                },
              ].map(group => (
                <div key={group.category} style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <div className={styles.panelSubheader} style={{ marginTop: '8px' }}>
                    {group.category}
                  </div>
                  <div style={{
                    background: 'var(--bg-tertiary)',
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-md)',
                    overflow: 'hidden'
                  }}>
                    {group.shortcuts.map((s, si) => (
                      <div key={si} style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '10px 16px',
                        borderBottom: si < group.shortcuts.length - 1 ? '1px solid var(--border-subtle)' : 'none',
                        gap: '16px'
                      }}>
                        <span style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>{s.desc}</span>
                        <div style={{ display: 'flex', gap: '4px', flexShrink: 0 }}>
                          {s.keys.map((k, ki) => (
                            <React.Fragment key={ki}>
                              {ki > 0 && <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem', alignSelf: 'center' }}>+</span>}
                              <kbd style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                padding: '2px 8px',
                                background: 'var(--bg-primary)',
                                border: '1px solid var(--border-color)',
                                borderBottom: '2px solid var(--border-color)',
                                borderRadius: '6px',
                                fontSize: '0.78rem',
                                fontFamily: 'ui-monospace, monospace',
                                color: 'var(--text-primary)',
                                fontWeight: 500,
                                whiteSpace: 'nowrap'
                              }}>{k}</kbd>
                            </React.Fragment>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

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

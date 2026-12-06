import { endSession } from './utils/endSession';
import React, { useState, useEffect, useRef } from 'react';
import { withInterruptedNotes } from './utils/interrupted';
import { chatToOpen, lastPlace, savePlace, workspaceToOpen } from './utils/lastPlace';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import SideQuestion from './components/SideQuestion';
import InputBar from './components/InputBar';
import LoginSignup from './components/LoginSignup';
import KnowledgeBase from './components/KnowledgeBase';
import Dashboard from './components/Dashboard';
import Inbox from './components/Inbox';
import DocumentBank from './components/DocumentBank';
import DocbankOffer from './components/DocbankOffer';
import { isBankFile } from './utils/docbank';
import Settings from './components/Settings';
import ErrorBoundary from './components/ErrorBoundary';
import DialogBox from './components/DialogBox';
import DocumentManager from './components/DocumentManager';
import MemoryManager from './components/MemoryManager';
import { parseMemoryHeader, memorySources } from './utils/memory';
import GlobalSearch from './components/GlobalSearch';
import SummaryModal from './components/SummaryModal';
import WorkspaceKBModal from './components/WorkspaceKBModal';
import HouseholdModal from './components/HouseholdModal';
import HealthBanner from './components/HealthBanner';
import OfflineBanner from './components/OfflineBanner';
import { PrivacyBar, usePrivacyLevel } from './components/PrivacySwitch';
import { installClipboardGuard } from './utils/privacyLevel';
import WebTaskBanner from './components/WebTaskBanner';
import WebTaskModelHint from './components/WebTaskModelHint';
import OnboardingWizard from './components/OnboardingWizard';
import ModelHubModal from './components/ModelHubModal';
import StudioModal from './components/StudioModal';
import { useToast } from './components/Toast';
import { useChatFolders } from './hooks/useChatFolders';
import { useChatSummary } from './hooks/useChatSummary';
import { exportChat } from './utils/chatExport';
import { webTaskEndText, webTaskFactLines, modelNoToolsText, smallModelQuestion } from './utils/webTaskText';
import { exportItems, exportTitle, saveAsWord, saveAsPdf } from './utils/exportDocs';
import { readableSource } from './utils/sources';
import { UI_LOCALE, list } from './utils/locale';
import { mcpBridge } from './utils/mcpBridge';
import { connectionsBridge } from './utils/connections';
import { currentCloudHost } from './utils/cloud';
import { isUploadable, isRecording } from './utils/uploadTypes';
import { serverDate } from './utils/time';
import { isolate } from './utils/bidi';
import { t, language, calendar } from './i18n';
import { indexingError } from './utils/indexingError';
import { engineText } from './utils/engineTexts';
import { deleteProblem } from './utils/deleteAnswer';
import { initialWebTask, reduceWebTask, replying as webTaskReplying, replied as webTaskReplied, webTaskBridge, previousWebTask, WEB_TASK_TAG, selfContainedTask, withLiveTask, isUntitledChat, chatTitleOf, chatRoute, toggledWebTask, busyHere, WEB_TASK_STOP_GRACE_MS, isEventOf, isTerminalTask, createNewChat } from './utils/webTask';
import KnotSpinner from './components/KnotSpinner';
import BrandLogo from './components/BrandLogo';

const NO_ANSWER_TEXT = '*[The model returned no answer. Try again, raise the token limit, or choose another model.]*';

export default function App() {
  const toast = useToast();
  const [token, setToken] = useState(localStorage.getItem('token'));
  const [username, setUsername] = useState(localStorage.getItem('username') || '');
  const [onboardingDone, setOnboardingDone] = useState(localStorage.getItem('starkllm_onboarding_done') === 'true');
  const [workspaces, setWorkspaces] = useState([]);
  const [activeWorkspace, setActiveWorkspace] = useState(null);
  const [messages, setMessages] = useState([
    { role: 'assistant', content: t('Hello! I am StarkLLM, your private AI assistant. How can I help you today?') }
  ]);

  // Multi-chat state
  const [chats, setChats] = useState([]);
  const [activeChatId, setActiveChatId] = useState(null);
  useEffect(() => { activeChatIdRef.current = activeChatId; }, [activeChatId]);
  const [chatSearchQuery, setChatSearchQuery] = useState('');
  const chatSearchQueryRef = useRef(chatSearchQuery);
  useEffect(() => {
    chatSearchQueryRef.current = chatSearchQuery;
  }, [chatSearchQuery]);

  // Workspace documents state
  const [workspaceDocs, setWorkspaceDocs] = useState([]);

  const [wsLoading, setWsLoading] = useState(false);
  const [wsError, setWsError] = useState(null);
  const [activeView, setActiveView] = useState('dashboard');
  // The document bank: the question after an upload (only when the engine is sure of the kind), the document the
  // user said yes for, and how many documents end soon (the number at the bank in the side bar).
  const [bankOffer, setBankOffer] = useState(null);
  const [bankDraft, setBankDraft] = useState(null);
  const [bankDue, setBankDue] = useState(0);
  const bankAskRef = useRef(new Map());
  // a .mcpb bundle opened with StarkLLM (desktop app): Settings › Connections shows it and asks first
  const [settingsKey, setSettingsKey] = useState(0);
  useEffect(() => {
    const b = connectionsBridge();
    if (!b) return undefined;
    const show = () => { setSettingsSection('connections'); setSettingsKey((k) => k + 1); setActiveView('settings'); };
    b.hasPendingBundle().then((r) => { if (r && r.pending) show(); }).catch(() => {});
    return b.onOpenBundle(show);
  }, []);
  // number of new letters in the inbox, shown next to "Inbox" in the sidebar
  const [inboxCount, setInboxCount] = useState(0);
  const [showHousehold, setShowHousehold] = useState(false);
  const [householdInvites, setHouseholdInvites] = useState(0);   // invitations to a shared workspace
  useEffect(() => {
    if (!token) return undefined;
    const loadCount = async () => {
      try {
        const res = await fetch('/api/v1/dashboard/inbox/count', { headers: { Authorization: `Bearer ${token}` } });
        if (res.ok) setInboxCount((await res.json()).new_count || 0);
      } catch (_) { /* the number stays as it was */ }
    };
    loadCount();
    const timer = setInterval(loadCount, 30000);
    return () => clearInterval(timer);
  }, [token]);
  // the settings page to open (a notice's "Details" opens Settings > Letters from a folder)
  const [settingsSection, setSettingsSection] = useState(null);
  useEffect(() => { if (activeView !== 'settings') setSettingsSection(null); }, [activeView]);
  // letters imported from a watched folder (Settings > Letters from a folder): a short notice, once per import
  useEffect(() => {
    if (!token) return undefined;
    const check = async () => {
      try {
        const res = await fetch('/api/v1/watch-folders/notices', { method: 'POST', headers: { Authorization: `Bearer ${token}` } });
        if (!res.ok) return;
        const { imported = [], failed = [] } = await res.json();
        for (const n of imported) {
          toast.success(n.count === 1
            ? t('1 letter imported from {folder}', { folder: n.folder })
            : t('{count} letters imported from {folder}', { count: n.count, folder: n.folder }),
          8000, { label: t('Open inbox'), onClick: () => setActiveView('inbox') });
        }
        for (const n of failed) {
          toast.error(n.count === 1
            ? t('1 file from {folder} could not be imported.', { folder: n.folder })
            : t('{count} files from {folder} could not be imported.', { count: n.count, folder: n.folder }),
          10000, { label: t('Details'), onClick: () => { setActiveView('settings'); setSettingsSection('watch'); } });
        }
        if (imported.length) setInboxCount((c) => c + imported.reduce((sum, n) => sum + n.count, 0));
      } catch (_) { /* tried again shortly */ }
    };
    check();
    const timer = setInterval(check, 15000);
    return () => clearInterval(timer);
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  const [useKb, setUseKb] = useState(false);
  const [useWebSearch, setUseWebSearch] = useState(false);
  // a second local model that answers the same question, to compare (docs/roadmap-2026-12.md, R4); '' is off
  const [compareModel, setCompareModel] = useState('');
  // the picker of the second model is open ("Second model…"); a mode of the chat like the others (§54)
  const [comparePicking, setComparePicking] = useState(false);
  // ...and it closes when the user goes to another chat
  useEffect(() => { setComparePicking(false); }, [activeChatId]);
  // Web tasks (docs/web-tasks.md): only in the desktop app, which has the browser window
  const [useWebTask, setUseWebTask] = useState(false);
  // the terminal of tasks: a project folder the user chose in the folder dialog of the desktop app
  // the folder is kept per workspace; the terminal is on only while the user turned it on (not after a restart)
  const [terminalFolder, setTerminalFolderState] = useState(null);
  const [useTerminal, setUseTerminal] = useState(false);
  const terminalFolderKey = (wsId) => `webtask_folder_${wsId || 0}`;
  const terminalWsRef = useRef(0);
  const setTerminalFolder = (f) => {
    setTerminalFolderState(f);
    if (!f) setUseTerminal(false);
    try { const k = terminalFolderKey(terminalWsRef.current); if (f) localStorage.setItem(k, JSON.stringify(f)); else localStorage.removeItem(k); } catch (e) { /* private window */ }
  };
  const webTaskRunningRef = useRef(false);
  const liveWebTaskRef = useRef(null); // the running web task: { id, chatId, user, card }
  // the running task for the stop button: { chatId } or null (busy only in the task's own chat, 2.7.0 rc1 §50)
  const [webTaskBusy, setWebTaskBusy] = useState(null);
  // the desktop app runs a web task this page does not know (it said "busy"): the bar above the chat can stop it
  const [strayWebTask, setStrayWebTask] = useState(false);
  const webTaskStopRef = useRef(null); // ends the chat's wait for the running task soon (after "Stop" or a closed window)
  const activeChatIdRef = useRef(null);
  // the privacy switch of the top bar: connected, offline (the fully offline switch), confidential
  const privacyLevel = usePrivacyLevel(token);
  const offline = privacyLevel !== 'connected';
  // confidential: the copy buttons copy nothing (the desktop app refuses the clipboard too) and say why
  useEffect(() => (privacyLevel === 'confidential'
    ? installClipboardGuard(navigator.clipboard, () => toast.warning(t('Confidential: StarkLLM copies nothing to the clipboard. Select the text and copy it yourself if you need it.')))
    : undefined), [privacyLevel]);
  // "Fully offline" turns web tasks off; they stay off when it is turned off again (2.5.0 acceptance test: the
  // "Web task" switch was on again by itself after "Fully offline" was turned off)
  useEffect(() => { if (offline) setUseWebTask(false); }, [offline]);
  // the image of the last question about an image in this chat: the next question goes to the vision model with it
  // (2.5.0 acceptance test: a second question about an image was answered from a web page saved in the workspace)
  const [imageFollowUp, setImageFollowUp] = useState(null); // { file, name, chatId, question, answer }
  const [loadingWorkspaces, setLoadingWorkspaces] = useState(false);
  const [workspacesError, setWorkspacesError] = useState(null);
  const [hasFetchedWorkspaces, setHasFetchedWorkspaces] = useState(false);

  // Workspace name modal state
  const [showWsModal, setShowWsModal] = useState(false);
  const [newWsName, setNewWsName] = useState('');
  const wsNameInputRef = useRef(null);

  // Document Manager modal state
  const [showDocManager, setShowDocManager] = useState(false);
  const [showMemoryManager, setShowMemoryManager] = useState(false);
  const [showKbModal, setShowKbModal] = useState(false);
  const [showModelHub, setShowModelHub] = useState(false);
  const [showStudio, setShowStudio] = useState(false);
  // Empty until the user picks a model: then fetchMe() shows the server's default (DEFAULT_TEXT_MODEL, the one the
  // desktop app downloads). A hard-coded name here made every chat on a fresh install ask for a model that is not installed.
  const [currentModel, setCurrentModel] = useState(localStorage.getItem('default_model') || '');

  // Generation state (for stop button)
  const [isGenerating, setIsGenerating] = useState(false);
  const abortControllerRef = useRef(null);
  const docPollingRef = useRef(null); // interval ref for document status polling

  // ── Global Search state ──
  const [showGlobalSearch, setShowGlobalSearch] = useState(false);

  const getHeaders = (extraHeaders = {}) => ({
    'Authorization': `Bearer ${token}`,
    // the dates of an answer follow the user's calendar (backend: payments_overview.format_date)
    'X-StarkLLM-Calendar': calendar(),
    ...extraHeaders
  });

  // the open workspace and chat before this page was loaded (a new language reloads it)
  const placeRef = useRef(lastPlace());
  useEffect(() => {
    if (activeWorkspace) savePlace({ workspaceId: activeWorkspace.id, chatId: activeChatId });
  }, [activeWorkspace, activeChatId]);

  const handleLogout = () => {
    savePlace(null);
    placeRef.current = {};
    // the phones paired with this account are no longer paired (Settings > Phone, desktop app only)
    let old = null;
    try { old = localStorage.getItem('token'); } catch (e) { /* no storage */ }
    if (old) endSession(old, window.starkllmDesktop?.phoneLink);
    setToken(null);
    setUsername('');
    localStorage.removeItem('token');
    localStorage.removeItem('username');
    setWorkspaces([]);
    setActiveWorkspace(null);
    setActiveChatId(null);
    setChats([]);
    setActiveView('dashboard');
    setHasFetchedWorkspaces(false);
    setWorkspacesError(null);
    setLoadingWorkspaces(false);
  };

  // ── Chat Summary hook ──
  const {
    showSummaryModal,
    setShowSummaryModal,
    summaryText,
    summaryLoading,
    summaryError,
    summaryChatTitle,
    summaryCopied,
    handleSummarizeChat,
    handleCopySummary,
  } = useChatSummary({ getHeaders, handleLogout, chats, activeChatId });

  useEffect(() => {
    const fontSize = localStorage.getItem('ui_font_size') || 'medium';
    document.documentElement.style.fontSize =
      fontSize === 'small' ? '14px' : fontSize === 'large' ? '18px' : '16px';
  }, []);

  // ── Ctrl+K global search shortcut ──
  useEffect(() => {
    const handler = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setShowGlobalSearch(prev => !prev);
      }
      if (e.key === 'Escape') {
        setShowGlobalSearch(false);
      }
    };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, []);

  useEffect(() => {
    if (token) {
      localStorage.setItem('token', token);
      // the phone link: phones paired with this account use this session (desktop app only)
      try { window.starkllmDesktop?.phoneLink?.setUserSession?.(token); } catch (e) { /* not the desktop app */ }
      fetchWorkspaces();
      fetchHouseholdInvites();
      fetchMe();
    } else {
      localStorage.removeItem('token');
      setWorkspaces([]);
      setActiveWorkspace(null);
      setActiveChatId(null);
      setChats([]);
      setHasFetchedWorkspaces(false);
      setWorkspacesError(null);
      setLoadingWorkspaces(false);
    }
  }, [token]);

  const fetchMe = async () => {
    try {
      const res = await fetch('/api/v1/auth/me', { headers: getHeaders() });
      if (res.ok) {
        const data = await res.json();
        const name = data.username || data.name || '';
        setUsername(name);
        localStorage.setItem('username', name);
        if (!localStorage.getItem('default_model')) {
          if (data.default_model) {
            setCurrentModel(data.default_model);
          } else {
            const st = await fetch('/api/v1/dashboard/system-status', { headers: getHeaders() });
            if (st.ok) setCurrentModel((await st.json()).text_model?.name || '');
          }
        }
      }
    } catch (_) {}
  };

  const fetchHouseholdInvites = async () => {
    try {
      const res = await fetch('/api/v1/household', { headers: getHeaders() });
      if (res.ok) setHouseholdInvites(((await res.json()).invitations || []).length);
    } catch (e) { /* the engine is still starting */ }
  };

  const fetchWorkspaces = async (retryCount = 0) => {
    setLoadingWorkspaces(true);
    setWorkspacesError(null);
    try {
      const res = await fetch('/api/v1/workspaces/', { headers: getHeaders() });
      if (res.status === 401) { 
        handleLogout(); 
        setLoadingWorkspaces(false);
        setHasFetchedWorkspaces(true);
        return; 
      }
      if (!res.ok) {
        // Backend not ready yet — retry up to 10 times (30 seconds total buffer)
        if (retryCount < 10) {
          const delay = 3000; // constant 3s delay
          console.log(`Backend returned ${res.status}, retrying in 3s... (attempt ${retryCount + 1}/10)`);
          setTimeout(() => fetchWorkspaces(retryCount + 1), delay);
          return;
        }
        throw new Error(`Server returned error ${res.status}`);
      }
      const data = await res.json();
      setWorkspaces(data || []);
      setActiveWorkspace(prev => workspaceToOpen(data || [], prev, placeRef.current));
      setWorkspacesError(null);
      setLoadingWorkspaces(false);
      setHasFetchedWorkspaces(true);
    } catch (err) {
      console.error('Error fetching workspaces:', err);
      // If a network exception or fetch error occurred, retry up to 10 times as well
      if (retryCount < 10) {
        const delay = 3000;
        console.log(`Network error occurred, retrying in 3s... (attempt ${retryCount + 1}/10)`);
        setTimeout(() => fetchWorkspaces(retryCount + 1), delay);
        return;
      }
      
      setLoadingWorkspaces(false);
      setHasFetchedWorkspaces(true);

      if (workspaces.length === 0) {
        setWorkspacesError('Failed to connect to StarkLLM backend. Click "Retry Connection" or wait for the system to finish starting.');
      } else {
        toast.error(t('Cannot reach StarkLLM backend. Make sure the server is running.'), 0, {
          label: t('Retry Connection'),
          onClick: () => fetchWorkspaces(0)
        });
      }
    }
  };

  // ── Fetch chat sessions for the active workspace ──
  const fetchAndLoadInitialChat = async (workspaceId) => {
    try {
      const res = await fetch(`/api/v1/chat/sessions/${workspaceId}`, { headers: getHeaders() });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) return;
      const data = await res.json();
      setChats(data);
      if (data.length > 0) {
        // the chat that was open before a reload, else the most recent one
        const chatId = chatToOpen(data, workspaceId, placeRef.current);
        placeRef.current = {};
        await loadChat(chatId);
      } else {
        setActiveChatId(null);
        setMessages([]);  // the start page with suggestions
      }
    } catch (err) {
      console.error('Error fetching chats:', err);
    }
  };

  const refreshChatList = async (workspaceId) => {
    try {
      const query = chatSearchQueryRef.current || '';
      const qs = query.trim() ? `?q=${encodeURIComponent(query)}` : '';
      const res = await fetch(`/api/v1/chat/sessions/${workspaceId}${qs}`, { headers: getHeaders() });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) return;
      const data = await res.json();
      setChats(data);
    } catch (err) {
      console.error('Error refreshing chat list:', err);
    }
  };

  // Debounce search query changes
  useEffect(() => {
    if (!activeWorkspace) return;
    const timeoutId = setTimeout(() => {
      refreshChatList(activeWorkspace.id);
    }, 300);
    return () => clearTimeout(timeoutId);
  }, [chatSearchQuery, activeWorkspace]);

  const loadChat = async (chatId) => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    try {
      const res = await fetch(`/api/v1/chat/session/${chatId}`, { headers: getHeaders() });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) return;
      const data = await res.json();
      setActiveChatId(data.chat_id);
      // another chat: the next question is no longer about the image of the chat before
      setImageFollowUp(null);
      // the running web task of this chat (also one that waits for the user's answer) comes back with its card
      const live = liveWebTaskRef.current;
      const withLive = (msgs) => withLiveTask(msgs, live, data.chat_id);
      setMessages(withLive(
        data.messages && data.messages.length > 0
          // An empty saved answer (older versions stored them) would otherwise show the "thinking" dots forever;
          // saved source chips come back in the same shape the live response headers produce.
          ? withInterruptedNotes(data.messages, t('This question has no answer: StarkLLM was closed or stopped while it was answering. Try again.'))
              .map(m => (m.role === 'assistant' && !(m.content || '').trim() ? { ...m, content: NO_ANSWER_TEXT } : m))
              .map(m => (m.sources ? {
                ...m,
                kbUsed: !!m.sources.kb_used,
                kbSources: m.sources.kb || [],
                wsSources: m.sources.ws || [],
                sourcesMode: m.sources.mode || null,
                sourcesUsed: !!m.sources.used,
                unverifiedQuotes: m.sources.unverified_quotes || [],
                evidence: m.sources.evidence || null,
                warnings: m.sources.warnings || [],
                webSources: m.sources.web || [],
                cloudHost: m.sources.cloud || null,
                memorySources: memorySources(m.sources.memory),
              } : m))
          : [{ role: 'assistant', content: t('Chat loaded. How can I help you?'), timestamp: new Date(), greeting: true }]
      ));
    } catch (err) {
      console.error('Error loading chat:', err);
    }
  };

  const refreshAnswerSources = async (chatId, answerText) => {
    if (!chatId) return;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const res = await fetch(`/api/v1/chat/session/${chatId}`, { headers: getHeaders() });
        if (!res.ok) return;
        const data = await res.json();
        const saved = (data.messages || []).filter(m => m.role === 'assistant' && (m.content || '').trim() === answerText.trim()).pop();
        if (saved && saved.sources && saved.sources.used) {
          setMessages(prev => {
            const msgs = [...prev];
            const last = msgs[msgs.length - 1];
            if (!last || last.role !== 'assistant' || (last.content || '').trim() !== answerText.trim()) return prev;
            msgs[msgs.length - 1] = {
              ...last,
              wsSources: saved.sources.ws || [],
              kbSources: saved.sources.kb || [],
              evidence: saved.sources.evidence || last.evidence || null,
              sourcesUsed: true,
              unverifiedQuotes: saved.sources.unverified_quotes || [],
            };
            return msgs;
          });
          return;
        }
      } catch {
        return;
      }
      await new Promise(r => setTimeout(r, 400));
    }
  };

  const fetchWorkspaceDocs = async (workspaceId) => {
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}`, { headers: getHeaders() });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) return;
      const data = await res.json();
      setWorkspaceDocs(data);
    } catch (err) {
      console.error('Error fetching workspace documents:', err);
    }
  };

  // Terminal statuses — polling stops when all docs reach one of these
  const TERMINAL_STATUSES = ['indexed', 'failed', 'missing'];

  const startDocPolling = (workspaceId) => {
    // Clear any existing polling interval
    if (docPollingRef.current) clearInterval(docPollingRef.current);

    docPollingRef.current = setInterval(async () => {
      try {
        const res = await fetch(`/api/v1/documents/${workspaceId}`, { headers: getHeaders() });
        if (!res.ok) return;
        const data = await res.json();
        setWorkspaceDocs(data);

        // Stop polling when all docs are in a terminal state
        const allDone = data.every(d => TERMINAL_STATUSES.includes(d.status));
        if (allDone) {
          clearInterval(docPollingRef.current);
          docPollingRef.current = null;
        }
      } catch (err) {
        console.error('Doc polling error:', err);
      }
    }, 2000);
  };

  // The upload line in the chat says when the document is ready (or why it could not be read)
  useEffect(() => {
    if (!workspaceDocs.length) return;
    setMessages(prev => {
      let changed = false;
      const next = prev.map(m => {
        if (!m.uploadId) return m;
        const d = workspaceDocs.find(x => x.id === m.uploadId);
        if (!d || !TERMINAL_STATUSES.includes(d.status)) return m;
        changed = true;
        const name = d.filename || '';
        return d.status === 'failed'
          ? { role: 'system', content: t('{name} could not be read: {error}', { name: isolate(name), error: indexingError(d.error_message) || t('unknown error') }) }
          : { role: 'system', content: t('{name} is ready. Ask me about it.', { name: isolate(name) }) };
      });
      return changed ? next : prev;
    });
  }, [workspaceDocs]);

  // "This looks like a payslip. Keep it in the document bank?": asked once per uploaded document, after it was read.
  // The engine answers only when its fixed rules are sure of the kind and the user did not say "do not ask again".
  useEffect(() => {
    for (const [id, asked] of [...bankAskRef.current]) {
      const d = workspaceDocs.find((x) => x.id === id);
      if (!d || !TERMINAL_STATUSES.includes(d.status)) continue;
      bankAskRef.current.delete(id);
      if (d.status !== 'indexed') continue;
      const ref = { workspace_id: asked.workspace_id, document_id: id };
      fetch(`/api/v1/docbank/suggest?lang=${encodeURIComponent(language())}`, { method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(ref) })
        .then((r) => (r.ok ? r.json() : null))
        .then((hit) => { if (hit && hit.kind) setBankOffer({ ref, name: d.filename || asked.name, suggestion: hit, kindName: hit.name || '' }); })
        .catch(() => { /* no question then */ });
    }
  }, [workspaceDocs]);

  useEffect(() => {
    if (!token) return;
    fetch('/api/v1/docbank/status', { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((s) => setBankDue(s && Array.isArray(s.reminders) ? s.reminders.length : 0))
      .catch(() => { /* the bank shows it when opened */ });
  }, [token]);

  // Cleanup polling on unmount or when workspace changes
  useEffect(() => {
    return () => {
      if (docPollingRef.current) clearInterval(docPollingRef.current);
    };
  }, [activeWorkspace?.id]);

  const {
    chatFolders,
    setChatFolders,
    fetchChatFolders,
    handleCreateFolder,
    handleRenameFolder,
    handleDeleteFolder,
    handleMoveChat,
  } = useChatFolders({ getHeaders, handleLogout, activeWorkspace, setChats });


  useEffect(() => {
    if (activeWorkspace && token) {
      fetchAndLoadInitialChat(activeWorkspace.id);
      fetchWorkspaceDocs(activeWorkspace.id);
      fetchChatFolders(activeWorkspace.id);
    }
  }, [activeWorkspace, token]);

  const handleSelectChat = async (chat) => {
    await loadChat(chat.id);
  };

  const handleNewChat = async () => {
    try {
      // every mode switch is off in a new chat (§53, §54): Terminal, Compare models with its picker, Web task
      await createNewChat({
        workspace: activeWorkspace,
        fetch: (...a) => fetch(...a),
        headers: getHeaders(),
        abort: () => { if (abortControllerRef.current) abortControllerRef.current.abort(); },
        onUnauthorized: handleLogout,
        modes: { useWebTask: setUseWebTask, useTerminal: setUseTerminal, compareModel: setCompareModel, comparePicking: setComparePicking },
        onCreated: (newChat) => {
          setChats(prev => [newChat, ...prev]);
          setActiveChatId(newChat.id);
          setImageFollowUp(null);
          setActiveView('chat');
          setMessages([{ role: 'assistant', content: t('New chat started. What shall we work on?') }]);
        },
      });
    } catch (err) {
      console.error('Error creating chat:', err);
    }
  };

  const handleDeleteChat = async (chatId) => {
    try {
      await fetch(`/api/v1/chat/session/${chatId}`, {
        method: 'DELETE',
        headers: getHeaders()
      });
      setChats(prev => {
        const remaining = prev.filter(c => c.id !== chatId);
        return remaining;
      });
      if (activeChatId === chatId) {
        // Switch to next available chat
        const remaining = chats.filter(c => c.id !== chatId);
        if (remaining.length > 0) {
          await loadChat(remaining[0].id);
        } else {
          setActiveChatId(null);
          setMessages([]);
        }
      }
    } catch (err) {
      console.error('Error deleting chat:', err);
    }
  };

  const handleRenameChat = async (chatId, newTitle) => {
    try {
      const res = await fetch(`/api/v1/chat/session/${chatId}`, {
        method: 'PATCH',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title: newTitle })
      });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) return;
      
      const data = await res.json();
      setChats(prev => prev.map(c => 
        c.id === chatId ? { ...c, title: data.title } : c
      ));
    } catch (err) {
      console.error('Error renaming chat:', err);
    }
  };

  const handlePinChat = async (chatId, currentIsPinned) => {
    try {
      const newPinned = !currentIsPinned;
      const res = await fetch(`/api/v1/chat/session/${chatId}/pin`, {
        method: 'PATCH',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ is_pinned: newPinned })
      });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) return;

      const data = await res.json();
      setChats(prev => {
        const next = prev.map(c => 
          c.id === chatId ? { ...c, is_pinned: data.is_pinned } : c
        );
        // Re-sort chats: pinned first, then by created_at desc
        return next.sort((a, b) => {
          if (a.is_pinned !== b.is_pinned) {
            return a.is_pinned ? -1 : 1;
          }
          return serverDate(b.created_at) - serverDate(a.created_at);
        });
      });
    } catch (err) {
      console.error('Error pinning chat:', err);
    }
  };

  // ── Web task: StarkLLM does the task on websites in its own browser window (desktop app) ──
  const updateWebTask = (fn) => {
    const live = liveWebTaskRef.current;
    if (live) {
      live.card = { ...live.card, webTask: fn(live.card.webTask) };
      const waiting = Boolean(live.card.webTask && live.card.webTask.ask);
      setWebTaskBusy(b => (b && Boolean(b.waiting) !== waiting ? { ...b, waiting } : b));
      setMessages(prev => (prev.some(m => m.liveId === live.id) ? prev.map(m => (m.liveId === live.id ? { ...m, webTask: live.card.webTask } : m)) : prev));
      return;
    }
    setMessages(prev => {
      const msgs = [...prev];
      const k = msgs.length - 1;
      if (k < 0 || !msgs[k].webTask) return prev;
      msgs[k] = { ...msgs[k], webTask: fn(msgs[k].webTask) };
      return msgs;
    });
  };
  // the answer text of the running web task, only on its own card (the user may be in another chat)
  const setWebTaskContent = (content) => {
    const live = liveWebTaskRef.current;
    if (!live) return;
    live.card = { ...live.card, content };
    setMessages(prev => prev.map(m => (m.liveId === live.id ? { ...m, content } : m)));
  };

  // the model of the chat from now on (the model list, and "Use {model}" for web tasks)
  const chooseModel = (modelName) => {
    setCurrentModel(modelName);
    localStorage.setItem('default_model', modelName);
  };

  const handleWebTaskReply = async (qid, answer) => {
    const bridge = webTaskBridge();
    const open = liveWebTaskRef.current?.card?.webTask?.ask || null;
    if (open && open.qid === qid && open.waiting) return; // its dialog is open: that answer counts
    // a yes that the desktop app asks again in its own dialog: the card waits and says where to answer
    updateWebTask(w => webTaskReplying(w, qid, answer));
    let r = null;
    try {
      r = bridge ? await bridge.reply(qid, answer) : null;
    } catch (e) {
      console.error('Web task reply failed:', e);
      r = { error: 'busy' }; // nobody was asked: the question is shown again
    }
    // 'busy': the desktop app had another question of its own open, so the question is shown again
    updateWebTask(w => webTaskReplied(w, qid, r, open));
  };

  // "Save this page to the workspace": the text the StarkLLM window shows, kept as a document (no new download)
  const handleSaveWebTaskPage = async () => {
    const bridge = webTaskBridge();
    if (!bridge || !activeWorkspace) return false;
    try {
      const page = await bridge.pageText();
      if (!page || page.error) return false;
      const res = await fetch(`/api/v1/documents/${activeWorkspace.id}/ingest-page`, {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ url: page.url, title: page.title, text: page.text }),
      });
      return res.ok;
    } catch (e) {
      console.error('Saving the page failed:', e);
      return false;
    }
  };

  // "Save as a reusable web task": a template with the tag web-task (Templates in the chat), kept by the engine
  const handleSaveWebTaskTemplate = async (task) => {
    try {
      const res = await fetch('/api/v1/prompts/', {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title: String(task).replace(/\s+/g, ' ').trim().slice(0, 60), content: task, tags: WEB_TASK_TAG }),
      });
      return res.ok;
    } catch (e) {
      console.error('Saving the web task failed:', e);
      return false;
    }
  };

  useEffect(() => {
    const wsId = activeWorkspace ? activeWorkspace.id : 0;
    terminalWsRef.current = wsId;
    try {
      const f = JSON.parse(localStorage.getItem(terminalFolderKey(wsId)) || 'null');
      setTerminalFolderState(f && f.folder ? f : null);
    } catch (e) {
      setTerminalFolderState(null);
    }
    setUseTerminal(false);
  }, [activeWorkspace && activeWorkspace.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleChooseTerminalFolder = async () => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.chooseFolder) return '';
    const r = await bridge.chooseFolder();
    if (r && r.ok) { setTerminalFolder({ folder: r.folder, name: r.name }); setUseTerminal(true); return 'ok'; }
    return r && r.error === 'unsuitable' ? 'unsuitable' : '';
  };

  // "Undo the file changes" of the last task with the terminal
  const handleUndoTerminal = async (taskId) => {
    const bridge = webTaskBridge();
    if (!bridge || !bridge.undo) return false;
    const r = await bridge.undo(taskId);
    if (r && r.error === 'not-latest') return 'not-latest';
    return Boolean(r && r.ok);
  };

  // retry: the task of a card again with another model that is already on this PC ("Retry with {model}"); it is a web
  // task again, whatever the switches above the message box say now
  const handleWebTask = async (text, retry = null) => {
    const bridge = webTaskBridge();
    const taskModel = (retry && retry.model) || currentModel;
    if (webTaskRunningRef.current) {
      // one task at a time; the running one (maybe in another chat) keeps its card
      setMessages(prev => [...prev.filter(m => !m.greeting), { role: 'user', content: text, timestamp: new Date() },
        { role: 'assistant', content: webTaskRunningRef.current === 'terminal' ? t('A terminal task is already running or waiting for your answer. Wait for it or stop it.')
          : t('A web task is already running. Wait for it or stop it.'), timestamp: new Date() }]);
      return;
    }
    const messagesBefore = messages;
    let taskChatId = activeChatId;
    const title = chatTitleOf(text);
    if (!taskChatId && activeWorkspace) {
      // the task gets its chat right away, so the user can leave it and come back to the running task
      try {
        const res = await fetch(`/api/v1/chat/sessions/${activeWorkspace.id}`, { method: 'POST', headers: getHeaders() });
        if (res.ok) {
          const newChat = await res.json();
          taskChatId = newChat.id;
          setChats(prev => [newChat, ...prev]);
          setActiveChatId(newChat.id);
        }
      } catch (e) { /* the task still runs; it gets its chat when it is saved */ }
    }
    // the chat is named after the task at once, so it can be told apart from empty "New Chat"s while the task runs or
    // waits for an answer (2.5.0 acceptance test: a waiting task's chat was taken for an empty one)
    const taskChat = chats.find(c => c.id === taskChatId);
    if (taskChatId && title && (!taskChat || isUntitledChat(taskChat.title))) {
      fetch(`/api/v1/chat/session/${taskChatId}`, {
        method: 'PATCH',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title }),
      }).then(res => {
        if (res.ok) setChats(prev => prev.map(c => (c.id === taskChatId && isUntitledChat(c.title) ? { ...c, title } : c)));
      }).catch(() => { /* the title comes when the task is saved */ });
    }
    // a follow-up continues in the same window, with the task before it and its answer; saved or repeated, it is
    // the whole task (the one before and the follow-up)
    const previous = previousWebTask(messagesBefore);
    const fullTask = selfContainedTask(text, previous, t('Follow-up:'));
    const live = {
      id: `webtask-${Date.now()}`,
      chatId: taskChatId,
      user: { role: 'user', content: text, timestamp: new Date() },
      card: null,
    };
    live.card = { role: 'assistant', content: '', timestamp: new Date(), webTask: { ...initialWebTask(text), model: taskModel, fullTask }, liveId: live.id };
    liveWebTaskRef.current = live;
    setMessages(prev => [...prev.filter(m => !m.greeting).map(m => (m.compare ? { ...m, compare: null } : m)), live.user, live.card]);
    const fail = (message) => {
      updateWebTask(w => ({ ...w, status: 'error', error: message }));
      setWebTaskContent(message);
      liveWebTaskRef.current = null;
    };
    if ((localStorage.getItem('llm_provider') || 'ollama') !== 'ollama' || !taskModel) {
      fail(t('Web tasks use a local AI model on this PC. Choose a local model (Ollama) in the model list.'));
      return;
    }
    // the terminal and web tasks share one runner in the desktop app: the bar and "already running" name the kind (§53)
    const terminalTask = !retry && isTerminalTask({ useTerminal, terminalFolder });
    setWebTaskBusy({ chatId: taskChatId, terminal: terminalTask });
    webTaskRunningRef.current = terminalTask ? 'terminal' : 'web';
    // a task in a project folder is not called a web task when it stops
    const stoppedText = terminalTask ? t('The terminal task was stopped.') : t('The web task was stopped.');
    let state = initialWebTask();
    let off = () => {};
    let taskId = '';
    let finished = false;
    let graceTimer = null;
    const ended = new Promise((resolve) => {
      // "Stop" or a closed window: the task should end now; if its end does not come, the chat does not wait for ever
      // (2.7.0 rc1 §50: the stop button stayed for 40 minutes) — a second stop lets the run go in the desktop app
      webTaskStopRef.current = () => {
        if (graceTimer || finished) return;
        graceTimer = setTimeout(() => {
          if (finished) return;
          try { bridge.stop(); } catch { /* the app is closing */ }
          state = reduceWebTask(state, { type: 'stopped' });
          updateWebTask(w => reduceWebTask(w, { type: 'stopped' }));
          resolve();
        }, WEB_TASK_STOP_GRACE_MS);
      };
      off = bridge.onEvent((e) => {
        if (!isEventOf(taskId, e)) return;
        if (!taskId && e.id && e.type === 'started') taskId = e.id;
        state = reduceWebTask(state, e);
        updateWebTask(w => reduceWebTask(w, e));
        if (e.type === 'window-closed') webTaskStopRef.current();
        if (e.type === 'ended') resolve();
      });
    });
    try {
      const startWith = { task: text, model: taskModel, language: language(), previous, folder: !retry && useTerminal && terminalFolder ? terminalFolder.folder : '', browser: (Boolean(retry) || useWebTask) && !offline };
      let r = await bridge.start(startWith);
      // a small model that can use tools: told once, and the user decides whether to go on with it
      if (r && r.error === 'model-small') {
        if (!window.confirm(smallModelQuestion(taskModel, r.size))) { fail(stoppedText); return; }
        r = await bridge.start({ ...startWith, smallOk: true });
      }
      if (!r || r.error) {
        if (r && r.error === 'folder') setTerminalFolder(null);
        // the user said no to the folder in the desktop app's own question
        if (r && r.error === 'cancelled') { fail(stoppedText); return; }
        if (r && r.error === 'busy') setStrayWebTask(true);
        const why = r && r.error === 'folder' ? t('The project folder can no longer be used. Choose it again with Terminal.')
          : r && r.error === 'offline' ? t('StarkLLM is fully offline: web tasks are off.')
          : r && r.error === 'confidential' ? t('Confidential: web tasks and tasks in a project folder are off.')
          : r && r.error === 'busy' ? t('A web task is already running. Wait for it or stop it.')
          : r && r.error === 'cloud-model' ? t('This AI model does not run on this PC, so it is not used for this task. Choose a local model in the model list.')
          : r && r.error === 'model-unknown' ? t('Ollama did not say whether this AI model runs on this PC. Please check that Ollama is running, then try again.')
          : r && r.error === 'model-no-tools' ? modelNoToolsText(taskModel, r.installed)
            : t('The web task could not start.');
        fail(why);
        return;
      }
      if (r.id && !taskId) taskId = r.id;
      setStrayWebTask(false); // the desktop app took this task: nothing else runs there
      await ended;
      const pageLink = /^https?:\/\/\S+$/.test(state.url || '') ? `\n\n[${String(state.title || state.url).replace(/[\[\]()<>*_`]/g, '').slice(0, 120) || state.url}](${state.url})` : '';
      // what the app itself found against the page stands under the answer, whatever the model wrote
      const found = webTaskFactLines(state.facts).map((line) => `\n\n${line}`).join('');
      const content = state.status === 'done' ? state.answer + found + pageLink
        : state.status === 'stopped' ? stoppedText
          : t('The web task was not finished.') + (state.error ? ` ${webTaskEndText(state)}` : '');
      setWebTaskContent(content);
      if (state.status === 'done' && activeWorkspace) {
        // keep it in the chat history, with the page it came from
        const res = await fetch('/api/v1/chat/web-task', {
          method: 'POST',
          headers: getHeaders({ 'Content-Type': 'application/json' }),
          body: JSON.stringify({ workspace_id: activeWorkspace.id, chat_id: taskChatId, task: text, answer: state.answer, url: state.url, title: state.title }),
        });
        if (res.ok) {
          const { chat_id } = await res.json();
          // only when the user is still on the task's chat
          if (!taskChatId && chat_id && !activeChatIdRef.current) setActiveChatId(chat_id);
          refreshChatList(activeWorkspace.id).catch(() => {});
        }
      }
    } catch (err) {
      fail(t('The web task could not start.'));
      console.error('Web task error:', err);
    } finally {
      finished = true;
      clearTimeout(graceTimer);
      off();
      webTaskStopRef.current = null;
      liveWebTaskRef.current = null;
      webTaskRunningRef.current = false;
      setWebTaskBusy(null);
    }
  };

  // ── A question about an image (docs/roadmap-2026-12.md, R2): a vision model of the local Ollama answers ──
  // followUp: a question about the image of the question before ({ question, answer } of that one)
  const handleImageQuestion = async (text, file, followUp = null) => {
    if (!activeWorkspace) {
      setMessages(prev => [...prev, { role: 'assistant', content: t('Please create or select a workspace first.') }]);
      return;
    }
    setImageFollowUp(null);
    const question = String(text || '').trim();
    setMessages(prev => [...prev.map(m => (m.compare ? { ...m, compare: null } : m)),
      { role: 'user', content: question || t('Describe this image.'), image: URL.createObjectURL(file), imageName: file.name || '', imageFile: file, timestamp: new Date() },
      { role: 'assistant', content: '', timestamp: new Date() }]);
    const setAnswer = (content, extra = {}) => setMessages(prev => {
      const msgs = [...prev];
      msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], content, ...extra };
      return msgs;
    });
    if ((localStorage.getItem('llm_provider') || 'ollama') !== 'ollama') {
      setAnswer(t('Questions about images use a local AI model on this PC. Choose a local model (Ollama) in the model list.'));
      return;
    }
    setIsGenerating(true);
    const controller = new AbortController();
    abortControllerRef.current = controller;
    try {
      const form = new FormData();
      form.append('workspace_id', String(activeWorkspace.id));
      if (activeChatId) form.append('chat_id', String(activeChatId));
      form.append('message', question || t('Describe this image.'));
      if (currentModel) form.append('model', currentModel);
      form.append('language', language());
      if (followUp && followUp.question && followUp.answer) {
        form.append('previous_question', String(followUp.question).slice(0, 4000));
        form.append('previous_answer', String(followUp.answer).slice(0, 20000));
      }
      form.append('image', file, file.name || 'image.png');
      const res = await fetch('/api/v1/chat/image', { method: 'POST', headers: getHeaders(), body: form, signal: controller.signal });
      if (res.status === 401) { handleLogout(); return; }
      if (res.status === 409) {
        const j = await res.json().catch(() => ({}));
        setAnswer(t('None of the installed AI models can see images. Install a vision model, for example {model} (about 6 GB), in the model list, then ask again.', { model: (j.detail && j.detail.suggest) || 'qwen2.5vl:7b' }));
        return;
      }
      if (res.status === 400) { setAnswer(t('This image cannot be used. Use a PNG, JPEG, WebP or GIF image of up to 20 MB.')); return; }
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const chatIdHeader = res.headers.get('X-Chat-ID');
      if (chatIdHeader && !activeChatId) {
        setActiveChatId(parseInt(chatIdHeader, 10));
        refreshChatList(activeWorkspace.id).catch(() => {});
      }
      const imageChatId = chatIdHeader ? parseInt(chatIdHeader, 10) : activeChatId;
      const used = decodeURIComponent(res.headers.get('X-Image-Model') || '');
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let full = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        setAnswer(full);
      }
      setAnswer(full || t('The question about the image could not be answered.'), used ? { imageModel: used } : {});
      // the next question in this chat is about the same image, until the user removes it or leaves the chat
      if (full.trim() && imageChatId) {
        setImageFollowUp({ file, name: file.name || '', chatId: imageChatId, question: question || t('Describe this image.'), answer: full });
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('Image question error:', err);
        setAnswer(t('The question about the image could not be answered.'));
      }
    } finally {
      setIsGenerating(false);
      abortControllerRef.current = null;
    }
  };

  // ── Two models side by side (docs/roadmap-2026-12.md, R4) ──
  const updateCompare = (fn) => setMessages(prev => {
    const msgs = [...prev];
    const k = msgs.length - 1;
    if (k < 0 || msgs[k].role !== 'assistant') return prev;
    msgs[k] = { ...msgs[k], compare: fn(msgs[k].compare || {}) };
    return msgs;
  });

  const runComparison = async (body, primaryModel, signal) => {
    updateCompare(() => ({ model: body.model, primaryModel: primaryModel || '', content: '', status: 'running' }));
    const started = performance.now();
    try {
      const res = await fetch('/api/v1/chat/', { method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }), signal, body: JSON.stringify(body) });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let full = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        updateCompare(c => ({ ...c, content: full }));
      }
      const sec = Math.max(0.1, (performance.now() - started) / 1000);
      const tokens = Math.max(1, Math.round(full.trim().split(/\s+/).filter(Boolean).length * 1.3));
      updateCompare(c => ({ ...c, content: full, status: full.trim() ? 'done' : 'error', timeSec: sec.toFixed(1), tokPerSec: (tokens / sec).toFixed(1) }));
    } catch (err) {
      updateCompare(c => ({ ...c, status: err.name === 'AbortError' ? 'stopped' : 'error' }));
    }
  };

  // "Keep this answer": the second model's answer becomes the answer of the chat (saved by the engine)
  const handleKeepCompared = async (index, keepSecond) => {
    const msg = messages[index];
    if (!msg || !msg.compare) return;
    if (!keepSecond) {
      setMessages(prev => prev.map((m, k) => (k === index ? { ...m, compare: null } : m)));
      return;
    }
    const c = msg.compare;
    const question = index > 0 && messages[index - 1].role === 'user' ? messages[index - 1].content : '';
    if (!question) { toast.error(t('The answer could not be kept.')); return; }
    try {
      const res = await fetch(`/api/v1/chat/session/${activeChatId}/keep-answer`, {
        method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ content: c.content, question }),
      });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      setMessages(prev => prev.map((m, k) => (k === index ? {
        ...m, content: c.content, compare: null, answeredBy: c.model,
        speedStats: c.tokPerSec ? { tokPerSec: c.tokPerSec, tokens: Math.round(Number(c.tokPerSec) * Number(c.timeSec)), timeSec: c.timeSec } : m.speedStats,
      } : m)));
    } catch (e) {
      console.error('Keeping the answer failed:', e);
      toast.error(t('The answer could not be kept.'));
    }
  };

  const handleSendMessage = async (text) => {
    if (!activeWorkspace) {
      setMessages(prev => [...prev, { role: 'assistant', content: t('Please create or select a workspace first.') }]);
      return;
    }
    // a web task, or a task in the project folder (the terminal works also while StarkLLM is fully offline)
    if (chatRoute({ bridge: webTaskBridge(), useWebTask, offline, useTerminal, terminalFolder }) === 'task') {
      await handleWebTask(text);
      return;
    }
    // a question right after an answer about an image, in the same chat: about that image, answered from it (not
    // from the documents of the workspace); the user can remove the image above the message box
    if (imageFollowUp && imageFollowUp.chatId && String(imageFollowUp.chatId) === String(activeChatId) && String(text || '').trim()) {
      const f = imageFollowUp;
      await handleImageQuestion(text, f.file, { question: f.question, answer: f.answer });
      return;
    }
    // a comparison that was not decided closes with the next question ("Keep this answer" replaces the newest answer)
    setMessages(prev => [...prev.map(m => (m.compare ? { ...m, compare: null } : m)), { role: 'user', content: text, timestamp: new Date() }]);
    setMessages(prev => [...prev, { role: 'assistant', content: '', timestamp: new Date() }]);
    setIsGenerating(true);

    let currentChatId = activeChatId;
    const controller = new AbortController();
    abortControllerRef.current = controller;

    let isTimeout = false;
    let timeoutId = setTimeout(() => {
      isTimeout = true;
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    }, 180000); // 180 seconds inactivity timeout

    const resetTimeout = () => {
      clearTimeout(timeoutId);
      timeoutId = setTimeout(() => {
        isTimeout = true;
        if (abortControllerRef.current) {
          abortControllerRef.current.abort();
        }
      }, 180000);
    };

    try {
        const savedProvider = localStorage.getItem('llm_provider') || 'ollama';
        const savedBaseUrl = localStorage.getItem('llm_base_url') || undefined;
        const savedApiKey = localStorage.getItem('llm_api_key') || undefined;
        const savedCustomModel = localStorage.getItem('llm_custom_model') || undefined;

        const effectiveModel = savedProvider === 'openai_compatible'
          ? (savedCustomModel || currentModel || 'deepseek-chat')
          : (currentModel || undefined);

        // the tools of the user's MCP servers that are turned on (desktop app)
        let extraTools = [];
        try { const b = mcpBridge(); if (b && savedProvider === 'ollama') { const r = await b.enabledTools(); extraTools = (r && r.tools) || []; } } catch (e) { extraTools = []; }

        const response = await fetch('/api/v1/chat/', {
          method: 'POST',
          headers: getHeaders({ 'Content-Type': 'application/json' }),
          signal: controller.signal,
          body: JSON.stringify({
            extra_tools: extraTools,
            workspace_id: activeWorkspace.id,
            chat_id: activeChatId,
            message: text,
            model: effectiveModel,
            provider: savedProvider,
            base_url: savedBaseUrl,
            api_key: savedApiKey,
            stream: true,
            language: language(),
            // the PC's local date: "today" and the day counts of the answer follow the user's day, also after midnight
            today: (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; })(),
            use_knowledge_base: useKb,
            use_web_search: useWebSearch && !offline,
            use_hybrid_search: localStorage.getItem('rag_hybrid_search') !== 'false',
            use_query_rewriting: localStorage.getItem('rag_query_rewriting') !== 'false',
            use_context_compression: localStorage.getItem('rag_context_compression') !== 'false'
          })
        });

      if (response.status === 401) { handleLogout(); return; }
      if (!response.ok) {
        const refused = response.status === 403 ? await response.json().catch(() => null) : null; // why it was refused
        throw new Error((refused && typeof refused.detail === 'string' && engineText(refused.detail)) || `API error: ${response.status}`);
      }

      const chatIdHeader = response.headers.get('X-Chat-ID');
      if (chatIdHeader) {
        const newChatId = parseInt(chatIdHeader, 10);
        currentChatId = newChatId;
        if (!activeChatId) {
          setActiveChatId(newChatId);
          // Refresh chat list to show the new titled chat without overriding active messages
          refreshChatList(activeWorkspace.id).catch(() => {});
        }
      }

      const chatRenamedHeader = response.headers.get('X-Chat-Renamed');
      if (chatRenamedHeader === 'true') {
        refreshChatList(activeWorkspace.id).catch(() => {});
      }

      const kbUsedHeader = response.headers.get('X-KB-Used') === 'true';
      const kbSourcesHeader = response.headers.get('X-KB-Sources') ? decodeURIComponent(response.headers.get('X-KB-Sources')) : '';
      const wsSourcesHeader = response.headers.get('X-WS-Sources') ? decodeURIComponent(response.headers.get('X-WS-Sources')) : '';
      const webSourcesHeader = response.headers.get('X-Web-Sources') ? decodeURIComponent(response.headers.get('X-Web-Sources')) : '';
      const webSourcesUrlsHeader = response.headers.get('X-Web-Sources-Urls') ? decodeURIComponent(response.headers.get('X-Web-Sources-Urls')) : '';
      const cloudHostHeader = response.headers.get('X-Cloud-Provider') || null;
      const sourcesModeHeader = response.headers.get('X-Sources-Mode') || null;
      const memoryUsed = parseMemoryHeader(response.headers.get('X-Memory-Sources'));
      let docWarnings = [];
      try { docWarnings = JSON.parse(decodeURIComponent(response.headers.get('X-Doc-Warnings') || '%5B%5D')); } catch { docWarnings = []; }

      const webTitles = webSourcesHeader ? webSourcesHeader.split(',').filter(Boolean) : [];
      const webUrls = webSourcesUrlsHeader ? webSourcesUrlsHeader.split(',').filter(Boolean) : [];
      // titles may contain commas: the JSON header keeps them whole (older engines send only the lists)
      let webSourcesData = null;
      try {
        const j = JSON.parse(decodeURIComponent(response.headers.get('X-Web-Sources-Json') || ''));
        if (Array.isArray(j)) webSourcesData = j.filter(x => x && x.title).map(x => ({ title: String(x.title), url: String(x.url || '') }));
      } catch { webSourcesData = null; }
      if (!webSourcesData) webSourcesData = webTitles.map((title, idx) => ({
        title,
        url: webUrls[idx] || ''
      }));

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      const streamStartTime = performance.now();
      let fullText = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        resetTimeout(); // Reset the inactivity timeout upon receiving a chunk
        fullText += decoder.decode(value, { stream: true });
        setMessages(prev => {
          const msgs = [...prev];
          const prevMsg = msgs[msgs.length - 1];
          msgs[msgs.length - 1] = {
            ...prevMsg,
            role: 'assistant',
            content: fullText,
            kbUsed: kbUsedHeader,
            kbSources: kbSourcesHeader ? kbSourcesHeader.split('|').filter(Boolean) : [],
            wsSources: wsSourcesHeader ? wsSourcesHeader.split('|').filter(Boolean) : [],
            sourcesMode: sourcesModeHeader,
            webSources: webSourcesData,
            cloudHost: cloudHostHeader,
            memorySources: memoryUsed,
            warnings: docWarnings
          };
          return msgs;
        });
      }

      if (!fullText.trim()) {
        setMessages(prev => {
          const msgs = [...prev];
          msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], role: 'assistant', content: NO_ANSWER_TEXT, isError: true, failedText: text };
          return msgs;
        });
        return;
      }

      // The engine saves the answer with the sources it used (not every passage it searched): show those.
      refreshAnswerSources(response.headers.get('X-Chat-ID') || currentChatId, fullText);

      const totalElapsedSec = Math.max(0.1, (performance.now() - streamStartTime) / 1000);
      const totalWords = fullText.trim().split(/\s+/).filter(Boolean).length;
      const totalTokens = Math.max(1, Math.round(totalWords * 1.3));
      const tokPerSec = (totalTokens / totalElapsedSec).toFixed(1);

      // An error message streamed by the backend is not generated text: no speed badge for it.
      const primaryOk = !fullText.trimStart().startsWith('Error generating response');
      if (primaryOk) setMessages(prev => {
        const msgs = [...prev];
        const prevMsg = msgs[msgs.length - 1];
        if (prevMsg && prevMsg.role === 'assistant') {
          msgs[msgs.length - 1] = {
            ...prevMsg,
            speedStats: {
              tokPerSec,
              tokens: totalTokens,
              timeSec: totalElapsedSec.toFixed(1)
            }
          };
        }
        return msgs;
      });

      if (primaryOk && compareModel && savedProvider === 'ollama' && compareModel !== effectiveModel) {
        clearTimeout(timeoutId); // the second model has its own time: loading it can take minutes
        await runComparison({
          workspace_id: activeWorkspace.id,
          chat_id: parseInt(response.headers.get('X-Chat-ID') || currentChatId, 10),
          message: text,
          model: compareModel,
          provider: 'ollama',
          stream: true,
          compare: true,
          language: language(),
          today: (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; })(),
          use_knowledge_base: useKb,
          use_web_search: useWebSearch && !offline,
          use_hybrid_search: localStorage.getItem('rag_hybrid_search') !== 'false',
          use_query_rewriting: localStorage.getItem('rag_query_rewriting') !== 'false',
          use_context_compression: localStorage.getItem('rag_context_compression') !== 'false',
        }, effectiveModel, controller.signal);
      }

    } catch (err) {
      if (isTimeout) {
        const partialContent = await new Promise(resolve => {
          setMessages(prev => {
            const msgs = [...prev];
            const lastMsg = msgs[msgs.length - 1];
            const saved = lastMsg.content || '';
            lastMsg.content = saved ? saved + '\n\n*[Response timed out]*' : '*[Response timed out]*';
            resolve(lastMsg.content);
            return msgs;
          });
        });
        // Save the timed-out partial message to DB
        if (currentChatId) {
          try {
            await fetch('/api/v1/chat/save-partial', {
              method: 'POST',
              headers: getHeaders({ 'Content-Type': 'application/json' }),
              body: JSON.stringify({ chat_id: currentChatId, content: partialContent })
            });
          } catch (saveErr) { console.error('Failed to save partial message:', saveErr); }
        }
      } else if (err.name === 'AbortError') {
        // User stopped generation manually — save whatever we have
        let partialContent = '';
        setMessages(prev => {
          const msgs = [...prev];
          const lastMsg = msgs[msgs.length - 1];
          if (lastMsg.content === '') {
            lastMsg.content = '*[Generation stopped]*';
          }
          partialContent = lastMsg.content;
          return msgs;
        });
        // Save the stopped/partial message to DB
        if (currentChatId) {
          try {
            await fetch('/api/v1/chat/save-partial', {
              method: 'POST',
              headers: getHeaders({ 'Content-Type': 'application/json' }),
              body: JSON.stringify({ chat_id: currentChatId, content: partialContent })
            });
          } catch (saveErr) { console.error('Failed to save partial message:', saveErr); }
        }
      } else {
        console.error('Error sending message:', err);
        setMessages(prev => {
          const msgs = [...prev];
          msgs[msgs.length - 1] = { 
            ...msgs[msgs.length - 1], 
            role: 'assistant', 
            content: `Error: ${err.message}`,
            isError: true,
            failedText: text 
          };
          return msgs;
        });
      }
    } finally {
      clearTimeout(timeoutId);
      setIsGenerating(false);
      abortControllerRef.current = null;
    }
  };

  const handleStopGeneration = () => {
    // a chat answer being written comes first: the task (maybe in another chat) has its own stop in its chat
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      return;
    }
    if (webTaskRunningRef.current) {
      const bridge = webTaskBridge();
      if (bridge) bridge.stop();
      if (webTaskStopRef.current) webTaskStopRef.current();
    }
  };
  const busy = busyHere({ generating: isGenerating, task: webTaskBusy, activeChatId });

  // "Stop" in the bar above another chat: ends the running web task (also one that waits for an answer); a task the
  // page does not know gets a second stop after the grace time, which lets a run go that does not end (webtask.js)
  const handleStopWebTaskElsewhere = () => {
    const bridge = webTaskBridge();
    if (!bridge) return;
    bridge.stop();
    if (webTaskRunningRef.current) {
      if (webTaskStopRef.current) webTaskStopRef.current();
      return;
    }
    setTimeout(() => {
      try { bridge.stop(); } catch { /* the app is closing */ }
      setStrayWebTask(false);
    }, WEB_TASK_STOP_GRACE_MS);
  };


  // ── Global Search Navigation ──
  const handleNavigateFromSearch = async (item) => {
    if (item.type === 'workspace') {
      const ws = workspaces.find(w => w.id === item.id);
      if (ws) handleSelectWorkspace(ws);
      return;
    }
    if (item.type === 'document') {
      if (item.doc_type === 'knowledge_base') {
        setActiveView('knowledge-base');
      } else {
        const ws = workspaces.find(w => w.id === item.workspace_id);
        if (ws) handleSelectWorkspace(ws);
      }
      return;
    }
    if (item.type === 'chat') {
      const ws = workspaces.find(w => w.id === item.workspace_id);
      if (ws && ws.id !== activeWorkspace?.id) {
        // Switch workspace first, then load the chat
        setActiveWorkspace(ws);
        setActiveView('chat');
        // Load chat after workspace change completes
        await loadChat(item.id);
      } else {
        setActiveView('chat');
        await loadChat(item.id);
      }
    }
  };

  const handleTruncateChat = async (keepCount) => {
    if (!activeChatId) return false;
    try {
      const res = await fetch(`/api/v1/chat/truncate`, {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          chat_id: activeChatId,
          keep_count: keepCount,
        })
      });
      if (res.status === 401) { handleLogout(); return false; }
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      return true;
    } catch (err) {
      console.error('Error truncating chat:', err);
      return false;
    }
  };

  const handleRegenerateMessage = async (index) => {
    if (index <= 0) return;
    const userMsgIndex = index - 1;
    const userMsg = messages[userMsgIndex];
    if (userMsg.role !== 'user') return;
    if (!userMsg.imageFile && /\n\n🖼 [^\n]+$/.test(userMsg.content || '')) {
      toast.warning(t('The image of this question is not kept. Add the image again to ask about it.'));
      return;
    }
    
    const success = await handleTruncateChat(userMsgIndex);
    if (!success) return;
    
    setMessages(prev => prev.slice(0, userMsgIndex));
    if (userMsg.imageFile) { await handleImageQuestion(userMsg.content, userMsg.imageFile); return; }
    await handleSendMessage(userMsg.content);
  };

  const handleEditMessage = async (index, newText) => {
    const success = await handleTruncateChat(index);
    if (!success) return;

    const edited = messages[index];
    setMessages(prev => prev.slice(0, index));
    if (edited && edited.imageFile) { await handleImageQuestion(newText, edited.imageFile); return; }
    await handleSendMessage(newText);
  };

  // Word and PDF (docs/roadmap-2026-12.md, R1): a whole chat, or one question with its answer
  const exportAsDocument = async (format, title, msgs) => {
    const items = exportItems(msgs, UI_LOCALE, serverDate, readableSource); // engine times are UTC: shown in local time like the chat
    if (!items.length) return;
    const args = {
      title: exportTitle(title), items, headers: getHeaders(), lang: language(), dir: document.documentElement.dir || 'ltr',
      words: { user: t('You'), assistant: 'StarkLLM', sources: t('Sources'), exported: t('Exported from StarkLLM'), ai_note: t('Created with AI assistance (StarkLLM)') },
      dateText: new Date().toLocaleDateString(UI_LOCALE),
    };
    try {
      const ok = format === 'docx' ? await saveAsWord(args) : await saveAsPdf(args);
      if (ok === false) toast.error(t('The export did not work.'));
    } catch (e) {
      console.error('Export failed:', e);
      toast.error(t('The export did not work.'));
    }
  };

  const handleExportChat = (format = 'md') => {
    if (format === 'docx' || format === 'pdf') {
      const found = chats.find(c => c.id === activeChatId)?.title;
      // a chat whose title is not written yet is named after its first question
      const firstQuestion = (messages.find(m => m.role === 'user')?.content || '').replace(/\s+/g, ' ').trim().slice(0, 60);
      const title = (!found || found === 'New Chat') ? (firstQuestion || (found ? t('New Chat') : 'StarkLLM')) : found;
      return exportAsDocument(format, title, messages);
    }
    exportChat(messages, chats, activeChatId, format, { locale: UI_LOCALE, aiNote: t('Created with AI assistance (StarkLLM)') });
  };

  const handleExportAnswer = (index, format) => {
    const answer = messages[index];
    if (!answer) return;
    const question = index > 0 && messages[index - 1].role === 'user' ? messages[index - 1] : null;
    const title = String((question ? question.content : answer.content) || 'StarkLLM').replace(/\s+/g, ' ').trim().slice(0, 60);
    return exportAsDocument(format, title, question ? [question, answer] : [answer]);
  };

  const handleFileUpload = async (file) => {
    if (!activeWorkspace) { toast.warning(t('Please create or select a workspace before uploading files.')); return; }
    // a new document or recording: the next question is about it, not about the image of the last answer (MSI 42 C)
    setImageFollowUp(null);
    const formData = new FormData();
    formData.append('file', file);
    setMessages(prev => [...prev, { role: 'system', content: t('Uploading {name}…', { name: isolate(file.name) }) }]);
    if (isRecording(file.name)) {
      // the speech model writes the recording down on this PC: that takes a while
      setMessages(prev => [...prev, { role: 'system', content: t('Recordings (meetings, voice memos) are written down with times on this PC by a large speech model. The first recording downloads it once (about 1.6 GB). Writing down takes about as long as the recording, or less.') }]);
    }

    let response;
    try {
      response = await fetch(`/api/v1/documents/${activeWorkspace.id}/upload`, {
        method: 'POST',
        headers: getHeaders(),
        body: formData,
      });
    } catch (networkErr) {
      // Network-level failure (CORS, DNS, offline, etc.)
      const errorMsg = t('No connection to the StarkLLM engine ({error}). Try again in a moment.', { error: networkErr.message });
      setMessages(prev => {
        const msgs = [...prev];
        msgs[msgs.length - 1] = { role: 'system', content: t('{name} could not be uploaded: {error}', { name: isolate(file.name), error: errorMsg }) };
        return msgs;
      });
      throw new Error(errorMsg);
    }

    if (response.status === 401) { handleLogout(); return; }
    if (!response.ok) {
      let errorMsg = t('Upload failed');
      // Determine a human-readable error based on HTTP status
      if (response.status === 413) {
        const sizeMB = Math.round(file.size / (1024 * 1024) * 10) / 10;
        errorMsg = t('The file is too large ({size} MB). Files can be up to 100 MB.', { size: sizeMB });
      } else if (response.status === 502 || response.status === 503 || response.status === 504) {
        errorMsg = t('The StarkLLM engine is busy or restarting (HTTP {status}). Try again in a moment.', { status: String(response.status) });
      } else {
        // Try to parse JSON detail from the backend
        const err = await response.json().catch(() => null);
        if (err && err.detail) {
          errorMsg = err.detail;
        } else {
          // Fallback: try to read the raw text body for clues
          const rawText = err ? JSON.stringify(err) : await response.text().catch(() => '');
          errorMsg = t('Upload failed (HTTP {status})', { status: String(response.status) }) + (rawText ? ': ' + rawText.substring(0, 200) : '');
        }
      }
      setMessages(prev => {
        const msgs = [...prev];
        msgs[msgs.length - 1] = { role: 'system', content: t('{name} could not be uploaded: {error}', { name: isolate(file.name), error: errorMsg }) };
        return msgs;
      });
      throw new Error(errorMsg);
    }

    const newDoc = await response.json();

    // the same file is already there (B4): say so, keep the one that is there
    if (newDoc.duplicate) {
      setMessages(prev => {
        const msgs = [...prev];
        msgs[msgs.length - 1] = { role: 'system', content: t('{name} is already in your documents (as {existing}); it was not added again.', { name: isolate(file.name), existing: isolate(newDoc.filename) }) };
        return msgs;
      });
      return newDoc;
    }

    // Add the doc immediately into local state so it appears in Document Manager instantly
    setWorkspaceDocs(prev => {
      // avoid duplicates
      const withoutNew = prev.filter(d => d.id !== newDoc.id);
      return [newDoc, ...withoutNew];
    });

    // a scan, photo or PDF: once it is read, ask whether it belongs in the document bank (if its kind is certain)
    if (isBankFile(file.name)) bankAskRef.current.set(newDoc.id, { workspace_id: activeWorkspace.id, name: file.name });

    // Start polling until indexing completes
    startDocPolling(activeWorkspace.id);

    setMessages(prev => {
      const msgs = [...prev];
      msgs[msgs.length - 1] = {
        role: 'system',
        uploadId: newDoc.id,
        content: t('Reading {name}… You can keep chatting meanwhile.', { name: isolate(file.name) })
      };
      return msgs;
    });
  };

  // Files dropped anywhere on the window go to the active workspace. Without this the drop did nothing
  // (or, in the desktop app, could replace the app with the dropped file).
  const dropUploadRef = useRef(null);
  dropUploadRef.current = { upload: handleFileUpload, enabled: !!token && !!activeWorkspace };
  useEffect(() => {
    const over = (e) => {
      if (e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files')) e.preventDefault();
    };
    const drop = async (e) => {
      const files = [...(e.dataTransfer?.files || [])];
      if (!files.length) return;
      e.preventDefault();
      const { upload, enabled } = dropUploadRef.current || {};
      if (!enabled) {
        toast.warning(t('Open a workspace first, then drop the files again.'));
        return;
      }
      const skipped = files.filter((f) => !isUploadable(f.name));
      if (skipped.length) toast.warning(t('Not supported: {files}', { files: list(skipped.map((f) => f.name)) }));
      for (const f of files.filter((f) => isUploadable(f.name))) {
        try {
          await upload(f);
        } catch (err) {
          toast.error(t('Failed to upload {file}: {error}', { file: isolate(f.name), error: err.message }));
        }
      }
    };
    window.addEventListener('dragover', over);
    window.addEventListener('drop', drop);
    return () => {
      window.removeEventListener('dragover', over);
      window.removeEventListener('drop', drop);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleDeleteDocument = async (documentId) => {
    if (!activeWorkspace) return;
    try {
      const res = await fetch(`/api/v1/documents/${activeWorkspace.id}/documents/${documentId}`, {
        method: 'DELETE',
        headers: getHeaders()
      });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        toast.error(deleteProblem(res.status, body.detail, t('Delete failed.')));
        return;
      }
      setWorkspaceDocs(prev => prev.filter(d => d.id !== documentId));
    } catch (err) {
      console.error('Error deleting document:', err);
    }
  };

  // ── Workspace creation with name prompt ──
  const openNewWorkspaceModal = () => {
    setNewWsName('');
    setShowWsModal(true);
    setTimeout(() => wsNameInputRef.current?.focus(), 50);
  };

  const handleNewWorkspace = async (nameOverride) => {
    const wsName = typeof nameOverride === 'string' && nameOverride
      ? nameOverride
      : newWsName.trim() || `Workspace ${workspaces.length + 1}`;
    setShowWsModal(false);
    setWsLoading(true);
    setWsError(null);
    try {
      const res = await fetch('/api/v1/workspaces/', {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ name: wsName })
      });
      if (res.status === 401) { handleLogout(); return; }
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error ${res.status}`);
      }
      const newWs = await res.json();
      setWorkspaces(prev => [...prev, newWs]);
      setActiveWorkspace(newWs);
      setChats([]);
      setActiveChatId(null);
      setMessages([]);  // the start page with suggestions
      setActiveView('chat');
    } catch (err) {
      console.error('Error creating workspace:', err);
      setWsError(err.message);
    } finally {
      setWsLoading(false);
    }
  };

  const handleSelectWorkspace = (ws) => {
    // Stop any ongoing stream before switching workspaces
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setActiveWorkspace(ws);
    setActiveView('chat');
    setChatSearchQuery('');
  };

  // A new user starts in a workspace "My documents" instead of a page that asks to create one.
  const autoWorkspaceRef = useRef(false);
  useEffect(() => {
    if (!hasFetchedWorkspaces || !token || workspaces.length > 0 || autoWorkspaceRef.current) return;
    autoWorkspaceRef.current = true;
    handleNewWorkspace(t('My documents'));
  }, [hasFetchedWorkspaces, token, workspaces.length]);

  // ── Not logged in ──
  if (!token) {
    return <LoginSignup onLoginSuccess={(newToken) => setToken(newToken)} />;
  }

  // ── Onboarding ──
  if (!onboardingDone) {
    return <OnboardingWizard token={token} onComplete={() => {
      localStorage.setItem('starkllm_onboarding_done', 'true');
      setOnboardingDone(true);
    }} />;
  }

  // ── Connection Loading state ──
  if (token && (loadingWorkspaces || !hasFetchedWorkspaces) && !workspacesError && workspaces.length === 0) {
    return (
      <div style={{
        display: 'flex', width: '100vw', height: '100vh',
        alignItems: 'center', justifyContent: 'center',
        flexDirection: 'column', gap: '1.5rem',
        background: 'var(--bg-primary)'
      }}>
        <KnotSpinner size={112} />
        <h3 style={{ color: 'var(--text-primary)', fontWeight: 700, fontSize: '1.4rem' }}>{t('Connecting to StarkLLM backend...')}</h3>
        <p style={{ color: 'var(--text-secondary)', fontSize: '1rem', fontWeight: 500 }}>{t('Please wait a moment while components load.')}</p>
      </div>
    );
  }

  // ── Connection Error state ──
  if (token && workspacesError && workspaces.length === 0) {
    return (
      <div style={{
        display: 'flex', width: '100vw', height: '100vh',
        alignItems: 'center', justifyContent: 'center',
        flexDirection: 'column', gap: '1.5rem',
        background: 'var(--bg-primary)'
      }}>
        <BrandLogo alt="StarkLLM" style={{ width: 112, height: 'auto', marginBottom: 12 }} />
        <h3 style={{ color: 'var(--danger)', fontWeight: 700, fontSize: '1.4rem' }}>{t('Connection Failed')}</h3>
        <p style={{ color: 'var(--text-secondary)', fontSize: '1rem', textAlign: 'center', maxWidth: 400, lineHeight: 1.6, padding: '0 1rem' }}>
          {workspacesError}
        </p>
        <div style={{ display: 'flex', gap: '12px', marginTop: 12 }}>
          <button onClick={() => fetchWorkspaces(0)} className="btn-primary" style={{ padding: '12px 24px', fontSize: '0.95rem', fontWeight: 600 }}>
            {t('Retry Connection')}
          </button>
          <button onClick={handleLogout} className="btn-secondary" style={{ padding: '12px 24px', fontSize: '0.95rem', fontWeight: 600 }}>
            {t('Logout')}
          </button>
        </div>
      </div>
    );
  }

  // ── No workspace (new user) ──
  // A new user gets a workspace "My documents" right away (see the effect above); this page only shows while it is
  // created, or with the reason when that failed.
  if (hasFetchedWorkspaces && !activeWorkspace && token && workspaces.length === 0 && activeView !== 'settings') {
    return (
      <div style={{
        display: 'flex', width: '100vw', height: '100vh',
        alignItems: 'center', justifyContent: 'center',
        flexDirection: 'column', gap: '1.25rem',
        background: 'var(--bg-primary)'
      }}>
        <BrandLogo alt="StarkLLM" style={{ width: 112, height: 'auto', marginBottom: 12 }} />
        <h2 style={{ color: 'var(--text-primary)', fontWeight: 700, fontSize: '1.75rem' }}>{t('Welcome to StarkLLM!')}</h2>
        {/* EU AI Act, Article 50(1): the user knows from the start that this is an AI */}
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', maxWidth: 520, textAlign: 'center', margin: 0 }}>
          {t('StarkLLM is an AI assistant. Its answers are generated by an AI model and can contain mistakes. Please check important information.')}
        </p>
        {!wsError ? (
          <p style={{ color: 'var(--text-secondary)', fontSize: '1rem' }}>{t('Getting your documents ready…')}</p>
        ) : (
          <>
            <p style={{ color: 'var(--danger)', background: 'rgba(239,68,68,0.1)', padding: '0.75rem 1.25rem', borderRadius: 8, fontSize: '0.95rem', fontWeight: 500, maxWidth: 520, textAlign: 'center' }}>
              {t('StarkLLM could not prepare your documents space: {error}', { error: wsError })}
            </p>
            <button
              onClick={() => handleNewWorkspace(t('My documents'))}
              disabled={wsLoading}
              className="btn-primary"
              style={{ fontSize: '0.95rem', padding: '12px 24px', fontWeight: 600 }}
            >
              {wsLoading ? t('Creating…') : t('Try again')}
            </button>
          </>
        )}
        {username !== 'local' && (
          <button onClick={handleLogout} className="btn-secondary" style={{ fontSize: '0.9rem', padding: '10px 20px', fontWeight: 600 }}>
            {t('Logout')}
          </button>
        )}
      </div>
    );
  }

  // ── Main app layout ──
  return (
    <div style={{ display: 'flex', width: '100vw', height: '100vh', overflow: 'hidden' }}>
      {/* WCAG 2.4.1: the first Tab stop jumps past the sidebar to the page */}
      <a
        href="#main-content"
        className="skip-link"
        onClick={(e) => { e.preventDefault(); document.getElementById('main-content')?.focus(); }}
      >
        {t('Skip to content')}
      </a>
      <Sidebar
        workspaces={workspaces}
        activeWorkspace={activeWorkspace}
        onSelectWorkspace={handleSelectWorkspace}
        onNewWorkspace={openNewWorkspaceModal}
        onOpenHousehold={() => setShowHousehold(true)}
        householdInvites={householdInvites}
        activeView={activeView}
        onViewChange={setActiveView}
        inboxCount={inboxCount}
        bankDue={bankDue}
        onLogout={handleLogout}
        username={username}
        token={token}
        chats={chats}
        activeChatId={activeChatId}
        onSelectChat={handleSelectChat}
        onNewChat={handleNewChat}
        onDeleteChat={handleDeleteChat}
        onRenameChat={handleRenameChat}
        onPinChat={handlePinChat}
        chatSearchQuery={chatSearchQuery}
        setChatSearchQuery={setChatSearchQuery}
        workspaceDocs={workspaceDocs}
        onDeleteDocument={handleDeleteDocument}
        onManageDocuments={() => setShowDocManager(true)}
        onManageMemories={() => setShowMemoryManager(true)}
        onGlobalSearch={() => setShowGlobalSearch(true)}
        chatFolders={chatFolders}
        onCreateFolder={handleCreateFolder}
        onRenameFolder={handleRenameFolder}
        onDeleteFolder={handleDeleteFolder}
        onMoveChat={handleMoveChat}
        currentModel={currentModel}
        onOpenModelHub={() => setShowModelHub(true)}
        onOpenStudio={() => setShowStudio(true)}
      />

      {/* Main content */}
      <main id="main-content" tabIndex={-1} className="app-main">
      {/* the top bar with the privacy switch, above every page */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0, overflow: 'hidden' }}>
      <PrivacyBar token={token} level={privacyLevel} />
      <div style={{ flex: 1, display: 'flex', minWidth: 0, minHeight: 0, overflow: 'hidden' }}>
      <ErrorBoundary>
        {activeView === 'dashboard' && (
          <Dashboard
            token={token}
            username={username}
            workspaces={workspaces}
            onNewWorkspace={openNewWorkspaceModal}
            onViewChange={setActiveView}
            onSelectWorkspace={handleSelectWorkspace}
            chats={chats}
            onSelectChat={handleSelectChat}
            onUpload={activeWorkspace ? handleFileUpload : null}
          />
        )}

        {activeView === 'inbox' && (
          <Inbox token={token} onViewChange={setActiveView} onCountChange={setInboxCount} workspace={activeWorkspace} includeKb={useKb} />
        )}

        {activeView === 'bank' && (
          <DocumentBank token={token} draft={bankDraft}
            onDraftDone={(removed) => { setBankDraft(null); if (removed && activeWorkspace) startDocPolling(activeWorkspace.id); }}
            onOpenSettings={(section) => { setSettingsSection(section); setSettingsKey((k) => k + 1); setActiveView('settings'); }}
            onChanged={(status) => setBankDue((status.reminders || []).length)} />
        )}

        {activeView === 'knowledge-base' && (
          <KnowledgeBase token={token} />
        )}

        {activeView === 'settings' && (
          <Settings key={settingsKey} section={settingsSection} token={token} onSession={(t2) => { localStorage.setItem('token', t2); setToken(t2); }} username={username} activeWorkspace={activeWorkspace} currentModel={currentModel} />
        )}

        {activeView === 'chat' && (
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
            <OfflineBanner offline={offline} level={privacyLevel} />
            {webTaskBridge() && (
              <WebTaskBanner task={webTaskBusy} stray={strayWebTask} activeChatId={activeChatId}
                onOpen={(chatId) => loadChat(chatId)} onStop={handleStopWebTaskElsewhere} />
            )}
            {webTaskBridge() && (
              <WebTaskModelHint model={currentModel} onUse={chooseModel}
                active={useWebTask && !offline && !busy && (localStorage.getItem('llm_provider') || 'ollama') === 'ollama'} />
            )}
            <HealthBanner token={token} />
            <ChatArea 
              messages={messages} 
              isGenerating={busy}
              onRegenerate={handleRegenerateMessage}
              onEdit={handleEditMessage}
              onExport={handleExportChat}
              onExportAnswer={handleExportAnswer}
              onKeepCompared={handleKeepCompared}
              onSummarize={activeChatId ? handleSummarizeChat : null}
              onRetryMessage={handleSendMessage}
              onSelectStarter={handleSendMessage}
              workspaceId={activeWorkspace?.id}
              chatId={activeChatId}
              onOpenMemory={() => setShowMemoryManager(true)}
              onUpload={handleFileUpload}
              newestDocument={[...workspaceDocs].filter(d => d.status === 'indexed').sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0]?.filename}
              token={token}
              webTaskActions={webTaskBridge() ? {
                onReply: handleWebTaskReply,
                onShowWindow: () => webTaskBridge().showWindow(),
                onPause: () => webTaskBridge().pause(),
                onResume: () => webTaskBridge().resume(),
                onSavePage: handleSaveWebTaskPage,
                onSaveTask: handleSaveWebTaskTemplate,
                onUndo: handleUndoTerminal,
                onRetryWith: busy || offline ? null : (task, model) => { chooseModel(model); handleWebTask(task.fullTask || task.task, { model }); },
                // Settings > Privacy & network, at "Local tools on this PC" (PrivacyPanel.jsx): it opens the page, no more
                onOpenLocalTools: () => {
                  try { sessionStorage.setItem('starkllm_privacy_focus', 'local-tools'); } catch { /* the page opens at its top */ }
                  setSettingsSection('privacy'); setSettingsKey((k) => k + 1); setActiveView('settings');
                },
                onSchedule: async (task, rule, signedIn) => {
                  const b = webTaskBridge();
                  if (!b || !b.schedules) return false;
                  const r = await b.schedules.add({ task, rule, signedIn, model: currentModel, language: language(), workspaceId: activeWorkspace && activeWorkspace.id });
                  return Boolean(r && r.ok);
                },
              } : null}
            />
            <InputBar 
              onSendImage={handleImageQuestion}
              imageFollowUp={imageFollowUp && String(imageFollowUp.chatId) === String(activeChatId) ? imageFollowUp.name || 'image.png' : ''}
              onClearImageFollowUp={() => setImageFollowUp(null)}
              compareModel={compareModel}
              onSetCompareModel={setCompareModel}
              comparePicking={comparePicking}
              onSetComparePicking={setComparePicking}
              onSendMessage={handleSendMessage} 
              onFileUpload={handleFileUpload}
              useKb={useKb}
              onToggleKb={() => setUseKb(!useKb)}
              useWebSearch={useWebSearch && !offline}
              offline={offline}
              onToggleWebSearch={() => setUseWebSearch(!useWebSearch)}
              webTaskAvailable={Boolean(webTaskBridge())}
              useWebTask={useWebTask && !offline}
              onToggleWebTask={() => { const next = toggledWebTask({ useWebTask, useTerminal }); setUseWebTask(next.useWebTask); setUseTerminal(next.useTerminal); }}
              terminalFolder={webTaskBridge() ? terminalFolder : null}
              useTerminal={useTerminal}
              onToggleTerminal={() => setUseTerminal(!useTerminal)}
              onChooseTerminalFolder={handleChooseTerminalFolder}
              onClearTerminalFolder={() => setTerminalFolder(null)}
              cloudHost={currentCloudHost()}
              onOpenSettings={() => setActiveView('settings')}
              isGenerating={busy}
              onStopGeneration={handleStopGeneration}
              token={token}
              activeWorkspace={activeWorkspace}
              onOpenKbSettings={() => setShowKbModal(true)}
            />
          </div>
        )}
      </ErrorBoundary>
      </div>
      </div>
      </main>

      {activeView !== 'bank' && (
        <DocbankOffer offer={bankOffer}
          onYes={() => { setBankDraft(bankOffer); setBankOffer(null); setActiveView('bank'); }}
          onNo={() => setBankOffer(null)}
          onOtherKind={() => { setBankDraft({ ...bankOffer, suggestion: {} }); setBankOffer(null); setActiveView('bank'); }}
          onNever={() => {
            fetch('/api/v1/docbank/settings', { method: 'PUT', headers: getHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ mute_kind: bankOffer.suggestion.kind }) }).catch(() => { /* asked again next time */ });
            setBankOffer(null);
          }} />
      )}

      <HouseholdModal
        isOpen={showHousehold}
        onClose={() => setShowHousehold(false)}
        token={token}
        onChanged={() => { fetchWorkspaces(0); fetchHouseholdInvites(); }}
      />

      <WorkspaceKBModal
        isOpen={showKbModal}
        onClose={() => setShowKbModal(false)}
        activeWorkspace={activeWorkspace}
        token={token}
        onWorkspaceUpdated={(updatedWs) => {
          setActiveWorkspace(updatedWs);
          setWorkspaces(prev => prev.map(w => w.id === updatedWs.id ? updatedWs : w));
        }}
      />

      {/* Workspace name modal */}
      {showWsModal && (
        <WorkspaceNameModal
          value={newWsName}
          onChange={setNewWsName}
          onConfirm={() => handleNewWorkspace(newWsName)}
          onCancel={() => setShowWsModal(false)}
          inputRef={wsNameInputRef}
        />
      )}

      {/* Document Manager Modal */}
      {showDocManager && activeWorkspace && (
        <DocumentManager
          isOpen={showDocManager}
          onClose={() => setShowDocManager(false)}
          workspaceId={activeWorkspace.id}
          documents={workspaceDocs}
          onDeleteDocument={handleDeleteDocument}
          onUpload={handleFileUpload}
          onDocumentsChanged={() => { fetchWorkspaceDocs(activeWorkspace.id); startDocPolling(activeWorkspace.id); }}
          token={token}
        />
      )}

      {/* Memory Manager Modal */}
      {showMemoryManager && activeWorkspace && (
        <MemoryManager
          workspace={activeWorkspace}
          token={token}
          onClose={() => setShowMemoryManager(false)}
        />
      )}

      {/* Global Search & Command Palette Modal */}
      {showGlobalSearch && (
        <GlobalSearch
          token={token}
          workspaces={workspaces}
          activeWorkspace={activeWorkspace}
          chats={chats}
          currentModel={currentModel}
          onClose={() => setShowGlobalSearch(false)}
          onNavigate={handleNavigateFromSearch}
          onNewChat={() => {
            setShowGlobalSearch(false);
            handleNewChat();
          }}
          onSelectWorkspace={(ws) => {
            setShowGlobalSearch(false);
            handleSelectWorkspace(ws);
          }}
          onOpenSettings={() => {
            setShowGlobalSearch(false);
            setActiveView('settings');
          }}
          onOpenDocuments={() => {
            setShowGlobalSearch(false);
            setShowDocManager(true);
          }}
          onOpenModelHub={() => {
            setShowGlobalSearch(false);
            setShowModelHub(true);
          }}
          onOpenPromptTemplates={() => {
            setShowGlobalSearch(false);
            setActiveView('settings');
          }}
          onOpenMemoryManager={() => {
            setShowGlobalSearch(false);
            setShowMemoryManager(true);
          }}
          onOpenKnowledgeBase={() => {
            setShowGlobalSearch(false);
            setActiveView('knowledge-base');
          }}
          onClearChat={() => {
            setShowGlobalSearch(false);
            setMessages([{ role: 'assistant', content: t('Chat reset. What would you like to explore next?') }]);
          }}
        />
      )}

      {/* Chat Summary Modal */}
      {showSummaryModal && (
        <SummaryModal
          chatTitle={summaryChatTitle}
          summary={summaryText}
          loading={summaryLoading}
          error={summaryError}
          onClose={() => setShowSummaryModal(false)}
          onCopy={handleCopySummary}
          copied={summaryCopied}
        />
      )}

      {/* StarkLLM Model Hub Modal */}
      <ModelHubModal
        isOpen={showModelHub}
        onClose={() => setShowModelHub(false)}
        token={token}
        currentModel={currentModel}
        onModelSelect={chooseModel}
      />

      {/* AI Studio Modal - Offline Document Synthesis */}
      <StudioModal
        isOpen={showStudio}
        onClose={() => setShowStudio(false)}
        workspaceId={activeWorkspace?.id}
        token={token}
        selectedModel={currentModel}
      />

      {/* A side question about a selected text: beside the chat, never part of it (components/SideQuestion.jsx) */}
      <SideQuestion token={token} workspaceId={activeWorkspace?.id} chatId={activeChatId} chatVisible={activeView === 'chat'} messages={messages} model={currentModel} />
    </div>
  );
}

// ── Workspace Name Modal ──────────────────────────────────────────────
function WorkspaceNameModal({ value, onChange, onConfirm, onCancel, inputRef }) {
  const handleKey = (e) => {
    if (e.key === 'Enter') onConfirm();
    if (e.key === 'Escape') onCancel();
  };

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 9999,
      background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(4px)',
      display: 'flex', alignItems: 'center', justifyContent: 'center'
    }}>
      <DialogBox onClose={onCancel} labelledBy="dlg-newws-title" style={{
        background: 'var(--bg-secondary)',
        border: '1px solid var(--border-color)',
        borderRadius: 14,
        padding: '2rem',
        width: 380,
        display: 'flex',
        flexDirection: 'column',
        gap: '1rem',
        boxShadow: '0 24px 80px rgba(0,0,0,0.5)'
      }}>
        <h2 id="dlg-newws-title" style={{ margin: 0, color: 'var(--text-primary)', fontWeight: 700, fontSize: '1.17rem' }}>{t('New Workspace')}</h2>
        <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
          {t('Give your workspace a name to get started.')}
        </p>
        <input
          ref={inputRef}
          type="text"
          placeholder={t('e.g. Research, Work, Personal…')}
          aria-label={t('Workspace name')}
          value={value}
          onChange={e => onChange(e.target.value)}
          onKeyDown={handleKey}
          style={{
            padding: '0.65rem 1rem',
            background: 'var(--bg-primary)',
            border: '1px solid var(--border-color)',
            borderRadius: 8,
            color: 'var(--text-primary)',
            fontSize: '0.9rem',
            outline: 'none',
          }}
        />
        <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end' }}>
          <button
            onClick={onCancel}
            style={{
              padding: '0.5rem 1.1rem',
              background: 'transparent',
              border: '1px solid var(--border-color)',
              borderRadius: 8,
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              fontSize: '0.875rem'
            }}
          >
            {t('Cancel')}
          </button>
          <button
            onClick={onConfirm}
            className="btn-primary"
            style={{ padding: '0.5rem 1.3rem', fontSize: '0.875rem' }}
          >
            {t('Create')}
          </button>
        </div>
      </DialogBox>
    </div>
  );
}

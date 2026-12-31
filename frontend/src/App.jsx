import { forgetSession, keyForRequest, moveOldKey } from './utils/cloudKey';
import { endSession } from './utils/endSession';
import React, { useState, useEffect, useRef } from 'react';
import { withInterruptedNotes } from './utils/interrupted';
import { createUnsent, sendProblem, withUnsent, withoutUnsent } from './utils/sendProblem';
import { tellReady, useAnswerNotice } from './hooks/useAnswerNotice';
import { freshUploadIds } from './utils/freshUploads';
import { createAnswers, cutFrom, newTurnId, patchTurn, questionTurn, stopOnEngine, STOPPED_MARK, withoutTurn, withQuestionId, withRunningAnswer } from './utils/chatTurn';
import { markN8nClaim } from './utils/n8nClaim';
import { freeWorkspaceName } from './utils/workspaceNames';
import { searchChats, shownWorkspaceName, withShownNames } from './utils/givenNames';
import { CHAT_LIST_MS, keepIfSame } from './utils/chatListPoll';
import { withReports } from './utils/reportSync';

import { chatToOpen, lastPlace, savePlace, workspaceToOpen } from './utils/lastPlace';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import SideQuestion from './components/SideQuestion';
import InputBar from './components/InputBar';
import LoginSignup from './components/LoginSignup';
import { renewSession } from './utils/renewSession';
import { createSessionEnd } from './utils/sessionEnd';
import KnowledgeBase from './components/KnowledgeBase';
import ConnectionsDirectory from './components/ConnectionsDirectory';
import Dashboard from './components/Dashboard';
import Inbox from './components/Inbox';
import Settings from './components/Settings';
import ErrorBoundary from './components/ErrorBoundary';
import WorkspaceNameModal from './components/WorkspaceNameModal';
import { Connecting, ConnectionFailed, FirstWorkspace } from './components/StartScreens';
import DocumentManager from './components/DocumentManager';
import MemoryManager from './components/MemoryManager';
import { parseMemoryHeader, memorySources } from './utils/memory';
import GlobalSearch from './components/GlobalSearch';
import SummaryModal from './components/SummaryModal';
import WorkspaceKBModal from './components/WorkspaceKBModal';
import HouseholdModal from './components/HouseholdModal';
import Trash from './components/Trash';
import HealthBanner from './components/HealthBanner';
import OfflineBanner from './components/OfflineBanner';
import EngineRestartLine from './components/EngineRestartLine';
import { PrivacyBar, usePrivacyLevel } from './components/PrivacySwitch';
import { installClipboardGuard } from './utils/privacyLevel';
import WebTaskBanner from './components/WebTaskBanner';
import WebTaskModelHint from './components/WebTaskModelHint';
import ModelLanguageHint from './components/ModelLanguageHint';
import ToolModelHint from './components/ToolModelHint';
import { toolModelOf } from './utils/toolModel';
import { toolModelText } from './utils/modelLanguageText';
import OnboardingWizard from './components/OnboardingWizard';
import HelpCentre from './components/HelpCentre';
import GuidedTour from './components/GuidedTour';
import { HELP_EVENT, TOUR_EVENT } from './utils/help';
import { helpTopicOf } from './utils/helpArticles';
import { markTourPending, tourDue, tourClosed } from './utils/tour';
import { startWelcome, tourEndedForLucy } from './utils/lucy';
import ModelHubModal from './components/ModelHubModal';
import StudioModal from './components/StudioModal';
import { useToast } from './components/Toast';
import { usePhotoCoach } from './components/PhotoCoach';
import { useChatFolders } from './hooks/useChatFolders';
import { useInstalledModel } from './hooks/useInstalledModel';
import { placeOf } from './utils/modelPlace';
import { saveChatModel } from './utils/accountModel';
import { useDraftKeeper } from './hooks/useDraft';
import { useTemporaryChat } from './hooks/useTemporaryChat';
import { draftKey, drafts } from './utils/drafts';
import { useChatSummary } from './hooks/useChatSummary';
import { useChatRewind } from './hooks/useChatRewind';
import { chatExportActions } from './utils/chatExportActions';
import { useSiteOffers } from './hooks/useSiteOffers';
import { searchProblem } from './utils/openSite';
import { webTaskEndText, webTaskFactParts, modelNoToolsText, smallModelQuestion } from './utils/webTaskText';
import { webSourcesOf } from './utils/citedSources';
import { deliverSearchKey, forgetSearchSession, webServiceOf } from './utils/searchKey';
import { engineSpeed, estimatedSpeed } from './utils/speedStats';
import { streamAnswer, loadingWatch } from './utils/streamStatus';
import { streamPace } from './utils/streamPace';
import { endedTooSlow, slowNote } from './utils/slowAnswer';
import { UI_LOCALE, list } from './utils/locale';
import { sizeText } from './utils/modelFit';
import { mcpBridge } from './utils/mcpBridge';
import { connectionsBridge } from './utils/connections';
import OpenWith from './components/OpenWith';
import { currentCloudHost } from './utils/cloud';
import { isUploadable, isRecording } from './utils/uploadTypes';
import { serverDate } from './utils/time';
import { isolate } from './utils/bidi';
import { Menu, X } from 'lucide-react';
import { pagesLeftOut } from './utils/pagesLeftOut';
import { t, tIn, language, calendar, LANGUAGES } from './i18n';
import { syncKeptLanguage } from './utils/keptLanguage';
import { tellReadingLanguage } from './utils/readingLanguage';
import { indexingError } from './utils/indexingError';
import { engineText } from './utils/engineTexts';
import { moveToTrash, useTrashChanged } from './utils/trash';
import { initialWebTask, reduceWebTask, replying as webTaskReplying, replied as webTaskReplied, webTaskBridge, previousWebTask, WEB_TASK_TAG, selfContainedTask, withLiveTask, isUntitledChat, chatTitleOf, chatRoute, toggledWebTask, busyHere, WEB_TASK_STOP_GRACE_MS, isEventOf, isTerminalTask, createNewChat, terminalEnabled, asksForWebTask } from './utils/webTask';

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
  useDraftKeeper({ token, username, workspaceId: activeWorkspace?.id, chatId: activeChatId }); // unsent text, per chat
  // the chosen language is kept by the engine too: a page whose storage is empty (new address) gets it back
  useEffect(() => { syncKeptLanguage(token, { codes: LANGUAGES.map((l) => l.code), current: language() }); }, [token]);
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
      } catch { /* the number stays as it was */ }
    };
    loadCount();
    const timer = setInterval(loadCount, 30000);
    return () => clearInterval(timer);
  }, [token]);
  // the settings page to open (a notice's "Details" opens Settings > Letters from a folder)
  const [settingsSection, setSettingsSection] = useState(null);
  const [settingsShown, setSettingsShown] = useState(null);  // the settings page on screen (its help topic)
  // the help centre (null: closed; '' the list; 'chat#ask' an article) and the guided tour (2.8.1)
  const [helpTopic, setHelpTopic] = useState(null);
  const [tourOpen, setTourOpen] = useState(false);
  const pageHelpRef = useRef('');  // the article of the page on screen (F1)
  const viewBeforeSettings = useRef('dashboard');   // "Back to StarkLLM" in Settings returns there
  useEffect(() => { if (activeView !== 'settings') { setSettingsSection(null); viewBeforeSettings.current = activeView; } }, [activeView]);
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
      } catch { /* tried again shortly */ }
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
  // the folder is kept per workspace; the terminal is on only while turned on here and in Settings (terminalSetting.js)
  const [terminalFolder, setTerminalFolderState] = useState(null);
  const [terminalOn, setUseTerminal] = useState(false); const useTerminal = terminalOn && terminalEnabled();
  const terminalFolderKey = (wsId) => `webtask_folder_${wsId || 0}`;
  const terminalWsRef = useRef(0);
  const setTerminalFolder = (f) => {
    setTerminalFolderState(f);
    if (!f) setUseTerminal(false);
    try { const k = terminalFolderKey(terminalWsRef.current); if (f) localStorage.setItem(k, JSON.stringify(f)); else localStorage.removeItem(k); } catch { /* private window */ }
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
  const [modelPlace, setModelPlace] = useState('unknown');   // 'cloud': the chat's model runs on Ollama's servers
  const [modelPlaces, setModelPlaces] = useState({});        // { name: place } of the installed models, as the engine said
  const [placesKnown, setPlacesKnown] = useState(false);     // the engine has said it (before, 'unknown' means "not asked yet")

  // Generation state (for stop button)
  const [, setAnswersChanged] = useState(0);
  // which chat is on the screen: changes with every chat that is opened (an answer goes on in its own)
  const viewRef = useRef(0);
  const activeWorkspaceRef = useRef(null);
  activeWorkspaceRef.current = activeWorkspace;
  const docPollingRef = useRef(null); // interval ref for document status polling

  // a narrow window: the sidebar is open over the page; a chat or a dialog opened from it closes it
  const [navOpen, setNavOpen] = useState(false);
  const navButtonRef = useRef(null);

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

  // the key of an online AI service that an earlier version kept in this window goes to the key store (utils/cloudKey.js)
  useEffect(() => { moveOldKey(token); }, [token]);
  useEffect(() => { tellReadingLanguage(token, language()); }, [token]); // a first letter is read in it too

  const handleLogout = () => {
    savePlace(null);
    placeRef.current = {};
    // the phones paired with this account are no longer paired (Settings > Phone, desktop app only)
    let old = null;
    try { old = localStorage.getItem('token'); } catch { /* no storage */ }
    if (old) { forgetSession(old); forgetSearchSession(old); endSession(old, window.starkllmDesktop?.phoneLink); }
    unsentRef.current.clear();
    sessionEndRef.current.forget();
    answers.all().forEach((a) => answers.stop(a));
    leaveChat();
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

  // The engine refused the session of this page (401): a new one, or the sign-in page; a question on its way goes back
  // into the message box (utils/sessionEnd.js). Signing out by hand never comes here.
  const sessionEndRef = useRef(null);
  if (!sessionEndRef.current) {
    const here = () => ({ workspaceId: activeWorkspaceRef.current?.id, chatId: activeChatIdRef.current });
    sessionEndRef.current = createSessionEnd({
      stored: () => { try { return localStorage.getItem('token'); } catch { return null; } },
      renew: renewSession,
      signIn: setToken,
      signOut: () => { const place = here(); handleLogout(); placeRef.current = place; }, // the same chat after signing in
      waiting: () => answers.all().filter((a) => a.asked && !a.received).map((a) => Object.assign(a.asked, { chatId: a.chatId })),
      typed: () => { const d = drafts.get(draftKey(here().workspaceId, here().chatId)); return { text: d.text, file: d.image && d.image.file, ...here() }; },
      tell: ({ upload }) => toast.warning(upload ? notUploaded(upload) : t('Your question was not sent because your session had ended. As soon as you are signed in, it is in the message box again.'), 20000),
      drafts,
      boxOf: draftKey,
    });
  }
  const sessionEnded = (lost) => sessionEndRef.current.ended(token, lost);
  const notUploaded = (name) => t('{name} was not uploaded because your session had ended. Please add the file again as soon as you are signed in.', { name: isolate(name) });

  // ── The answer being written (utils/chatTurn.js) ──
  const headersRef = useRef(getHeaders);
  headersRef.current = getHeaders;
  const answersRef = useRef(null);
  if (!answersRef.current) {
    answersRef.current = createAnswers({
      stop: (answer) => stopOnEngine(answer, { fetch: (...a) => fetch(...a), headers: headersRef.current() }),
      onStopped: (answer, stored) => {
        setMessages(prev => patchTurn(withQuestionId(prev, answer.turnId, stored && stored.question_id), answer.turnId, m => ({
          status: answer.tooSlow ? 'slow' : 'stopped', tooSlow: Boolean(answer.tooSlow),
          content: (stored && stored.content) || [answer.text, answer.note].filter(Boolean).join('\n\n') || (m.compare ? m.content : STOPPED_MARK),
        })));
        // stopped before the page knew the new chat: the next question belongs into it
        if (stored && stored.chat_id && !answer.chatId) showChatOf(answer, stored.chat_id);
      },
      onChange: () => setAnswersChanged(n => n + 1),
      onEnd: (answer) => tellReady(answer), // a notice of the computer, when it took long
    });
  }
  const answers = answersRef.current;
  const place = () => ({ chatId: activeChatIdRef.current, view: viewRef.current });
  const answerHere = answers.here({ chatId: activeChatId, view: viewRef.current });
  const isGenerating = Boolean(answerHere);
  // another chat is opened: what is being written goes on in its own
  const leaveChat = () => { viewRef.current += 1; return viewRef.current; };
  // the chat of an answer became known; it is the open chat only while the user is still there
  function showChatOf(answer, chatId) {
    answer.chatId = chatId;
    if (answer.view === viewRef.current && !activeChatIdRef.current) {
      activeChatIdRef.current = chatId;
      setActiveChatId(chatId);
    }
    if (answer.workspaceId && activeWorkspaceRef.current && activeWorkspaceRef.current.id === answer.workspaceId) refreshChatList(answer.workspaceId).catch(() => {});
  }
  // questions that never reached the engine (C02), per chat
  const unsentRef = useRef(null);
  if (!unsentRef.current) unsentRef.current = createUnsent();
  const unsentNote = () => t('Your question was not sent: the StarkLLM engine does not answer. It is kept here; try again in a moment.');
  // Stop of the answer on the screen
  const stopAnswer = () => answers.stop(answers.here(place()));
  // Stop of the answers written in other chats: the model works on one after the other, so a question here waits for them
  const stopOtherAnswers = () => { const here = answers.here(place()); answers.all().filter((a) => a !== here).forEach((a) => answers.stop(a)); };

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
  } = useChatSummary({ getHeaders, handleLogout: sessionEnded, chats, activeChatId });

  // ── Help: the "?" buttons and Help > "Start the tour again" (utils/help.js) ──
  useEffect(() => {
    const onHelp = (e) => { setTourOpen(false); setHelpTopic((e.detail && e.detail.topic) || ''); };
    const onTour = () => { setHelpTopic(null); setTourOpen(true); };
    window.addEventListener(HELP_EVENT, onHelp);
    window.addEventListener(TOUR_EVENT, onTour);
    return () => { window.removeEventListener(HELP_EVENT, onHelp); window.removeEventListener(TOUR_EVENT, onTour); };
  }, []);

  // ── Ctrl+K global search shortcut ──
  useEffect(() => {
    const handler = (e) => {
      if (e.key === 'F1' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        // F1: the help of the page on screen (a "?" in a dialog opens that dialog's article)
        e.preventDefault();
        setTourOpen(false);
        setHelpTopic((open) => (open === null ? pageHelpRef.current : open));
        return;
      }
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
      try { window.starkllmDesktop?.phoneLink?.setUserSession?.(token); } catch { /* not the desktop app */ }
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
    } catch {}
  };

  useInstalledModel({
    token, model: currentModel, hubOpen: showModelHub, getHeaders, onPlace: setModelPlace, onPlaces: (places) => { setModelPlaces(places); setPlacesKnown(true); },
    onReplace: (wanted, model) => {
      setCurrentModel(model);
      toast.info(t('The AI model {wanted} is not installed. {model} is used instead, the best installed model for this computer.', { wanted: isolate(wanted), model: isolate(model) }), 12000);
    },
  });

  const fetchHouseholdInvites = async () => {
    try {
      const res = await fetch('/api/v1/household', { headers: getHeaders() });
      if (res.ok) setHouseholdInvites(((await res.json()).invitations || []).length);
    } catch { /* the engine is still starting */ }
  };

  const fetchWorkspaces = async (retryCount = 0) => {
    setLoadingWorkspaces(true);
    setWorkspacesError(null);
    try {
      const res = await fetch('/api/v1/workspaces/', { headers: getHeaders() });
      if (res.status === 401) { sessionEnded(); return; }   // still loading: the new session loads them, or the sign-in page is shown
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
      const data = withShownNames(await res.json(), t);
      setWorkspaces(data);
      setActiveWorkspace(prev => workspaceToOpen(data, prev, placeRef.current));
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
      if (res.status === 401) { sessionEnded(); return; }
      if (!res.ok) return;
      const data = await res.json();
      setChats(data);
      if (data.length > 0) {
        // the chat that was open before a reload, else the most recent one
        const chatId = chatToOpen(data, workspaceId, placeRef.current.chatId ? placeRef.current : { workspaceId, chatId: activeChatIdRef.current });
        placeRef.current = {};
        await loadChat(chatId);
        const chatIds = data.map((c) => c.id);
        sessionEndRef.current.opened({ session: token, workspaceId, chatIds, chatId: chatIds.includes(activeChatIdRef.current) ? activeChatIdRef.current : chatId });
      } else {
        setActiveChatId(null);
        setMessages(withUnsent([], unsentRef.current.get(null, workspaceId), unsentNote()));  // the start page with suggestions
        sessionEndRef.current.opened({ session: token, workspaceId, chatIds: [], chatId: null });
      }
    } catch (err) {
      console.error('Error fetching chats:', err);
    }
  };

  const refreshChatList = async (workspaceId) => {
    try {
      const query = chatSearchQueryRef.current || '';
      const data = await searchChats(query, t, async (q) => {
        const qs = q.trim() ? `?q=${encodeURIComponent(q)}` : '';
        const res = await fetch(`/api/v1/chat/sessions/${workspaceId}${qs}`, { headers: getHeaders() });
        if (res.status === 401) sessionEnded();
        return res.ok ? res.json() : null;
      });
      if (data) setChats((shown) => keepIfSame(shown, data));
    } catch (err) {
      console.error('Error refreshing chat list:', err);
    }
  };

  // the open chat takes over report marks set or taken back on the phone (utils/reportSync.js)
  const refreshReports = async () => {
    const chatId = activeChatIdRef.current;
    if (!chatId) return;
    try {
      const res = await fetch(`/api/v1/chat/session/${chatId}`, { headers: getHeaders() });
      const data = res.ok ? await res.json() : null;
      if (data && activeChatIdRef.current === chatId) setMessages(prev => withReports(prev, data.messages));
    } catch { /* the next round reads again */ }
  };

  // a chat started on the phone shows up without a reload (utils/chatListPoll.js)
  useEffect(() => {
    if (!activeWorkspace || !token) return undefined;
    const timer = setInterval(() => { if (!document.hidden) { refreshChatList(activeWorkspace.id); refreshReports(); } }, CHAT_LIST_MS);
    return () => clearInterval(timer);
  }, [activeWorkspace?.id, token]);

  // Debounce search query changes
  useEffect(() => {
    if (!activeWorkspace) return;
    const timeoutId = setTimeout(() => {
      refreshChatList(activeWorkspace.id);
    }, 300);
    return () => clearTimeout(timeoutId);
  }, [chatSearchQuery, activeWorkspace]);

  const loadChat = async (chatId) => {
    const view = leaveChat();
    const there = { chatId, view };
    try {
      await answers.settled(there); // what was stopped is stored, so the chat is read with it
      const read = async () => {
        const res = await fetch(`/api/v1/chat/session/${chatId}`, { headers: getHeaders() });
        if (res.status === 401) { sessionEnded(); return null; }
        return res.ok ? res.json() : null;
      };
      const before = answers.here(there);
      let data = await read();
      if (data && before && !answers.here(there)) data = await read(); // its answer ended while it was read
      if (!data || view !== viewRef.current) return; // another chat was opened meanwhile
      activeChatIdRef.current = data.chat_id;
      setActiveChatId(data.chat_id);
      // another chat: the next question is no longer about the image of the chat before
      setImageFollowUp(null);
      // the running web task of this chat (also one that waits for the user's answer) comes back with its card
      const live = liveWebTaskRef.current;
      const withLive = (msgs) => withLiveTask(msgs, live, data.chat_id);
      const withRunning = (msgs) => withRunningAnswer(msgs, answers.here(there));
      setMessages(withRunning(withUnsent(withLive(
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
                photoCheck: m.sources.photo_check || [], photoUnsure: m.sources.photo_unsure || [], // figures read from a picture (utils/photoCheck.js)
                evidence: m.sources.evidence || null,
                warnings: m.sources.warnings || [],
                webSources: m.sources.web || [],
                webService: m.sources.web_service || null,
                cloudHost: m.sources.cloud || null,
                memorySources: memorySources(m.sources.memory),
                answerLanguage: m.sources.language || null, // the language of its notices (api/chat.py, notice_language)
                speedStats: engineSpeed(m.sources.speed) || undefined,
              } : m))
          : [] // a chat without messages shows the start page, like a new one
      ), unsentRef.current.get(data.chat_id), unsentNote())));
    } catch (err) {
      console.error('Error loading chat:', err);
    }
  };

  const refreshAnswerSources = async (chatId, answerText, turnId) => {
    if (!chatId) return;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const res = await fetch(`/api/v1/chat/session/${chatId}`, { headers: getHeaders() });
        if (!res.ok) return;
        const data = await res.json();
        const saved = (data.messages || []).filter(m => m.role === 'assistant' && (m.content || '').trim() === answerText.trim()).pop();
        // the model's own speed, kept with the answer (utils/speedStats.js), replaces the estimate
        const exact = saved && saved.sources && engineSpeed(saved.sources.speed);
        if (exact) setMessages(prev => patchTurn(prev, turnId, m => ((m.content || '').trim() !== answerText.trim() ? {} : { speedStats: exact })));
        if (saved && saved.sources && !saved.sources.used && saved.sources.photo_check) { // a question about an image
          setMessages(prev => patchTurn(prev, turnId, { photoCheck: saved.sources.photo_check }));
          return;
        }
        if (saved && saved.sources && saved.sources.used) {
          setMessages(prev => patchTurn(prev, turnId, m => ((m.content || '').trim() !== answerText.trim() ? {} : {
            wsSources: saved.sources.ws || [],
            kbSources: saved.sources.kb || [],
            evidence: saved.sources.evidence || m.evidence || null,
            sourcesUsed: true, photoCheck: saved.sources.photo_check || [], photoUnsure: saved.sources.photo_unsure || [],
            unverifiedQuotes: saved.sources.unverified_quotes || [], warnings: saved.sources.warnings || m.warnings || [],
          })));
          return;
        }
      } catch {
        return;
      }
      await new Promise(r => setTimeout(r, 400));
    }
  };

  const docsOf = useRef(null); // the workspace whose documents are shown
  docsOf.current = activeWorkspace?.id;
  const fetchWorkspaceDocs = async (workspaceId) => {
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}`, { headers: getHeaders() });
      if (res.status === 401) { sessionEnded(); return; }
      if (!res.ok) return;
      const data = await res.json();
      if (docsOf.current === workspaceId) setWorkspaceDocs(data); // not the answer for the workspace before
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
        if (docsOf.current !== workspaceId) return;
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
          : { role: 'system', docId: m.uploadId, content: [t('{name} is ready. Ask me about it.', { name: isolate(name) }), pagesLeftOut(d)].filter(Boolean).join(' ') };
      });
      return changed ? next : prev;
    });
  }, [workspaceDocs]);

  // Cleanup polling on unmount or when workspace changes
  useEffect(() => {
    return () => {
      if (docPollingRef.current) clearInterval(docPollingRef.current);
    };
  }, [activeWorkspace?.id]);

  // Letters also arrive without this window: from the phone, a watched folder, an e-mail. The list was read only when the
  // workspace changed, so Manage Documents did not show a letter that the inbox already had.
  useEffect(() => {
    if (!activeWorkspace || !token) return undefined;
    if (showDocManager) fetchWorkspaceDocs(activeWorkspace.id);
    const timer = setInterval(() => fetchWorkspaceDocs(activeWorkspace.id), 20000); // like the inbox
    return () => clearInterval(timer);
  }, [activeWorkspace?.id, token, showDocManager]);

  const {
    chatFolders,
    fetchChatFolders,
    handleCreateFolder,
    handleRenameFolder,
    handleDeleteFolder,
    handleMoveChat,
  } = useChatFolders({ getHeaders, handleLogout: sessionEnded, activeWorkspace, setChats });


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
        abort: () => {}, // the answer of the chat before goes on there
        onUnauthorized: sessionEnded,
        modes: { useWebTask: setUseWebTask, useTerminal: setUseTerminal, compareModel: setCompareModel, comparePicking: setComparePicking },
        onCreated: (newChat) => {
          leaveChat();
          setChats(prev => [newChat, ...prev]);
          activeChatIdRef.current = newChat.id;
          setActiveChatId(newChat.id);
          setImageFollowUp(null);
          setActiveView('chat');
          setMessages([]); // a new chat is empty: the start page, no greeting bubble (owner 14 Dec)
        },
      });
    } catch (err) {
      console.error('Error creating chat:', err);
    }
  };

  // a temporary chat (hooks/useTemporaryChat.js): the switch of the start page; leaving the chat removes it for good
  const temporary = useTemporaryChat({ token, getHeaders, workspaceId: activeWorkspace?.id, activeChatId, onUnauthorized: sessionEnded,
    onListChanged: () => { if (activeWorkspace) refreshChatList(activeWorkspace.id); },
    onOpened: (chat) => { leaveChat(); activeChatIdRef.current = chat.id; setActiveChatId(chat.id); setImageFollowUp(null); setMessages([]); } });

  // a chat or a document went into the trash, was deleted for good, or came back (components/Trash.jsx)
  const openBeforeTrash = useRef(null);
  useTrashChanged(({ kind, id, workspaceId, gone, forever }) => {
    if (kind === 'chat' && forever) drafts.forget(draftKey(null, id)); // in the trash the unsent text stays with its chat
    if (!activeWorkspace || (workspaceId && workspaceId !== activeWorkspace.id)) return;
    if (kind === 'document') {
      if (gone) setWorkspaceDocs(prev => prev.filter(d => d.id !== id));
      else { fetchWorkspaceDocs(activeWorkspace.id); startDocPolling(activeWorkspace.id); }
    } else if (kind === 'chat' && !gone) {
      refreshChatList(activeWorkspace.id);
      if (openBeforeTrash.current === id) loadChat(id);
    } else if (kind === 'chat') {
      const remaining = chats.filter(c => c.id !== id);
      setChats(prev => prev.filter(c => c.id !== id));
      openBeforeTrash.current = activeChatId === id ? id : null;
      if (activeChatId !== id) return;
      if (remaining.length > 0) loadChat(remaining[0].id);
      else { setActiveChatId(null); setMessages([]); }
    }
  });

  const handleRenameChat = async (chatId, newTitle) => {
    try {
      const res = await fetch(`/api/v1/chat/session/${chatId}`, {
        method: 'PATCH',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ title: newTitle })
      });
      if (res.status === 401) { sessionEnded(); return; }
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
      if (res.status === 401) { sessionEnded(); return; }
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

  // ── Web task: StarkLLM does the task on websites in its own browser, Lucy by StarkLLM (desktop app) ──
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

  // the model of the chat from now on (the Model Hub, Settings, and "Use {model}" in the hints and for web tasks). It is
  // saved to the account too, so help, letters and the other parts follow it. Settings saves it itself (saved: true).
  const chooseModel = (modelName, { saved = false } = {}) => {
    setCurrentModel(modelName);
    localStorage.setItem('default_model', modelName);
    if (!saved && token) saveChatModel(token, modelName).then((ok) => { if (!ok) toast.error(t('The setting could not be saved.')); });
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
    } catch {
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
      } catch { /* the task still runs; it gets its chat when it is saved */ }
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
      fail(t('Web tasks use a local AI model on this computer. Choose a local model (Ollama) in the model list.'));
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
      const startWith = { task: text, model: taskModel, language: language(), previous, folder: !retry && useTerminal && terminalFolder ? terminalFolder.folder : '', browser: (Boolean(retry) || useWebTask) && !offline, temporary: temporary.isTemporary };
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
        const toolModel = r && r.error === 'model-no-tools' ? await toolModelOf(taskModel, token) : null;
        const why = toolModel ? toolModelText(taskModel, toolModel) : r && r.error === 'folder' ? t('The project folder can no longer be used. Choose it again with Terminal.')
          : r && r.error === 'offline' ? t('StarkLLM is fully offline: web tasks are off.')
          : r && r.error === 'confidential' ? t('Confidential: web tasks and tasks in a project folder are off.')
          : r && r.error === 'busy' ? t('A web task is already running. Wait for it or stop it.')
          : r && r.error === 'cloud-model' ? t('This AI model does not run on this computer, so it is not used for this task. Choose a local model in the model list.')
          : r && r.error === 'model-unknown' ? t('Ollama did not say whether this AI model runs on this computer. Please check that Ollama is running, then try again.')
          : r && r.error === 'model-no-tools' ? modelNoToolsText(taskModel, r.installed)
            : t('The web task could not start.');
        fail(why);
        return;
      }
      if (r.id && !taskId) taskId = r.id;
      setStrayWebTask(false); // the desktop app took this task: nothing else runs there
      await ended;
      const pageLink = /^https?:\/\/\S+$/.test(state.url || '') ? `\n\n[${String(state.title || state.url).replace(/[[\]()<>*_`]/g, '').slice(0, 120) || state.url}](${state.url})` : '';
      // what the app itself found against the page: "incomplete answer" and "not confirmed" above the model's words (also
      // in the history), the rest under the answer, whatever the model wrote; in the language of the task (facts.lang)
      const { above, lines } = webTaskFactParts(state.facts, (text, values) => tIn(state.facts && state.facts.lang, text, values));
      const found = lines.map((line) => `\n\n${line}`).join('');
      const content = state.status === 'done' ? above + state.answer + found + pageLink
        : state.status === 'stopped' ? stoppedText
          : tIn(state.lang, 'The web task was not finished.') + (state.error ? ` ${webTaskEndText(state, (text, values) => tIn(state.lang, text, values))}` : '');
      setWebTaskContent(content);
      if (state.status === 'done' && activeWorkspace) {
        // keep it in the chat history, with the page it came from
        const res = await fetch('/api/v1/chat/web-task', {
          method: 'POST',
          headers: getHeaders({ 'Content-Type': 'application/json' }),
          body: JSON.stringify({ workspace_id: activeWorkspace.id, chat_id: taskChatId, task: text, answer: above + state.answer, url: state.url, title: state.title, findings: state.findings || [] }),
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

  // the session had ended when this question came to the engine: it leaves the chat and goes back into the message box
  const refusedQuestion = async (answer) => {
    answer.failed = true;
    setMessages(prev => withoutTurn(prev, answer.turnId));
    await sessionEnded({ question: answer.stopped ? null : Object.assign(answer.asked, { chatId: answer.chatId }) });
  };

  // ── A question about an image (docs/roadmap-2026-12.md, R2): a vision model of the local Ollama answers ──
  // followUp: a question about the image of the question before ({ question, answer } of that one)
  const handleImageQuestion = async (text, file, followUp = null) => {
    if (!activeWorkspace) {
      setMessages(prev => [...prev, { role: 'assistant', content: t('Please create or select a workspace first.') }]);
      return;
    }
    setImageFollowUp(null);
    const turnId = newTurnId();
    const question = String(text || '').trim();
    setMessages(prev => [...prev.map(m => (m.compare ? { ...m, compare: null } : m)),
      { role: 'user', content: question || t('Describe this image.'), turnId: questionTurn(turnId), image: URL.createObjectURL(file), imageName: file.name || '', imageFile: file, timestamp: new Date() },
      { role: 'assistant', content: '', timestamp: new Date(), turnId }]);
    const setAnswer = (content, extra = {}) => setMessages(prev => patchTurn(prev, turnId, { content, ...extra }));
    if ((localStorage.getItem('llm_provider') || 'ollama') !== 'ollama') {
      setAnswer(t('Questions about images use a local AI model on this computer. Choose a local model (Ollama) in the model list.'));
      return;
    }
    const answer = answers.begin({ turnId, chatId: activeChatId, view: viewRef.current });
    answer.workspaceId = activeWorkspace.id;
    answer.asked = { text: question, file, workspaceId: activeWorkspace.id, chatId: activeChatId };
    try {
      await answers.settled(answer);
      if (answer.stopped) return;
      if (!answer.chatId && answer.view === viewRef.current) answer.chatId = activeChatIdRef.current;
      const form = new FormData();
      form.append('workspace_id', String(activeWorkspace.id));
      if (answer.chatId) form.append('chat_id', String(answer.chatId));
      form.append('request_id', answer.turnId);
      form.append('message', question || t('Describe this image.'));
      if (currentModel) form.append('model', currentModel);
      form.append('language', language());
      if (followUp && followUp.question && followUp.answer) {
        form.append('previous_question', String(followUp.question).slice(0, 4000));
        form.append('previous_answer', String(followUp.answer).slice(0, 20000));
      }
      form.append('image', file, file.name || 'image.png');
      const res = await fetch('/api/v1/chat/image', { method: 'POST', headers: getHeaders(), body: form, signal: answer.controller.signal });
      if (res.status === 401) { await refusedQuestion(answer); return; }
      answer.received = true;
      if (res.status === 409) {
        const j = await res.json().catch(() => ({}));
        setAnswer(t('None of the installed AI models can see images. Install a vision model, for example {model} ({size}), in the model list, then ask again.', { model: (j.detail && j.detail.suggest) || 'qwen2.5vl:7b', size: sizeText((j.detail && j.detail.size_bytes) || 6e9, UI_LOCALE) }));
        return;
      }
      if (res.status === 400) { setAnswer(t('This image cannot be used. Use a PNG, JPEG, WebP or GIF image of up to 20 MB.')); return; }
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      answer.questionId = parseInt(res.headers.get('X-Question-ID'), 10) || null;
      setMessages(prev => withQuestionId(prev, turnId, answer.questionId));
      const chatIdHeader = res.headers.get('X-Chat-ID');
      if (chatIdHeader && !answer.chatId) showChatOf(answer, parseInt(chatIdHeader, 10));
      const imageChatId = chatIdHeader ? parseInt(chatIdHeader, 10) : answer.chatId;
      const used = decodeURIComponent(res.headers.get('X-Image-Model') || '');
      const answerLanguage = res.headers.get('X-Answer-Language') || null;
      const imageCloudHost = res.headers.get('X-Cloud-Provider') || null;   // a cloud model of Ollama read the picture
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let full = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        if (answer.stopped) return;
        answer.text = full;
        setAnswer(full);
      }
      if (answer.stopped) return;
      setAnswer(full || t('The question about the image could not be answered.'), { answerLanguage, ...(used ? { imageModel: used } : {}), ...(full && imageCloudHost ? { cloudHost: imageCloudHost } : {}) });
      if (full.trim()) refreshAnswerSources(imageChatId, full, turnId);
      // the next question in this chat is about the same image, until the user removes it or leaves the chat
      if (full.trim() && imageChatId) {
        setImageFollowUp({ file, name: file.name || '', chatId: imageChatId, question: question || t('Describe this image.'), answer: full, cloudHost: imageCloudHost });
      }
    } catch (err) {
      if (!answer.stopped) {
        answer.failed = true;
        console.error('Image question error:', err);
        setAnswer(t('The question about the image could not be answered.'));
      }
    } finally {
      answers.end(answer);
      // Stopped (or without an answer): the image stays with the next question of this chat, which goes to the vision
      // model with it. 2.8, Topol: after Stop the image was gone, the next question ("Is this letter a scam?") was
      // searched in the documents, where the image never is, and got "No passage in your documents answers this well".
      if (answer.stopped) {
        answers.settled(answer).then(() => {
          if (answer.chatId && answer.view === viewRef.current) {
            setImageFollowUp((f) => f || { file, name: file.name || '', chatId: answer.chatId, question: '', answer: '' });
          }
        });
      }
    }
  };

  // ── Two models side by side (docs/roadmap-2026-12.md, R4) ──
  const updateCompare = (turnId, fn) => setMessages(prev => patchTurn(prev, turnId, m => ({ compare: fn(m.compare || {}) })));

  const runComparison = async (body, primaryModel, answer) => {
    const signal = answer.controller.signal;
    const compareId = newTurnId();
    answer.requestIds.push(compareId);
    body = { ...body, request_id: compareId };
    const update = (fn) => updateCompare(answer.turnId, fn);
    update(() => ({ model: body.model, primaryModel: primaryModel || '', content: '', status: 'running' }));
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
        update(c => ({ ...c, content: full }));
      }
      const sec = Math.max(0.1, (performance.now() - started) / 1000);
      const tokens = Math.max(1, Math.round(full.trim().split(/\s+/).filter(Boolean).length * 1.3));
      update(c => ({ ...c, content: full, status: full.trim() ? 'done' : 'error', timeSec: sec.toFixed(1), tokPerSec: (tokens / sec).toFixed(1) }));
    } catch (err) {
      update(c => ({ ...c, status: err.name === 'AbortError' ? 'stopped' : 'error' }));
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

  const sites = useSiteOffers({ offline, privacyLevel, workspaceId: activeWorkspace?.id, chatId: activeChatId, getHeaders, setMessages, send: (question, given) => handleSendMessage(question, given) });
  // given: { page } a web page the user let StarkLLM read for this question (hooks/useSiteOffers.js)
  const handleSendMessage = async (text, given = null) => {
    if (!activeWorkspace) {
      setMessages(prev => [...prev, { role: 'assistant', content: t('Please create or select a workspace first.') }]);
      return;
    }
    // a web task, or a task in the project folder (the terminal works also while StarkLLM is fully offline)
    // Confidential: no task at all, also none in the project folder (desktop/webtask.js); the chip shows it off
    if (chatRoute({ bridge: webTaskBridge(), useWebTask, offline, useTerminal: useTerminal && privacyLevel !== 'confidential', terminalFolder }) === 'task') {
      await handleWebTask(text);
      return;
    }
    if (webTaskBridge() && !offline && asksForWebTask(text)) { setMessages(prev => [...prev.filter(m => !m.greeting), { role: 'user', content: text, timestamp: new Date() }, { role: 'assistant', content: t('This is a job for a web task: StarkLLM opens the page itself, does the steps you can watch, and asks you before anything is sent.'), webTaskOffer: text, timestamp: new Date() }]); return; } // a job on a named site: the web task in one click (D1)
    const page = (given && given.page) || null;
    if (!page && !busy && await sites.offer(text)) return; // "open starkllm.com": a button, nothing is opened before its click
    // a question right after an answer about an image, in the same chat: about that image, answered from it (not
    // from the documents of the workspace); the user can remove the image above the message box
    if (!page && imageFollowUp && imageFollowUp.chatId && String(imageFollowUp.chatId) === String(activeChatId) && String(text || '').trim()) {
      const f = imageFollowUp;
      await handleImageQuestion(text, f.file, { question: f.question, answer: f.answer });
      return;
    }
    if (answers.here(place())) return; // one answer at a time in a chat
    // a comparison that was not decided closes with the next question ("Keep this answer" replaces the newest answer)
    const answer = answers.begin({ chatId: activeChatId, view: viewRef.current });
    answer.workspaceId = activeWorkspace.id;
    answer.asked = { text, workspaceId: activeWorkspace.id, chatId: activeChatId };
    const freshIds = freshUploadIds(messagesRef.current); // "this letter" = the letter just added (utils/freshUploads.js)
    setMessages(prev => [...withoutUnsent(prev, text).map(m => (m.compare ? { ...m, compare: null } : m)), { role: 'user', content: text, turnId: questionTurn(answer.turnId), timestamp: new Date() }]);
    setMessages(prev => [...prev, { role: 'assistant', content: '', timestamp: new Date(), turnId: answer.turnId }]);

    // 180 seconds without a word (not while another chat's answer is written: the model works on one after the other)
    let timeoutId = null;
    let shown = null; // the words on the page (streamPace)
    const resetTimeout = () => {
      clearTimeout(timeoutId);
      timeoutId = setTimeout(() => {
        if (answers.all().length > 1) resetTimeout();
        else answers.stop(answer, slowNote(answer, t)); // what was written stays, with what helps (utils/slowAnswer.js)
      }, 180000);
    };

    try {
        // a stopped answer is stored first; its chat may have become known only now
        await answers.settled(answer);
        if (answer.stopped) return;
        if (!answer.chatId && answer.view === viewRef.current) answer.chatId = activeChatIdRef.current;
        resetTimeout();
        const savedProvider = localStorage.getItem('llm_provider') || 'ollama';
        const savedBaseUrl = localStorage.getItem('llm_base_url') || undefined;
        const savedApiKey = await keyForRequest(token); // undefined in the desktop app: the engine has it from there
        if (useWebSearch && !offline && !page) await deliverSearchKey(token); // the user's own key of a search service
        const savedCustomModel = localStorage.getItem('llm_custom_model') || undefined;

        const effectiveModel = savedProvider === 'openai_compatible'
          ? (savedCustomModel || currentModel || 'deepseek-chat')
          : (currentModel || undefined);

        // the tools of the user's MCP servers that are turned on (desktop app)
        let extraTools = [];
        try { const b = mcpBridge(); if (b && savedProvider === 'ollama') { const r = await b.enabledTools({ model: effectiveModel || '' }); extraTools = (r && r.tools) || []; } } catch { extraTools = []; }

        const response = await fetch('/api/v1/chat/', {
          method: 'POST',
          headers: getHeaders({ 'Content-Type': 'application/json' }),
          signal: answer.controller.signal,
          body: JSON.stringify({
            request_id: answer.turnId, stream_status: true, // stream_status: "The model is loading…" (utils/streamStatus.js)
            extra_tools: extraTools,
            workspace_id: activeWorkspace.id,
            chat_id: answer.chatId,
            message: text, fresh_document_ids: freshIds,
            model: effectiveModel,
            provider: savedProvider,
            base_url: savedBaseUrl,
            api_key: savedApiKey,
            stream: true,
            language: language(),
            // the PC's local date: "today" and the day counts of the answer follow the user's day, also after midnight
            today: (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; })(),
            use_knowledge_base: useKb,
            use_web_search: useWebSearch && !offline, page, opens_pages: true,
            use_hybrid_search: localStorage.getItem('rag_hybrid_search') !== 'false',
            use_query_rewriting: localStorage.getItem('rag_query_rewriting') !== 'false',
            use_context_compression: localStorage.getItem('rag_context_compression') !== 'false'
          })
        });

      if (response.status === 401) { await refusedQuestion(answer); return; }
      answer.received = true;
      if (!response.ok) {
        const refused = response.status === 403 ? await response.json().catch(() => null) : null; // why it was refused
        const why = (refused && typeof refused.detail === 'string' && engineText(refused.detail)) || '';
        throw Object.assign(new Error(why || `API error: ${response.status}`), { status: response.status, refused: why });
      }
      unsentRef.current.drop(answer.chatId, activeWorkspace.id);
      answer.questionId = parseInt(response.headers.get('X-Question-ID'), 10) || null;
      setMessages(prev => withQuestionId(prev, answer.turnId, answer.questionId));

      const chatIdHeader = response.headers.get('X-Chat-ID');
      if (chatIdHeader) {
        if (!answer.chatId) showChatOf(answer, parseInt(chatIdHeader, 10));
      }

      const chatRenamedHeader = response.headers.get('X-Chat-Renamed');
      if (chatRenamedHeader === 'true' && activeWorkspaceRef.current?.id === answer.workspaceId) {
        refreshChatList(answer.workspaceId).catch(() => {});
      }

      const kbUsedHeader = response.headers.get('X-KB-Used') === 'true';
      const kbSourcesHeader = response.headers.get('X-KB-Sources') ? decodeURIComponent(response.headers.get('X-KB-Sources')) : '';
      const wsSourcesHeader = response.headers.get('X-WS-Sources') ? decodeURIComponent(response.headers.get('X-WS-Sources')) : '';
      const cloudHostHeader = response.headers.get('X-Cloud-Provider') || null;
      const sourcesModeHeader = response.headers.get('X-Sources-Mode') || null;
      const memoryUsed = parseMemoryHeader(response.headers.get('X-Memory-Sources'));
      let docWarnings = [];
      try { docWarnings = JSON.parse(decodeURIComponent(response.headers.get('X-Doc-Warnings') || '%5B%5D')); } catch { docWarnings = []; }

      const webSourcesData = webSourcesOf(response.headers);

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      const ruleAnswer = response.headers.get('X-Answer-Kind') === 'rule'; // a fixed notice: no speed line
      let firstPieceAt = null; // the speed counts from the first piece of the answer: loading the model is not in it
      let lastPieceAt = null, fullText = '', streamStatus = null; const addPiece = streamAnswer(); // without status notes
      const tooLongLoading = loadingWatch(); // "the model is loading" for ever on a slow PC (utils/streamStatus.js)
      // the newest text at most every 50 ms, not with every word (utils/streamPace.js); nothing after Stop
      shown = streamPace((fields) => { if (!answer.stopped) setMessages(prev => patchTurn(prev, answer.turnId, fields)); });

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        resetTimeout(); // Reset the inactivity timeout upon receiving a chunk (a status note too: the engine still waits)
        if (answer.stopped) return; // what is stored of it is shown by onStopped
        ({ text: fullText, status: streamStatus } = addPiece(decoder.decode(value, { stream: true })));
        if (fullText.trim()) { lastPieceAt = performance.now(); if (firstPieceAt === null) firstPieceAt = lastPieceAt; }
        if (tooLongLoading(streamStatus, Boolean(fullText.trim()))) { answers.stop(answer, slowNote(answer, t)); return; }
        answer.text = fullText;
        answer.fields = {
          kbUsed: kbUsedHeader,
          kbSources: kbSourcesHeader ? kbSourcesHeader.split('|').filter(Boolean) : [],
          wsSources: wsSourcesHeader ? wsSourcesHeader.split('|').filter(Boolean) : [],
          sourcesMode: sourcesModeHeader,
          webSources: webSourcesData,
          webService: webServiceOf(response.headers),
          cloudHost: cloudHostHeader,
          memorySources: memoryUsed,
          warnings: docWarnings,
          answerLanguage: response.headers.get('X-Answer-Language') || null,
          webProblem: searchProblem(response.headers, useWebSearch && !offline && !page) ? { question: text } : null
        };
        shown.push({ ...answer.fields, content: fullText, streamStatus, loadingMinutes: tooLongLoading.minutes() });
      }
      shown.flush();
      if (answer.stopped) return;

      if (!fullText.trim()) {
        setMessages(prev => patchTurn(prev, answer.turnId, { content: NO_ANSWER_TEXT, isError: true, failedText: text }));
        return;
      }

      // The engine saves the answer with the sources it used (not every passage it searched): show those.
      refreshAnswerSources(response.headers.get('X-Chat-ID') || answer.chatId, fullText, answer.turnId);

      // An error message streamed by the backend is not generated text: no speed badge for it.
      const primaryOk = !fullText.trimStart().startsWith('Error generating response') && !endedTooSlow(streamStatus);
      const estimate = primaryOk && !ruleAnswer ? estimatedSpeed(fullText, firstPieceAt, lastPieceAt) : null;
      if (estimate) setMessages(prev => patchTurn(prev, answer.turnId, m => (m.speedStats && m.speedStats.exact ? {} : { speedStats: estimate })));

      if (primaryOk) setMessages(prev => markN8nClaim(prev, answer.turnId, fullText, extraTools)); // "created" with no n8n tool behind it

      if (primaryOk && compareModel && savedProvider === 'ollama' && compareModel !== effectiveModel) {
        clearTimeout(timeoutId); // the second model has its own time: loading it can take minutes
        await runComparison({
          workspace_id: activeWorkspace.id,
          chat_id: parseInt(response.headers.get('X-Chat-ID') || answer.chatId, 10),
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
        }, effectiveModel, answer);
      }

    } catch (err) {
      if (shown) shown.flush(); // the last words before the error (a cut answer keeps them)
      // a stopped answer (Stop, a timeout, another chat) is stored and shown by answers.stop()
      if (!answer.stopped) {
        console.error('Error sending message:', err);
        answer.failed = true;
        const problem = sendProblem(err, answer.text);
        if (problem === 'cut') {
          // what there is of the answer stays, with the note that it is not whole
          setMessages(prev => patchTurn(prev, answer.turnId, { status: 'incomplete' }));
        } else {
          if (problem === 'unreachable') unsentRef.current.keep(answer.chatId, activeWorkspace.id, text);
          const note = problem === 'unreachable' ? unsentNote()
            : problem === 'busy' ? t('The StarkLLM engine is busy or restarting (HTTP {status}). Try again in a moment.', { status: String(err.status) })
              : err.refused || t('StarkLLM could not answer (HTTP {status}). Your question is kept here; try again in a moment.', { status: String(err.status) });
          setMessages(prev => patchTurn(prev, answer.turnId, { content: note, isError: true, failedText: text, unsent: problem === 'unreachable' }));
        }
      }
    } finally {
      clearTimeout(timeoutId);
      if (shown) shown.cancel();
      answers.end(answer);
    }
  };

  const handleStopGeneration = () => {
    // a chat answer being written comes first: the task (maybe in another chat) has its own stop in its chat
    if (stopAnswer()) return;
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
    const ws = workspaces.find(w => w.id === (item.type === 'workspace' ? item.id : item.workspace_id));
    if (item.type === 'workspace') {
      if (ws) handleSelectWorkspace(ws);
      return;
    }
    if (item.type === 'document') {
      if (item.doc_type === 'knowledge_base') setActiveView('knowledge-base');
      else if (ws) handleSelectWorkspace(ws);
      return;
    }
    if (item.type === 'chat') {
      if (ws && ws.id !== activeWorkspace?.id) {
        // the workspace opens this chat (fetchAndLoadInitialChat), not its newest one
        placeRef.current = { workspaceId: ws.id, chatId: item.id };
        handleSelectWorkspace(ws);
      } else {
        setActiveView('chat');
        await loadChat(item.id);
      }
    }
  };
  useAnswerNotice({ workspaces, activeChatId, show: setActiveView, go: handleNavigateFromSearch });

  // Deletes the message at this place and all after it, in the chat and on the screen; nothing of it is in the next prompt.
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  // newText: the changed question that is asked after it; it is kept when the session had ended.
  const handleTruncateChat = async (message, newText = '') => {
    stopAnswer(); // an answer that is still written would come back
    await answers.settled(place());
    const list = messagesRef.current;
    const index = list.findIndex((m) => m === message || (message.turnId ? m.turnId === message.turnId : Boolean(message.id) && m.id === message.id));
    if (index < 0) return false;
    const cut = cutFrom(list, index);
    if (!cut) { setMessages(list.slice(0, index)); return true; }
    if (!activeChatIdRef.current) return false;
    try {
      const res = await fetch(`/api/v1/chat/truncate`, {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          chat_id: activeChatIdRef.current,
          ...cut,
        })
      });
      if (res.status === 401) {
        await sessionEnded({ question: newText ? { text: newText, file: message.imageFile, workspaceId: activeWorkspace?.id, chatId: activeChatIdRef.current } : null });
        return false;
      }
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      setMessages(list.slice(0, index));
      return true;
    } catch (err) {
      console.error('Error truncating chat:', err);
      return false;
    }
  };

  // "Rewind to here" / "New chat from here" under a message; the removed messages wait in the trash (hooks/useChatRewind.js)
  const openChat = (id) => { if (activeWorkspace) refreshChatList(activeWorkspace.id).catch(() => {}); return loadChat(id); };
  const branch = useChatRewind({ getHeaders, messagesRef, setMessages, activeChatIdRef, workspaceId: activeWorkspace?.id, titleOf: (id) => (chats.find((c) => c.id === id) || {}).title || '',
    stopAnswer, settle: () => answers.settled(place()), loadChat, openChat, toast, sessionEnded: () => sessionEnded() });

  const handleRegenerateMessage = async (index) => {
    if (index <= 0) return;
    const userMsgIndex = index - 1;
    const userMsg = messages[userMsgIndex];
    if (userMsg.role !== 'user') return;
    if (!userMsg.imageFile && /\n\n🖼 [^\n]+$/.test(userMsg.content || '')) {
      toast.warning(t('The image of this question is not kept. Add the image again to ask about it.'));
      return;
    }
    
    const success = await handleTruncateChat(userMsg);
    if (!success) return;

    if (userMsg.imageFile) { await handleImageQuestion(userMsg.content, userMsg.imageFile); return; }
    await handleSendMessage(userMsg.content);
  };

  const handleEditMessage = async (index, newText) => {
    const edited = messages[index];
    if (!edited) return;
    const success = await handleTruncateChat(edited, newText);
    if (!success) return;
    if (edited && edited.imageFile) { await handleImageQuestion(newText, edited.imageFile); return; }
    await handleSendMessage(newText);
  };

  const { handleExportChat, handleExportAnswer } = chatExportActions({ messages, chats, activeChatId, getHeaders, toast });

  const photoCoach = usePhotoCoach(getHeaders);
  const handleFileUpload = async (file) => {
    if (!activeWorkspace) { toast.warning(t('Please create or select a workspace before uploading files.')); return; }
    if (!(await photoCoach.ok(file, handleFileUpload))) return; // a dark or blurred photo: "Check the photo" first
    // a new document or recording: the next question is about it, not about the image of the last answer (MSI 42 C)
    setImageFollowUp(null);
    const formData = new FormData();
    formData.append('file', file);
    const lineId = newTurnId(); // the line of this upload, also when a question was asked meanwhile
    const setLine = (line) => setMessages(prev => patchTurn(prev, lineId, line));
    setMessages(prev => [...prev, { role: 'system', turnId: lineId, content: t('Uploading {name}…', { name: isolate(file.name) }) }]);
    if (isRecording(file.name)) {
      // the speech model writes the recording down on this PC: that takes a while
      setMessages(prev => [...prev, { role: 'system', content: t('Recordings (meetings, voice memos) are written down with times on this computer by a large speech model. The first recording downloads it once (about 1.6 GB). Writing down takes about as long as the recording, or less.') }]);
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
      setLine({ content: t('{name} could not be uploaded: {error}', { name: isolate(file.name), error: errorMsg }) });
      throw new Error(errorMsg);
    }

    if (response.status === 401) {
      setLine({ content: notUploaded(file.name) });
      await sessionEnded({ upload: file.name });
      return;
    }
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
      setLine({ content: t('{name} could not be uploaded: {error}', { name: isolate(file.name), error: errorMsg }) });
      throw new Error(errorMsg);
    }

    const newDoc = await response.json();

    // the same file is already there (B4): say so, keep the one that is there
    if (newDoc.duplicate) {
      setLine({ content: t('{name} is already in your documents (as {existing}); it was not added again.', { name: isolate(file.name), existing: isolate(newDoc.filename) }) });
      return newDoc;
    }

    // Add the doc immediately into local state so it appears in Document Manager instantly
    setWorkspaceDocs(prev => {
      // avoid duplicates
      const withoutNew = prev.filter(d => d.id !== newDoc.id);
      return [newDoc, ...withoutNew];
    });

    // Start polling until indexing completes
    startDocPolling(activeWorkspace.id);

    setLine({ uploadId: newDoc.id, content: t('Reading {name}… You can keep chatting meanwhile.', { name: isolate(file.name) }) });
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

  // ── Workspace creation with name prompt ──
  const openNewWorkspaceModal = () => {
    setNewWsName('');
    setShowWsModal(true);
    setTimeout(() => wsNameInputRef.current?.focus(), 50);
  };

  const handleNewWorkspace = async (nameOverride) => {
    const wsName = typeof nameOverride === 'string' && nameOverride
      ? nameOverride
      : newWsName.trim() || freeWorkspaceName(workspaces, (name) => shownWorkspaceName(name, t));
    setShowWsModal(false);
    setWsLoading(true);
    setWsError(null);
    try {
      const res = await fetch('/api/v1/workspaces/', {
        method: 'POST',
        headers: getHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ name: wsName })
      });
      if (res.status === 401) { sessionEnded(); return; }
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error ${res.status}`);
      }
      const made = await res.json();
      const newWs = { ...made, name: shownWorkspaceName(made.name, t) };
      setWorkspaces(prev => [...prev, newWs]);
      setActiveWorkspace(newWs);
      leaveChat();
      setChats([]);
      activeChatIdRef.current = null;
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
    leaveChat(); // an answer goes on in its own chat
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

  useEffect(() => { setNavOpen(false); }, [activeChatId, activeWorkspace?.id, showWsModal, showHousehold, showDocManager, showMemoryManager, showModelHub, showStudio, showGlobalSearch]);

  // ── Help of the page on screen: the "?" of the top bar and F1 (frontend/help/features.json) ──
  const PAGE_HELP = { dashboard: ['dashboard#overview', t('Dashboard')], inbox: ['inbox-deadlines#inbox', t('Inbox')], chat: ['chat#ask', t('Chat')], 'knowledge-base': ['knowledge-base#kb', t('Knowledge Base')], connections: ['connections#connections', t('Connections')] };
  const [pageHelp, pageHelpLabel] = activeView === 'settings'
    ? [settingsShown ? helpTopicOf(`settings.${settingsShown}`) : '', t('Settings')]
    : PAGE_HELP[activeView] || ['', ''];
  pageHelpRef.current = pageHelp;

  // ── The guided tour: right after the first-start check, until it is finished, skipped or "Don't show again" (utils/tour.js) ──
  const mainReady = Boolean(token && onboardingDone && activeWorkspace);
  useEffect(() => { if (mainReady && tourDue()) setTourOpen(true); }, [mainReady]);
  const closeTour = (how) => {
    setTourOpen(false);
    tourEndedForLucy();
    tourClosed(how); // Skip counts too: it must not come back at the next window or start
  };

  // ── Not logged in ──
  if (!token) {
    return <LoginSignup onLoginSuccess={(newToken) => setToken(newToken)} />;
  }

  // ── Onboarding ──
  if (!onboardingDone) {
    return <OnboardingWizard token={token} onComplete={() => {
      localStorage.setItem('starkllm_onboarding_done', 'true');
      markTourPending(); // the guided tour follows the first-start check
      startWelcome(); // and Lucy greets once after it, instead of her three-step guide
      setOnboardingDone(true);
    }} />;
  }

  // ── Before there is a workspace (components/StartScreens.jsx) ──
  if (token && (loadingWorkspaces || !hasFetchedWorkspaces) && !workspacesError && workspaces.length === 0) return <Connecting />;
  if (token && workspacesError && workspaces.length === 0) return <ConnectionFailed error={workspacesError} onRetry={() => fetchWorkspaces(0)} onLogout={handleLogout} />;
  if (hasFetchedWorkspaces && !activeWorkspace && token && workspaces.length === 0 && activeView !== 'settings') {
    return <FirstWorkspace error={wsError} creating={wsLoading} canLogOut={username !== 'local'} onCreate={() => handleNewWorkspace(t('My documents'))} onLogout={handleLogout} />;
  }

  // ── Main app layout ──
  const closeNav = () => { setNavOpen(false); navButtonRef.current?.focus(); };
  return (
    <div className="app-shell">
      {/* WCAG 2.4.1: the first Tab stop jumps past the sidebar to the page */}
      <a
        href="#main-content"
        className="skip-link"
        onClick={(e) => { e.preventDefault(); document.getElementById('main-content')?.focus(); }}
      >
        {t('Skip to content')}
      </a>
      {/* a narrow window (a phone, 400 % zoom): the sidebar opens over the page with this button (a11y.css) */}
      <header className="app-topbar">
        <button ref={navButtonRef} type="button" className="app-topbar-btn" onClick={() => setNavOpen(o => !o)}
          aria-expanded={navOpen} aria-controls="app-nav" aria-label={navOpen ? t('Close menu') : t('Open menu')} title={navOpen ? t('Close menu') : t('Open menu')}>
          {navOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
        <span className="app-topbar-name" dir="auto">{activeWorkspace && activeView === 'chat' ? activeWorkspace.name : 'StarkLLM'}</span>
      </header>
      {navOpen && <div className="app-nav-backdrop" onClick={() => closeNav()} aria-hidden="true" />}
      <div id="app-nav" className={`app-nav${navOpen ? ' app-nav-open' : ''}`}
        onKeyDown={(e) => { if (e.key === 'Escape' && navOpen && !e.defaultPrevented) closeNav(); }}>
      <Sidebar
        workspaces={workspaces}
        activeWorkspace={activeWorkspace}
        onSelectWorkspace={handleSelectWorkspace}
        onNewWorkspace={openNewWorkspaceModal}
        onOpenHousehold={() => setShowHousehold(true)}
        householdInvites={householdInvites}
        activeView={activeView}
        onViewChange={(view) => { if (view === 'settings') { setSettingsSection(null); setSettingsKey((k) => k + 1); } setActiveView(view); setNavOpen(false); }}
        inboxCount={inboxCount}
        onLogout={handleLogout}
        username={username}
        token={token}
        chats={chats}
        activeChatId={activeChatId}
        onSelectChat={(chat) => { setNavOpen(false); return handleSelectChat(chat); }}
        onNewChat={handleNewChat}
        onDeleteChat={(chat) => moveToTrash({ kind: 'chat', id: chat.id, name: chat.title, workspaceId: activeWorkspace?.id })}
        onRenameChat={handleRenameChat}
        onPinChat={handlePinChat}
        chatSearchQuery={chatSearchQuery}
        setChatSearchQuery={setChatSearchQuery}
        workspaceDocs={workspaceDocs}
        onManageDocuments={() => setShowDocManager(true)}
        onManageMemories={() => setShowMemoryManager(true)}
        onGlobalSearch={() => setShowGlobalSearch(true)}
        chatFolders={chatFolders}
        onCreateFolder={handleCreateFolder}
        onRenameFolder={handleRenameFolder}
        onDeleteFolder={handleDeleteFolder}
        onMoveChat={handleMoveChat}
        currentModel={currentModel}
        modelPlace={modelPlace}
        onOpenModelHub={() => setShowModelHub(true)}
        onOpenStudio={() => setShowStudio(true)}
        writingChatIds={answers.all().map((a) => a.chatId).filter(Boolean)}
        offline={offline} webTask={webTaskBusy}
      />
      </div>

      {/* Main content */}
      <main id="main-content" tabIndex={-1} className="app-main">
      {/* the top bar with the privacy switch, above every page */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0, overflow: 'hidden' }}>
      <PrivacyBar token={token} level={privacyLevel} helpTopic={pageHelp} helpLabel={pageHelpLabel} />
      <EngineRestartLine />
      {photoCoach.dialog}
      <div style={{ flex: 1, display: 'flex', minWidth: 0, minHeight: 0, overflow: 'hidden' }}>
      <ErrorBoundary>
        {activeView === 'dashboard' && (
          <Dashboard
            token={token}
            username={username}
            onViewChange={setActiveView}
            chats={chats}
            onSelectChat={handleSelectChat}
            onUpload={activeWorkspace ? handleFileUpload : null}
          />
        )}

        {activeView === 'inbox' && (
          <Inbox token={token} onViewChange={setActiveView} onCountChange={setInboxCount} workspace={activeWorkspace} includeKb={useKb} onUpload={activeWorkspace ? handleFileUpload : null} />
        )}

        {activeView === 'knowledge-base' && (
          <KnowledgeBase token={token} />
        )}

        {activeView === 'connections' && (
          <ConnectionsDirectory onOpenSettings={(section) => { setSettingsSection(section); setSettingsKey((k) => k + 1); setActiveView('settings'); }} />
        )}

        {activeView === 'settings' && (
          <Settings key={settingsKey} section={settingsSection} onOpenView={setActiveView} onShown={setSettingsShown} onNavigate={() => setNavOpen(false)} onLeave={() => { setNavOpen(false); setActiveView(viewBeforeSettings.current); }} token={token} onSession={(t2) => { localStorage.setItem('token', t2); setToken(t2); }} username={username} activeWorkspace={activeWorkspace} currentModel={currentModel} onModel={(m) => chooseModel(m, { saved: true })} />
        )}

        {activeView === 'chat' && (
          <div className="app-chat">
            <OfflineBanner offline={offline} level={privacyLevel} />
            {webTaskBridge() && (
              <WebTaskBanner task={webTaskBusy} stray={strayWebTask} activeChatId={activeChatId}
                onOpen={(chatId) => loadChat(chatId)} onStop={handleStopWebTaskElsewhere} />
            )}
            {webTaskBridge() && (
              <ToolModelHint model={currentModel} token={token} needed={(useWebTask && !offline) || Boolean(useTerminal && terminalFolder)} onUse={chooseModel} onOpenHub={() => setShowModelHub(true)}
                active={!offline && !busy && (localStorage.getItem('llm_provider') || 'ollama') === 'ollama'}>
                <WebTaskModelHint model={currentModel} onUse={chooseModel}
                  active={useWebTask && !offline && !busy && (localStorage.getItem('llm_provider') || 'ollama') === 'ollama'} />
              </ToolModelHint>
            )}
            <ModelLanguageHint model={currentModel} messages={messages} token={token} onUse={chooseModel} onOpenHub={() => setShowModelHub(true)}
              active={(localStorage.getItem('llm_provider') || 'ollama') === 'ollama' && !localStorage.getItem('llm_base_url')} />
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
              temporary={temporary}
              onOpenChat={openChat}
              onRewind={activeChatId && branch.offered ? branch.rewind : null} onFork={branch.fork} onUndoRewind={branch.undo} rewound={branch.undoable(activeChatId, messages)}
              onOpenMemory={() => setShowMemoryManager(true)}
              onOpenModelHub={() => setShowModelHub(true)}
              onUpload={handleFileUpload}
              newestDocument={[...workspaceDocs].filter(d => d.status === 'indexed').sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0]?.filename}
              token={token}
              siteActions={sites.actions}
              webTaskActions={webTaskBridge() ? {
                onReply: handleWebTaskReply,
                onShowWindow: () => webTaskBridge().showWindow(),
                onPause: () => webTaskBridge().pause(),
                onResume: () => webTaskBridge().resume(),
                onSavePage: handleSaveWebTaskPage,
                onSaveTask: handleSaveWebTaskTemplate,
                onUndo: handleUndoTerminal,
                onRunAsTask: busy || offline ? null : (text) => handleWebTask(text, { model: currentModel }),
                onRetryWith: busy || offline ? null : (task, model) => { chooseModel(model); handleWebTask(task.fullTask || task.task, { model }); },
                // Settings > Privacy and permissions, at "Local tools on this computer" (PrivacyPanel.jsx): it opens the page, no more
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
              imageFollowUpCloud={(imageFollowUp && String(imageFollowUp.chatId) === String(activeChatId) && imageFollowUp.cloudHost) || ''}
              onClearImageFollowUp={() => setImageFollowUp(null)}
              compareModel={compareModel}
              compareCloud={Boolean(compareModel) && placeOf(compareModel, modelPlaces) === 'cloud'}
              compareUnsure={Boolean(compareModel) && placesKnown && placeOf(compareModel, modelPlaces) === 'unknown'}
              onSetCompareModel={setCompareModel}
              comparePicking={comparePicking}
              onSetComparePicking={setComparePicking}
              onSendMessage={handleSendMessage} 
              onFileUpload={handleFileUpload}
              useKb={useKb}
              onToggleKb={() => setUseKb(!useKb)}
              useWebSearch={useWebSearch && !offline}
              offline={offline}
              privacyLevel={privacyLevel}
              onToggleWebSearch={() => setUseWebSearch(!useWebSearch)}
              webTaskAvailable={Boolean(webTaskBridge())}
              useWebTask={useWebTask && !offline}
              onToggleWebTask={() => { const next = toggledWebTask({ useWebTask, useTerminal }); setUseWebTask(next.useWebTask); setUseTerminal(next.useTerminal); }}
              terminalFolder={webTaskBridge() ? terminalFolder : null}
              useTerminal={useTerminal && privacyLevel !== 'confidential'}
              onToggleTerminal={() => setUseTerminal(!useTerminal)}
              onChooseTerminalFolder={handleChooseTerminalFolder}
              onClearTerminalFolder={() => setTerminalFolder(null)}
              cloudHost={currentCloudHost()}
              cloudModel={modelPlace === 'cloud'}
              modelUnsure={placesKnown && modelPlace === 'unknown'}
              placePending={!placesKnown && modelPlace !== 'cloud'}
              // the cloud badge: the model provider is chosen on Settings › Model settings
              onOpenSettings={() => { setSettingsSection('model'); setSettingsKey((k) => k + 1); setActiveView('settings'); }}
              isGenerating={busy}
              onStopGeneration={handleStopGeneration}
              otherAnswer={answers.all().some((a) => a !== answerHere)}
              onStopOtherAnswer={stopOtherAnswers}
              token={token}
              activeWorkspace={activeWorkspace}
              chatId={activeChatId}
              onOpenKbSettings={() => setShowKbModal(true)}
              messages={messages}
            />
          </div>
        )}
      </ErrorBoundary>
      </div>
      </div>
      </main>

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
          workspaces={workspaces}
          value={newWsName}
          onChange={setNewWsName}
          onConfirm={() => handleNewWorkspace(newWsName)}
          onCancel={() => setShowWsModal(false)}
          inputRef={wsNameInputRef}
        />
      )}

      <Trash token={token} onSignedOut={sessionEnded} />

      {/* Document Manager Modal */}
      {showDocManager && activeWorkspace && (
        <DocumentManager
          isOpen={showDocManager}
          onClose={() => setShowDocManager(false)}
          workspaceId={activeWorkspace.id}
          documents={workspaceDocs}
          onUpload={handleFileUpload}
          onDocumentsChanged={() => { fetchWorkspaceDocs(activeWorkspace.id); startDocPolling(activeWorkspace.id); }}
          onOpenSettings={() => { setShowDocManager(false); setActiveView('settings'); }}
          token={token}
          offline={offline}
        />
      )}

      {/* Memory Manager Modal */}
      {showMemoryManager && activeWorkspace && (
        <MemoryManager
          workspace={activeWorkspace}
          token={token}
          onClose={() => setShowMemoryManager(false)}
          onOpenChat={(id) => { setShowMemoryManager(false); loadChat(id); }}
          onOpenSettings={(section) => { setShowMemoryManager(false); setSettingsSection(section); setSettingsKey((k) => k + 1); setActiveView('settings'); }}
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
            setSettingsSection(null); setSettingsKey((k) => k + 1); // the overview, also when Settings is open already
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
            setSettingsSection('instructions'); setSettingsKey((k) => k + 1);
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
            setMessages([]);
          }}
        />
      )}

      {/* a file opened with StarkLLM in Explorer; the pause: changing the workspace ends a running poll first */}
      <OpenWith token={token} workspaces={workspaces} activeWorkspace={activeWorkspace} model={currentModel} headers={getHeaders} toast={toast}
        onAdded={(ws) => { handleSelectWorkspace(ws); setTimeout(() => startDocPolling(ws.id), 500); }} />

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
        offline={offline}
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
        offline={offline}
      />

      {/* A side question about a selected text: beside the chat, never part of it (components/SideQuestion.jsx) */}
      <SideQuestion token={token} workspaceId={activeWorkspace?.id} chatId={activeChatId} chatVisible={activeView === 'chat'} messages={messages} model={currentModel} />

      {/* the guided tour and the help centre (2.8.1): above everything, the help also above an open dialog */}
      {tourOpen && <GuidedTour onClose={closeTour} />}
      {helpTopic !== null && (
        <HelpCentre topic={helpTopic} token={token} level={privacyLevel} onClose={() => setHelpTopic(null)} onStartTour={() => { setHelpTopic(null); setTourOpen(true); }} />
      )}
    </div>
  );
}

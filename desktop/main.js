process.env.NoDefaultCurrentDirectoryInExePath = '1'; // first: Windows must not look for programs in the current folder (programs.js)
const { app, BrowserWindow, Tray, Menu, nativeImage, nativeTheme, shell, ipcMain, dialog, net, session, Notification, desktopCapturer } = require('electron');
// a test or development copy has its own name and so its own key in the Mac Keychain (app-name.js)
require('./app-name').applyAppName(app);
// a separate test copy (--starkllm-profile=<folder>): all its files there, before anything reads userData (test-profile.js)
require('./test-profile').applyProfile(app);
const { sameOrigin, isWebLink, navigation, permissionAllowed, displayCaptureAllowed } = require('./window-security');
const fs = require('fs');
const path = require('path');
const { diagnose, buildErrorPage } = require('./diagnostics');
const { startEngine, engineDir, readSavedModels, userPaths, forgetFailedUpdate, apiUrl, stopNativeEngine, engineSettingsFile, engineSecret, trust, ours, notOurs, runsWithoutDocker } = require('./engine');
const { localFetch, appRequest, createEngineGate, PAGE_MS } = require('./engine-trust');
const { createLocalSession } = require('./local-session');
const saveTitle = require('./save-title');
const nativeEngine = require('./native-engine');
const integratedGpu = require('./igpu');
const { DataKeyManager, DataKeyError, deliverKey, lockEngine } = require('./data-key');
const { createKeychainStart, KeyStoreError, shared: sharedKeychain } = require('./keychain-start');
const keychain = sharedKeychain({ log: (line) => logLine(line) }); // the key store of the computer: asked when needed, never at the start
const { createUnlockFlow } = require('./unlock-flow');
const { recoverWith } = require('./key-recovery');
const { MailSecrets, deliverPasswords, forgetPasswords } = require('./mail-secrets');
const { CloudKeys, createCloudKey, once, register: registerCloudKey } = require('./cloud-key'); // the key of an online AI service
const { createAccountOf } = require('./account-of');
const { pathToFileURL } = require('url');
const { BackupScheduler } = require('./backup-schedule');
const { createUpdater } = require('./updates');
const { macNativeUpdater } = require('./mac-update');
const { installOllama } = require('./ollama-install');
const { autoUpdater } = require('electron-updater');
const i18n = require('./i18n');
const { attachPageMenu } = require('./page-menu');
const { attachTextSize } = require('./text-size');
const { t } = i18n;
const { initShared } = require('./netguard');
const webtask = require('./webtask');
const { accountAfter } = require('./browser-core');
const { askOfflineChoice } = require('./offline-choice');
const { setEngineLevel, switchLevel } = require('./engine-offline');
const { isLevel, isLoosening, morePrivate, permissionBlocked, confirmLoosening } = require('./privacy-level');
const { createPhoneLink } = require('./phonelink');
const { qrMatrix } = require('./qr');
const exportPdf = require('./export-pdf');
const { pageAddress, resolverRules, onThisPc } = require('./local-address');
const mcp = require('./mcp');
const connections = require('./connections');
const openWith = require('./open-with');
const { macMenuTemplate } = require('./mac-menu');
const { createConfirm } = require('./native-confirm');
const { createPairAttention } = require('./pair-attention');
const { showText } = require('./long-text');

let mainWindow = null;
let tray = null;
let isQuitting = false;

const APP_URL = pageAddress(process.env.STARKLLM_URL || `http://localhost:${process.env.STARKLLM_UI_PORT || 5173}`);
// The window reaches the engine at 127.0.0.1 only, where it listens. The page keeps its origin, and with it what it saved
// (local-address.js).
const rules = resolverRules(APP_URL, app.commandLine.getSwitchValue('host-resolver-rules'));
if (rules) app.commandLine.appendSwitch('host-resolver-rules', rules);
// The current folder is the app's own, not the one StarkLLM was started from (a project folder, Downloads ...)
const startFolder = process.cwd();
try {
  process.chdir(app.isPackaged ? path.dirname(process.execPath) : __dirname);
} catch {
  // the folder cannot be entered: programs are started with full paths anyway
}
let starting = false;
let updater = null;
// quitting never waits more than about 2 seconds, not even for an open Keychain question (quit-guard.js)
require('./quit-guard').guardQuit(app, { beforeExit: () => stopNativeEngine(), log: (line) => logLine(line) });

function logLine(line) {
  try {
    fs.appendFileSync(userPaths().log, `[${new Date().toISOString()}] ${line}\n`);
  } catch {
    // logging must never stop the app
  }
}

// Ensure single instance lock
const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
} else {
  app.on('second-instance', (_event, argv, folder) => {
    // StarkLLM still runs without its main window (another window kept it open): starting it again brings the main
    // window back instead of showing nothing (2.7.0 rc2 §51)
    if (app.isReady()) openMainWindow();
    // a file opened with StarkLLM while it runs: the window shows it and asks first (open-with.js, connections.js)
    openWith.take(argv, folder || startFolder, mainWindow);
  });

  // macOS hands over an opened .mcpb file this way (Windows: argv), also before the app is ready
  app.on('open-file', (event, file) => {
    event.preventDefault();
    if (!connections.openBundleFile(file, mainWindow) || !app.isReady()) return;
    openMainWindow();
  });

  app.whenReady().then(initApp);
}

// The main window in front; a new one when it was closed (macOS keeps the app running without it).
function openMainWindow() {
  if (!mainWindow || mainWindow.isDestroyed()) return createMainWindow();
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
}

// The menu bar of macOS (copy and paste need it); Windows has none (devtools-lock.js removes Electron's default one).
function refreshMacMenu() {
  if (process.platform === 'darwin') Menu.setApplicationMenu(Menu.buildFromTemplate(macMenuTemplate({ openWindow: openMainWindow })));
}

// The network layer (netguard.js): records every connection of the main process and of the window, and holds the
// "fully offline" switch. Created first, so that nothing below can connect before it exists.
let guard = null;

// The first-start question "stay online or go fully offline" comes before the update check: the update check asks its
// own question on the first start, and two questions at once (or an update check before the answer "offline") must
// not happen. Resolved when the question was answered, or was not needed.
let offlineQuestionDone = null;
const offlineQuestionAnswered = new Promise((resolve) => { offlineQuestionDone = resolve; });

// Every request of the window to its engine: only to an engine that proved itself (engine-trust.js).
const engineGate = createEngineGate({ appUrl: APP_URL, apiUrl, trust });

// A long text of a native question (native-confirm.js): plain text in a window without scripts and without the bridge.
// -> true when it was shown (long-text.js)
function showLongText(text, title) {
  return showText({ text, dir: app.getPath('userData'), makeWindow: () => {
    const modal = Boolean(mainWindow && !mainWindow.isDestroyed());
    const win = new BrowserWindow({ width: 900, height: 700, title, parent: modal ? mainWindow : undefined, modal,
      autoHideMenuBar: true, backgroundColor: '#ffffff', webPreferences: { devTools: require('./devtools-lock').devToolsAllowed(app), nodeIntegration: false, contextIsolation: true, sandbox: true, javascript: false, partition: 'starkllm-text' } });
    win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    win.webContents.on('will-navigate', (event) => event.preventDefault());
    win.on('page-title-updated', (event) => event.preventDefault());
    return win;
  } });
}

// What the switch changes besides the rules of the network layer: Chromium downloads spell-check dictionaries from
// Google's servers on Windows, which is a connection the page's request hook does not see, so spell check is off while
// the app is fully offline.
function applyOffline() {
  try {
    session.defaultSession.setSpellCheckerEnabled(!guard.isOffline());
  } catch (e) {
    logLine(`spell check setting: ${e.message}`);
  }
}

function initApp() {
  i18n.setPlatform(process.platform);
  i18n.init(app.getPath('userData'), app.getLocale());  // the language the user chose in Settings, else Windows's
  guard = initShared(app.getPath('userData'));
  // the rows "Search the web" and "Read web pages" of the permissions page, kept by the engine for deep research
  require('./permissions').setWebPush((account, web) => appRequest({ apiUrl: apiUrl(), secret: engineSecret(), path: '/api/v1/privacy/web-access/desktop', method: 'PUT', body: { account, ...web }, fetchImpl: engineFetch('Web research permissions for the engine on this PC') }));
  guard.attachSession(session.defaultSession, {
    gate: engineGate,
    // a connection to the engine broke: it proves itself again before the next request
    failed: (d) => { if (/ERR_(CONNECTION|SOCKET|EMPTY_RESPONSE|ADDRESS)/.test(String(d.error)) && sameOrigin(onThisPc(d.url), onThisPc(APP_URL))) trust.forget(); }
  });
  applyOffline();
  updater = createUpdater({ app, dialog, shell, net, autoUpdater, nativeUpdater: macNativeUpdater(() => { isQuitting = true; }, { log: logLine }), getWindow: () => mainWindow, log: logLine, onChange: () => refreshTrayMenu(),
    onStatus: (s) => { if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send('updates:status', s); } });
  // the page's language and calendar, for dialogs, the tray menu and the browser window (language-ipc.js)
  require('./language-ipc').register({ ipcMain, i18n, userData: () => app.getPath('userData'), fromAppPage,
    ownPage: (event) => Boolean(event.senderFrame && sameOrigin(event.senderFrame.url, APP_URL)),
    changed: (what) => {
      if (what === 'language') { if (tray) tray.setToolTip(t('StarkLLM — Local AI Desktop')); refreshTrayMenu(); refreshMacMenu(); }
      try { require('./webtask').refreshBar(); } catch { /* no browser window */ }
    } });
  // Settings > About in the web UI (only the app's own page may ask)
  ipcMain.on('desktop:local-token', (event) => {
    event.returnValue = event.senderFrame && sameOrigin(event.senderFrame.url, APP_URL) ? local.token : null;
  });
  ipcMain.handle('desktop:renew-session', (event, refused) => (fromAppPage(event) ? local.renew(refused) : { error: 'not-allowed' }));
  // Knowledge Base > "Open folder": only the app's own page, and only the knowledge-base folder (no path from the page)
  ipcMain.handle('kb:open-folder', async (event) => {
    if (!event.senderFrame || !sameOrigin(event.senderFrame.url, APP_URL)) return { error: 'not allowed' };
    const dir = userPaths().kb;
    try {
      fs.mkdirSync(dir, { recursive: true });
    } catch (e) {
      return { error: e.message };
    }
    const err = await shell.openPath(dir);
    return err ? { error: err } : { ok: true };
  });
  // Settings > Privacy: the fully offline switch and the list of connections of the app (only the app's own page may ask)
  const fromApp = (event) => Boolean(event.senderFrame && sameOrigin(event.senderFrame.url, APP_URL));
  // Settings > Letters from a folder: the folder dialog (the engine watches the folder; the app only asks for it)
  const chosenFolders = new Set();
  ipcMain.handle('watch:choose-folder', async (event) => {
    if (!fromApp(event)) return { error: 'not allowed' };
    const r = await dialog.showOpenDialog(mainWindow, { properties: ['openDirectory'] });
    if (r.canceled || !r.filePaths[0]) return { canceled: true };
    chosenFolders.add(r.filePaths[0]);
    return { folder: r.filePaths[0] };
  });
  // What the engine does only for this app: creating an account (the login page of the window) and, without Docker,
  // watching a folder (one that was chosen in the dialog above).
  const askEngine = async (event, purpose, path, body, headers = {}) => {
    if (!fromApp(event)) return { ok: false, status: 403, detail: 'not allowed' };
    try {
      const res = await appRequest({ apiUrl: apiUrl(), secret: engineSecret(), path, body, headers, fetchImpl: engineFetch(purpose) });
      const data = await res.json().catch(() => ({}));
      return { ok: res.ok, status: res.status, detail: typeof data.detail === 'string' ? data.detail : '', data };
    } catch (e) {
      logLine(`engine not asked (${purpose}): ${e.message}`);
      return { ok: false, status: 502, detail: '' };
    }
  };
  ipcMain.handle('auth:register', async (event, username, password) => {
    const r = await askEngine(event, 'A new account on this computer', '/api/v1/auth/register', { username: String(username || ''), password: String(password || '') });
    return { ok: r.ok, status: r.status, detail: r.detail };
  });
  // with Docker a folder is a path inside the container: it is typed, and the page adds it itself
  ipcMain.handle('watch:chosen-only', (event) => fromApp(event) && runsWithoutDocker());
  ipcMain.handle('watch:add', async (event, session, f) => {
    const folder = String((f && f.folder_path) || '');
    if (!chosenFolders.has(folder)) return { ok: false, status: 403, detail: 'This can only be done in the StarkLLM window on this computer.' };
    const r = await askEngine(event, 'A folder to watch, chosen in the folder dialog', '/api/v1/watch-folders/', {
      folder_path: folder, workspace_id: Number(f.workspace_id) || 0, import_existing: Boolean(f.import_existing), move_imported: Boolean(f.move_imported)
    }, { authorization: `Bearer ${String(session || '')}` });
    return { ok: r.ok, status: r.status, detail: r.detail, folder: r.ok ? r.data : null };
  });
  exportPdf.register(ipcMain, { fromApp }); // chats and answers as PDF (docs/roadmap-2026-12.md, R1)
  // tool servers (MCP) the user added: started by the desktop app, each call after a yes in the chat (docs/roadmap-2026-12.md, R6)
  const confirm = createConfirm({ dialog, parent: () => mainWindow, showText: showLongText });
  questions = confirm;
  mcp.register(ipcMain, { fromApp, offline: () => require('./netguard').getShared().isOffline(), log: logLine, confirm,
    auditFile: path.join(app.getPath('userData'), 'connections-audit.jsonl'), taintFile: path.join(app.getPath('userData'), 'connections-taint.json') });
  // Settings › Connections: the catalog, installations through the bundled runtimes, .mcpb bundles (docs/connections.md)
  connections.register(ipcMain, { fromApp, offline: () => require('./netguard').getShared().isOffline(), log: logLine, confirm });
  openWith.register(ipcMain, { fromApp, log: logLine, openBundle: connections.openBundleFile });
  openWith.take(process.argv, startFolder, null);
  app.on('will-quit', () => mcp.stopAll());
  const privacyState = () => ({ offline: guard.isOffline(), level: guard.getLevel(), localCounts: guard.localCounts() });
  ipcMain.handle('privacy:get', (event) => (fromApp(event) ? privacyState() : { error: 'not allowed' }));
  // sets the app and the engine (engine-offline.js); the answer says what the engine did
  ipcMain.handle('privacy:set-offline', async (event, on) => {
    if (!fromApp(event)) return { error: 'not allowed' };
    const r = await switchAppAndEngineOffline(Boolean(on), 'settings');
    return { ...privacyState(), engine: r.engine, engineError: r.engineError, engineDetail: r.engineDetail, stopped: r.stopped };
  });
  // the privacy switch of the top bar (privacy-level.js): the page asks before it loosens; the level is enforced here
  ipcMain.handle('privacy:set-level', async (event, level) => {
    if (!fromApp(event)) return { error: 'not allowed' };
    if (!isLevel(level)) return { error: 'unknown level' };
    const r = await switchAppAndEngineLevel(level, 'privacy switch');
    return { ...privacyState(), engine: r.engine, engineLevel: r.engineLevel, engineError: r.engineError, engineDetail: r.engineDetail, stopped: r.stopped };
  });
  ipcMain.handle('privacy:log', (event, limit) => (fromApp(event) ? guard.list(Math.min(Number(limit) || 500, 5000)) : { error: 'not allowed' }));
  ipcMain.handle('privacy:clear-log', (event) => {
    if (!fromApp(event)) return { error: 'not allowed' };
    guard.clear();
    return { ok: true };
  });
  registerPhoneLinkHandlers();
  // StarkLLM's own ports on this PC (its page, its engine, the phone link): never a "local tool" of the browser window
  const ownPorts = () => {
    const ports = [];
    for (const address of [APP_URL, apiUrl()]) {
      try { const u = new URL(address); ports.push(Number(u.port) || (u.protocol === 'https:' ? 443 : 80)); } catch { /* no address yet */ }
    }
    try {
      const s = phoneLink ? phoneLink.status() : null;
      if (s) ports.push(Number(s.port) || 0, Number(s.direct && s.direct.port) || 0);
    } catch { /* the phone link is off */ }
    return ports.filter(Boolean);
  };
  webtask.register(ipcMain, { fromApp, log: logLine, confirm, ports: ownPorts });
  require('./answer-notice').register(ipcMain, { app, Notification, fromApp, getWindow: () => mainWindow, openWindow: openMainWindow, log: logLine });
  require('./hello-lock').register({ ipcMain, app, fromApp: fromAppPage, getWindow: () => mainWindow, log: logLine }); // the app lock with Windows Hello (Settings > Protection)
  require('./n8n').register(ipcMain, { fromApp, offline: () => require('./netguard').getShared().isOffline(), log: logLine, ports: ownPorts, secretStore: () => mcp.secrets() }); // your own n8n via its MCP server (docs/connections.md)
  app.on("will-quit", () => { webtask.stopCommands(); webtask.saveProfile(); }); // web task commands end; its lists are written
  registerProtectionHandlers();
  registerMailHandlers();
  registerCloudKey(ipcMain, { fromApp: fromAppPage, cloudKey, log: logLine, keyStore: keychain });
  registerCloudKey(ipcMain, { fromApp: fromAppPage, cloudKey: searchKey, log: logLine, channel: 'search-key', keyStore: keychain });
  registerUnlockHandlers();
  lockEngineOnQuit();
  registerBackupHandlers();
  ipcMain.handle('updates:check', async (event) => {
    if (!event.senderFrame || !sameOrigin(event.senderFrame.url, APP_URL)) return { error: 'not allowed' };
    const r = await updater.check({ manual: true, inPage: true }); // the page shows the result: no message box
    return { latest: r && r.latest, error: r && r.error, stage: r && r.stage, busy: Boolean(r && r.busy), note: r && r.note, upToDate: Boolean(r && !r.error && !r.note && !r.show) }; // stage: check, download or install; busy: a window is open
  });
  // Electron grants every permission to every page unless told otherwise: only the app's own page, only what it uses
  // "Record a meeting" with the sound of this PC (Windows): the page arms one screen capture through the bridge right
  // before it asks; the answer is the screen with its sound (loopback), and the page records only the sound
  let meetingArmedAt = null;
  ipcMain.handle('meeting:arm-system-audio', (event) => {
    if (!fromApp(event) || process.platform !== 'win32') return { ok: false };
    meetingArmedAt = Date.now();
    return { ok: true };
  });
  // the window that asks where a file of the page is saved: a normal title, not the blob address (save-title.js)
  saveTitle.attach(session.defaultSession, {
    t, downloadsDir: () => app.getPath('downloads'), isAppContents: (contents) => Boolean(mainWindow && !mainWindow.isDestroyed() && contents === mainWindow.webContents),
  });
  // confidential (the privacy switch): the page writes nothing to the clipboard
  const allowed = (permission, url, details) => (permission === 'display-capture'
    ? displayCaptureAllowed(url, APP_URL, meetingArmedAt)
    : !permissionBlocked(permission, guard.getLevel()) && permissionAllowed(permission, url, APP_URL, details));
  session.defaultSession.setPermissionRequestHandler((wc, permission, callback, details) => {
    callback(allowed(permission, (details && details.requestingUrl) || wc.getURL(), details || {}));
  });
  session.defaultSession.setPermissionCheckHandler((wc, permission, requestingOrigin, details) =>
    allowed(permission, requestingOrigin || (wc && wc.getURL()) || '', details || {}));
  session.defaultSession.setDisplayMediaRequestHandler((request, callback) => {
    const armed = meetingArmedAt;
    meetingArmedAt = null; // one capture per arming
    const url = (request.frame && request.frame.url) || request.securityOrigin || '';
    if (!displayCaptureAllowed(url, APP_URL, armed)) {
      callback({});
      return;
    }
    desktopCapturer.getSources({ types: ['screen'] })
      .then((sources) => (sources.length ? callback({ video: sources[0], audio: 'loopback' }) : callback({})))
      .catch((e) => { logLine(`meeting: no screen source for the sound of this PC (${e.message})`); callback({}); });
  });
  require('./devtools-lock').lockDevTools({ app, Menu }); // installed app: no developer tools
  refreshMacMenu();
  createMainWindow();
  createTray();
  // Also when the engine cannot start: an old version is often the reason.
  // After the offline question of the first start (see offlineQuestionAnswered).
  offlineQuestionAnswered
    .then(() => new Promise((resolve) => setTimeout(resolve, 3000)))
    .then(() => updater.onStart())
    .catch((e) => logLine(`update check: ${e.message}`));

  // macOS: a click on the Dock icon. Also when only another window (a scheduled web task) is open.
  app.on('activate', openMainWindow);
}

function createMainWindow() {
  const iconPath = path.join(__dirname, 'assets', 'icon.ico');

  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1080,
    minHeight: 700,
    title: 'StarkLLM',
    backgroundColor: '#0a0d14',
    ...(process.platform === 'darwin' ? {} : { icon: iconPath }), // macOS takes the icon of the app
    show: true,
    autoHideMenuBar: true,
    webPreferences: {
      devTools: require('./devtools-lock').devToolsAllowed(app), nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
      preload: path.join(__dirname, 'preload.js'),
      spellcheck: true
    }
  });
  // a scheduled web task runs in a hidden window: it ends with the main window, so StarkLLM does not stay open unseen
  mainWindow.on('closed', () => webtask.shutdown());
  attachPageMenu(mainWindow, { Menu, isOffline: () => guard.isOffline() }); // right mouse button
  attachTextSize(mainWindow.webContents); // Ctrl+Plus/Minus/0: the text size of Settings > Look, not Electron's zoom
  // Windows is shutting down or the user signs out: no 'before-quit' then, the engine is asked to end here
  mainWindow.on('session-end', () => stopNativeEngine());

  // Load splash screen first
  splashShownAt = Date.now();
  mainWindow.loadFile(path.join(__dirname, 'splash.html'));

  // The engine starts at 'ready-to-show', or after 5 s if that never comes (seen on the MSI test with a locked
  // session: the start screen stayed at "Starting..." and nothing happened).
  let begun = false;
  const begin = async () => {
    if (begun || !mainWindow || mainWindow.isDestroyed()) return;
    begun = true;
    mainWindow.show();
    // once, at the first start: stay online (default) or go fully offline; the engine starts with the answer
    try {
      if (await askOfflineChoice({ dialog, guard, parent: mainWindow, log: logLine })) { applyOffline(); refreshTrayMenu(); }
    } catch (e) {
      logLine(`offline question: ${e.message}`);
    }
    offlineQuestionDone();
    startAndLoad();
  };
  mainWindow.once('ready-to-show', begin);
  setTimeout(begin, 5000);

  // No new app windows: a new window would get the desktop bridge (and with it the session token). Links to web sites
  // open in the user's browser; anything else is refused. (Before, a link whose text merely contained
  // "localhost:5173", or any non-web link, opened inside the app.)
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (isWebLink(url) && !sameOrigin(url, APP_URL)) shell.openExternal(url);
    return { action: 'deny' };
  });

  const contents = mainWindow.webContents;
  const ownPages = [pathToFileURL(path.join(__dirname, 'splash.html')).href, pathToFileURL(UNLOCK_PAGE).href];
  const navigate = (event, url) => {
    const what = navigation(url, { current: contents.getURL(), appUrl: APP_URL, ownPages });
    if (what === 'allow') return;
    // a file dropped outside the drop area, an answer of the engine, another scheme: the app stays where it is
    event.preventDefault();
    // a link in an answer or a document: the browser opens it
    if (what === 'browser') shell.openExternal(url);
    else if (what === 'install-ollama') installOllamaThenStart();
    else if (what === 'update') updater.check({ manual: true }).catch((e) => logLine(`update check: ${e.message}`));
    else if (what === 'retry') {
      // Retry also tries a new engine again at once, instead of a day after it failed
      forgetFailedUpdate();
      retryConnection();
    } else if (what === 'continue') showApp(); // not only the page: the data key and the session of "local" belong to it
  };
  contents.on('will-navigate', navigate);
  contents.on('will-redirect', (event, url, _inPage, isMainFrame) => { if (isMainFrame) navigate(event, url); });
  // the app has no frames
  contents.on('will-frame-navigate', (event) => { if (!event.isMainFrame) event.preventDefault(); });
  // the engine did not prove itself (engineGate) or went away while the window was open: say so instead of a blank page
  mainWindow.webContents.on('did-fail-load', (_event, code, _text, url, isMainFrame) => {
    if (!isMainFrame || code !== -20 || !sameOrigin(url, APP_URL)) return; // -20: blocked by the gate
    showUntrusted();
  });

  mainWindow.on('close', () => { if (!isQuitting) mainWindow = null; }); // the standard close on Windows
}

// fraction: 0..1 for a download with a known size (the bar then shows it), otherwise the bar is an animation.
function setSplashStatus(text, fraction) {
  if (!mainWindow || mainWindow.isDestroyed() || !mainWindow.webContents.getURL().startsWith('file:')) return;
  const f = typeof fraction === 'number' && Number.isFinite(fraction) ? Math.max(0, Math.min(1, fraction)) : null;
  mainWindow.webContents
    .executeJavaScript(`(function (t, v, f) {
      document.documentElement.lang = ${JSON.stringify(i18n.language())}; document.documentElement.dir = ${JSON.stringify(i18n.direction())};
      var s = document.getElementById('statusMsg'); if (s) s.textContent = t;
      var b = document.getElementById('versionBadge'); if (b) b.textContent = ${JSON.stringify(t('Desktop'))} + ' v' + v;
      var g = document.querySelector('.tagline'); if (g) g.textContent = ${JSON.stringify(t('Private, local-first AI for your documents'))};
      if (window.setProgress) window.setProgress(f);
    })(${JSON.stringify(text)}, ${JSON.stringify(app.getVersion())}, ${JSON.stringify(f)})`)
    .catch(() => {});
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.setProgressBar(f == null ? -1 : f);
}

// An engine that ends or hangs is started again (engine-watch-core.js); the app page stays and hears it (engine-back.js)
const engineBack = require('./engine-back').createEngineBack({ window: () => mainWindow, isApp: (url) => sameOrigin(url, APP_URL), keys: () => keyManager(),
  unlock: () => unlockEngine(), relock: () => { engineUnlocked = false; }, obtain: () => local.obtain(), askPassphrase, log: logLine });
const engineWatch = require('./engine-watch-core').createEngineWatch({ native: nativeEngine, log: logLine, down: engineBack.down, back: engineBack.back, restart: () => startEngine(APP_URL, () => {}),
  askAlive: (ms) => localFetch(`${apiUrl()}/alive`, { timeoutMs: ms }), power: () => require('electron').powerMonitor, // a hung engine
  gaveUp: () => showEngineProblem({ ok: false, native: true, stage: 'engine', warnings: [], detail: t('The StarkLLM engine stopped and could not be started again. Its log is in {log}.', { log: path.join(app.getPath('userData'), 'engine-native.log') }) }) });

// Starts Docker, Ollama and the engine (see engine.js), then shows the app or a page that says what is missing.
async function startAndLoad() {
  if (starting || engineWatch.busy()) return; // a restart of the watch under way finishes first
  starting = true; engineWatch.stop();
  let result;
  try {
    result = await startEngine(APP_URL, setSplashStatus);
  } catch (e) {
    result = { ok: false, stage: 'engine', detail: t('Unexpected error: {error}', { error: e.message }) };
  }
  starting = false; if (result.ok) engineWatch.started({ fresh: true });
  if (!mainWindow || mainWindow.isDestroyed()) return;
  if (result.ok && result.ollama && !result.warnings.length) {
    await showApp();
  } else {
    showEngineProblem(result);
  }
}

// The window opens the app only from an engine that proved itself right before (the gate checks again when it loads)
async function showUntrusted() {
  const r = await trust.check(onThisPc(APP_URL), { timeoutMs: PAGE_MS });
  const port = new URL(onThisPc(APP_URL)).port || 80;
  logLine(`the window did not open the engine: ${r.ok ? 'it proved itself meanwhile' : r.code}`);
  await showEngineProblem({ ok: false, native: new URL(apiUrl()).origin === new URL(onThisPc(APP_URL)).origin, stage: 'engine', warnings: [],
    detail: r.code === 'engine-not-ours' ? notOurs(port) : t('The StarkLLM engine did not start. Its log is in {log}.', { log: userPaths().log }) });
}

async function loadApp() {
  if (!(await ours(APP_URL))) { await showUntrusted(); return false; }
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.loadURL(APP_URL).catch(() => {}); // a refused load is answered by did-fail-load
  return true;
}

async function showEngineProblem(result) {
  const diagnosis = await diagnose({ ...result, firstDownload: result.ollama ? null : require('./first-download').firstDownloadHere({ saved: readSavedModels(), engineDir: engineDir() }), logFile: userPaths().log });
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(buildErrorPage(diagnosis)));
  // no engine or no Ollama: when a new version helps most (#574), so the update check does not wait a day for it
  if (updater && (!result.ok || !result.ollama)) updater.engineProblem().catch((e) => logLine(`update check: ${e.message}`));
}

// The start screen stays at least this long, so the logo is seen even when the engine is already running,
// and fades out instead of jumping to the app.
const SPLASH_MIN_MS = 1600;
const SPLASH_FADE_MS = 350;
let splashShownAt = 0;
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// The session of the account "local" of this PC (local-session.js)
const local = createLocalSession({
  ask: (body) => appRequest({ apiUrl: apiUrl(), secret: engineSecret(), path: '/api/v1/auth/desktop-session', body, fetchImpl: engineFetch('Sign-in of the local user at the engine on this computer') }),
  log: logLine
});
let questions = null; // native-confirm.js; without it nothing that needs a yes is done
const notDone = () => ({ error: 'cancelled', message: t('Nothing was changed.') });
// The phone link: the session of each account signed in in this window (account -> session), in memory only. A phone
// paired while an account was signed in here uses that account (Settings > Phone; several accounts on one PC).
const phoneSessions = new Map();

const whoIs = (token, purpose) => createAccountOf({ trust, guard, apiUrl })(token, purpose);
const accountOf = async (token) => ((await whoIs(token, 'Which account is signed in, for the phone link')) || { name: '' }).name;

async function keepPhoneSession(token) {
  const user = await accountOf(String(token || ''));
  if (user) phoneSessions.set(user, String(token));
  return user;
}

// a long session for a phone of this account (it outlives restarts; a new password or signing out here ends it)
async function phoneSessionFor(token) {
  try {
    const res = await appRequest({ apiUrl: apiUrl(), secret: engineSecret(), path: '/api/v1/auth/phone-session', headers: { authorization: `Bearer ${token}` }, fetchImpl: engineFetch('A session for a paired phone') });
    if (!res.ok) return '';
    return (await res.json()).access_token || '';
  } catch {
    return '';
  }
}

// Protection at rest (docs/encryption-design.md): the data key lives wrapped in the Windows key store, in the user's
// profile next to the data folder. The engine gets it in memory after it started; it never writes it down.
let dataKeys = null;
let engineUnlocked = false;      // the key has been handed to the engine in this run of the app
function keyManager() {
  if (!dataKeys) {
    dataKeys = new DataKeyManager({ dir: path.join(app.getPath('userData'), 'protection'), keyStore: keychain.keyStore() });
  }
  return dataKeys;
}

// Hands the key to the engine (if protection was set up on this PC). Returns { ok } or { error, message }.
async function unlockEngine(passphrase) {
  const keys = keyManager();
  if (!keys.status().hasKey) return { ok: true, skipped: true };
  if (!keys.status().passphrase && keychain.problem()) return keychain.problem(); // a Mac whose Keychain is closed: the key is still there
  try {
    const key = keys.load(passphrase);
    const r = await deliverKey({ apiUrl: apiUrl(), secret: engineSecret(), key });
    key.fill(0);
    if (!r.ok) {
      logLine(`protection: the engine refused the key (${r.error || r.status})`);
      if (r.error === 'engine-not-ours') return { error: r.error, message: notOurs(new URL(apiUrl()).port) };
      return { error: 'engine-refused', message: r.detail || `The engine refused the key (${r.status}).` };
    }
    logLine('protection: engine unlocked');
    engineUnlocked = true;
    return { ok: true };
  } catch (e) {
    logLine(`protection: key not available (${e.code || e.message})`);
    return { error: e.code || 'failed', message: e.message };
  }
}

function fromAppPage(event) {
  return event.senderFrame && sameOrigin(event.senderFrame.url, APP_URL);
}

// Settings > Protection. Only the app's own page may ask, and the key itself never goes to the page (the recovery
// key does, once, to be shown to the user).
function registerProtectionHandlers() {
  const guard = (fn) => async (event, ...args) => {
    if (!fromAppPage(event)) return { error: 'not-allowed' };
    try {
      return await fn(...args);
    } catch (e) {
      return { error: e instanceof DataKeyError || e instanceof KeyStoreError ? e.code : 'failed', message: e.message };
    }
  };
  const stored = (fn) => guard(async (...args) => { await keychain.need(); return fn(...args); }); // needs the key store: a Mac may ask for its Keychain now
  ipcMain.handle('protection:status', guard(() => keyStart.withNote(() => keyManager().status())));
  // keepOld: the user said that the recovery key of the earlier key is lost (its envelope is kept anyway)
  ipcMain.handle('protection:create-key', stored(async (opts) => {
    const { recoveryKey } = keyManager().create({ keepOld: Boolean(opts && opts.keepOld) });
    const unlocked = await unlockEngine();
    // the key is on this PC now, so its recovery key is shown also when the engine did not take it yet
    return unlocked.error ? { ...unlocked, recoveryKey } : { recoveryKey };
  }));
  ipcMain.handle('protection:unlock', guard(async (passphrase) => { if (!keyManager().status().passphrase) await keychain.need(); keyStart.unlockedByHand(); return unlockEngine(passphrase); }));
  ipcMain.handle('protection:recover', stored(async (recoveryKey) => recoverWith({
    keys: keyManager(), text: recoveryKey, unlockEngine,
    deliver: async (key) => {
      const r = await deliverKey({ apiUrl: apiUrl(), secret: engineSecret(), key });
      if (r.ok) engineUnlocked = true;
      return r;
    },
    engineStatus: async () => {
      try {
        const res = await engineFetch('Is protection on, for a recovery key')(`${apiUrl()}/api/v1/system/protection/status`, { headers: { authorization: `Bearer ${local.token}` }, signal: AbortSignal.timeout(8000) });
        return res.ok ? await res.json() : null;
      } catch {
        return null;
      }
    },
  })));
  // After a restore of a protected backup: the backup's key becomes this PC's key (the engine already has it).
  ipcMain.handle('protection:store-key', stored((keyBase64) => {
    const key = Buffer.from(String(keyBase64 || ''), 'base64');
    return keyManager().install(key);
  }));
  ipcMain.handle('protection:set-passphrase', stored(async (passphrase) => {
    const keys = keyManager();
    keys.enablePassphrase(passphrase, keys.load());
    return { ok: true };
  }));
  ipcMain.handle('protection:remove-passphrase', stored((passphrase) => {
    keyManager().disablePassphrase(passphrase);
    return { ok: true };
  }));
  // Protection switched off for good: remove the key (documents are plain again, nothing needs it).
  ipcMain.handle('protection:forget-key', guard(async () => {
    if (!questions || !(await questions.forgetKey())) return notDone();
    keyManager().forget();
    return { ok: true };
  }));
}

// The start-up passphrase (optional): the engine is locked again first, so that a container that kept running does not
// stay open, and the passphrase page is shown instead of the app until the key has been handed over.
const UNLOCK_PAGE = path.join(__dirname, 'unlock.html');
let unlockFlow = null;

function fromUnlockPage(event) {
  return event.senderFrame && event.senderFrame.url.split('?')[0] === pathToFileURL(UNLOCK_PAGE).href;  // ?lang=.. says the language
}

function registerUnlockHandlers() {
  unlockFlow = createUnlockFlow({ keys: keyManager(), unlockEngine, onUnlocked: () => showApp() });
  ipcMain.handle('unlock:submit', async (event, passphrase) => (fromUnlockPage(event) ? unlockFlow.submit(passphrase) : { error: 'not-allowed' }));
  ipcMain.handle('unlock:recover', async (event, recoveryKey) => (fromUnlockPage(event) ? unlockFlow.recover(recoveryKey) : { error: 'not-allowed' }));
}

// Letters from e-mail (docs/mail-import.md): the passwords of the mail accounts live only in the Windows key store
// (mail-secrets.js). The page hands a password over once and never gets it back; the engine gets it in memory.
let mailStore = null;
let mailDelivered = false;
function mailSecrets() {
  if (!mailStore) mailStore = new MailSecrets({ dir: path.join(app.getPath('userData'), 'protection'), keyStore: keychain.keyStore() });
  return mailStore;
}

const serviceKey = (file, more) => once(() => createCloudKey({ accountOf: whoIs, apiUrl, engineSecret, engineFetch, log: logLine, ...more,
  store: new CloudKeys({ dir: path.join(app.getPath('userData'), 'protection'), keyStore: keychain.keyStore(), file }) }));
const cloudKey = serviceKey('cloud-keys.json');
const searchKey = serviceKey('search-keys.json', { api: '/api/v1/search-key/internal', subject: 'the search service' }); // docs/search-key.md

function engineFetch(purpose) {
  return guard.wrapFetch(localFetch, 'local_engine', purpose);
}

async function deliverMailPasswords(ids, { fresh = [] } = {}) {
  const secrets = mailSecrets();
  const passwords = secrets.passwords(ids);
  const r = await deliverPasswords({ apiUrl: apiUrl(), secret: engineSecret(), passwords, fresh, fetchImpl: engineFetch('Mail passwords for the engine on this computer') });
  if (r.ok && r.known.length) mailDelivered = true;
  for (const id of r.unknown || []) secrets.remove(id);       // the account was removed in the engine
  if (!r.ok && Object.keys(passwords).length) logLine(`mail import: the engine refused the passwords (${r.status})`);
  return r;
}

function registerMailHandlers() {
  const allowed = (fn) => async (event, ...args) => {
    if (!fromAppPage(event)) return { error: 'not-allowed' };
    try {
      return await fn(...args);
    } catch (e) {
      return { error: e.code || 'failed', message: e.message };
    }
  };
  ipcMain.handle('mail:available', allowed(() => keyStart.withNote(() => ({ available: mailSecrets().available() }))));
  ipcMain.handle('mail:set-password', allowed(async (id, password) => {
    await keychain.need(); mailSecrets().set(id, password); // a Mac may ask for its Keychain now; without it nothing is saved
    // typed in just now: good for the server the account has now (a saved one is never sent to another server)
    const r = await deliverMailPasswords([Number(id)], { fresh: [Number(id)] });
    return r.ok ? { ok: true } : { error: 'engine-refused' };
  }));
  ipcMain.handle('mail:forget-password', allowed(async (id) => {
    mailSecrets().remove(id);
    await forgetPasswords({ apiUrl: apiUrl(), secret: engineSecret(), ids: [Number(id)], fetchImpl: engineFetch('Mail passwords: the engine forgets one') });
    return { ok: true };
  }));
  // Settings opens: the engine may have restarted since the start of the app and lost them
  ipcMain.handle('mail:deliver', allowed(async () => {
    const r = await deliverMailPasswords();
    return { ok: r.ok };
  }));
}

let quitLocked = false;
function lockEngineOnQuit() {
  app.on('before-quit', (event) => {
    const lock = keyManager().status().passphrase;
    if (quitLocked || (!lock && !mailDelivered && !cloudKey().pending() && !searchKey().pending())) return;
    event.preventDefault();                       // wait (briefly) until the engine has forgotten the keys and the mail passwords
    quitLocked = true;
    Promise.allSettled([
      lock ? lockEngine({ apiUrl: apiUrl(), secret: engineSecret() }) : null,
      mailDelivered ? forgetPasswords({ apiUrl: apiUrl(), secret: engineSecret(), fetchImpl: engineFetch('Mail passwords: the engine forgets them') }) : null,
      cloudKey().end(), searchKey().end()
    ]).finally(() => app.quit());
  });
}

// Automatic encrypted backup (backup-schedule.js): the desktop app drives it because the engine may not see the user's folders.
let scheduler = null;
function backupScheduler() {
  if (!scheduler) {
    scheduler = new BackupScheduler({
      dir: path.join(app.getPath('userData'), 'protection'),
      keyStore: keyManager().keyStore,
      getApi: async () => {
        const token = local.current();
        return token && (await trust.current(apiUrl())) ? { url: apiUrl(), token } : null;
      },
      notify: (title, body) => {
        try {
          if (Notification.isSupported()) new Notification({ title, body }).show();
        } catch {
          // a missing notification must not matter
        }
      },
      log: logLine
    });
  }
  return scheduler;
}

function registerBackupHandlers() {
  const guard = (fn) => async (event, ...args) => {
    if (!fromAppPage(event)) return { error: 'not-allowed' };
    try {
      return await fn(...args);
    } catch (e) {
      return { error: e.code || 'failed', message: e.message };
    }
  };
  ipcMain.handle('backup:status', guard(() => keyStart.withNote(() => backupScheduler().status())));
  ipcMain.handle('backup:choose-folder', guard(async () => {
    const r = await dialog.showOpenDialog(mainWindow, { properties: ['openDirectory', 'createDirectory'] });
    if (r.canceled || !r.filePaths[0]) return { canceled: true };
    chosen.add(r.filePaths[0]);
    return { folder: r.filePaths[0] };
  }));
  // the folder is the one of now or one the user chose in the dialog; another passphrase needs a yes
  const chosen = new Set();
  ipcMain.handle('backup:configure', guard(async (settings) => {
    const { folder, keep, intervalDays, passphrase } = settings || {};
    const now = backupScheduler().status();
    if (folder !== undefined && folder !== now.folder && !chosen.has(folder)) return notDone();
    if (passphrase && now.hasPassphrase && (!questions || !(await questions.newBackupPassphrase({ folder: folder || now.folder })))) return notDone();
    if (passphrase) await keychain.need();        // the passphrase goes to the key store, nowhere else
    return backupScheduler().configure({ folder, keep, intervalDays, passphrase });
  }));
  ipcMain.handle('backup:run-now', guard(() => backupScheduler().runNow()));
  ipcMain.handle('backup:save', guard(async ({ id, filename, token } = {}) => {
    const name = String(filename || '').replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 120);
    const r = await dialog.showSaveDialog(mainWindow, {
      defaultPath: path.join(app.getPath('documents'), name.endsWith('.starkbackup') ? name : 'starkllm.starkbackup'),
      filters: [{ name: 'StarkLLM', extensions: ['starkbackup'] }],
    });
    if (r.canceled || !r.filePath) return { canceled: true };
    return backupScheduler().saveByHand(id, r.filePath, typeof token === 'string' ? token : '');
  }));
  ipcMain.handle('backup:disable', guard(() => backupScheduler().disable()));
}

// Settings > Phone (phonelink.js): the Android app on the home network. Off until the user turns it on; it starts once
// the engine runs and stops while the app is fully offline.
let phoneLink = null;
const pairAttention = createPairAttention({ getWindow: () => mainWindow, open: () => openMainWindow(), app });   // a phone asking to pair
function phone() {
  if (!phoneLink) {
    phoneLink = createPhoneLink({
      dir: path.join(app.getPath('userData'), 'phone'),
      guard,
      getApi: () => ({ url: apiUrl(), token: local.current() }),
      engineReady: async () => engineWatch.up() && trust.current(apiUrl()), // not while the watch starts it again
      locked: () => require('./hello-lock').isLocked(), // the app lock: phones wait until StarkLLM is unlocked on the PC
      // tests of phones away from home in the home network: only connections through the relay (127.0.0.1) are taken
      ...(process.env.STARKLLM_PHONE_RELAY_ONLY === '1' ? { remoteAllowed: (address) => ['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(String(address)) } : {}),
      refreshToken: () => local.obtain(),   // as at the start of the app
      sessionFor: (user) => phoneSessions.get(user) || null,
      sessionExpired: (user) => phoneSessions.delete(user),
      renewSession: (session) => phoneSessionFor(session),   // a phone's own session, renewed while it is used
      // phones away from home (docs/phone-away.md); STARKLLM_RELAY_URL for tests
      relayUrl: process.env.STARKLLM_RELAY_URL || 'wss://relay.starkllm.com',
      createRelay: (opts) => require('./phone-relay').createRelayClient(opts),
      // the direct way for phones away from home, relay as fallback; the router port only if turned on (docs/phone-away.md)
      createDirect: (opts) => require('./phone-direct').createDirect(opts),
      portMapper: require('./port-map').createPortMapper({ guard, log: logLine }),
      seal: (text) => { // the encryption of the computer for the phones' sessions; asked when used
        if (!keychain.available()) throw new Error('the encryption of this computer is not available');
        return keychain.sealText(text).toString('base64');
      },
      unseal: (data) => keychain.openText(Buffer.from(data, 'base64')),
      log: logLine,
      version: app.getVersion(),
      onChange: () => { if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send('phone:changed'); if (phoneLink) pairAttention(phoneLink.status()); },
      // what the phone's "This PC" page shows; no paths, keys or file names
      pcStatus: () => {
        const b = backupScheduler().status();
        const p = keyManager().status();
        return {
          backup: { enabled: Boolean(b.enabled), running: Boolean(b.running), lastSuccess: b.lastSuccess || null, nextDue: b.nextDue || null,
            lastError: b.lastError ? { code: b.lastError.code || 'failed', at: b.lastError.at || null } : null },
          protection: { enabled: Boolean(p.hasKey), passphrase: Boolean(p.passphrase) },
          offline: guard.isOffline()
        };
      },
      // phones at the level "manage" (Settings > Phone)
      actions: {
        'backup-now': async () => {
          const r = await backupScheduler().runNow();
          return r && r.ok === false ? { ok: false, code: r.code || 'failed' } : { ok: true };
        },
        'go-offline': () => switchAppAndEngineOffline(true, 'phone')
      }
    });
  }
  return phoneLink;
}

function registerPhoneLinkHandlers() {
  const allowed = (fn) => async (event, ...args) => {
    if (!fromAppPage(event)) return { error: 'not-allowed' };
    keychain.ask().catch(() => {});               // a phone's session is sealed by the key store; nothing waits for it
    try {
      return await fn(...args);
    } catch (e) {
      return { error: 'failed', message: e.message };
    }
  };
  ipcMain.handle('phone:status', allowed(() => phone().status()));
  ipcMain.handle('phone:enable', allowed((on) => phone().setEnabled(Boolean(on))));
  const yes = async (what, name) => Boolean(questions) && questions.phone({ what, name });
  let browserOwner = { account: '', session: '' };
  // the account signed in in the window: also the owner of the browser window's favourites, history and downloads list
  ipcMain.handle('phone:user-session', allowed(async (token) => {
    const user = await keepPhoneSession(token);
    if (user === 'local' && String(token) !== local.token) {
      local.withPassword = String(token);       // its newest session: a new password ends the one before
      if (local.token) await local.obtain();  // still without a password, or not any more
    }
    browserOwner = accountAfter(browserOwner, { user, token: String(token || '') });
    webtask.setAccount(browserOwner.account);
    return { ok: Boolean(user) };
  }));
  // signing out in the window: the phones of that account are no longer paired; its browser window closes
  ipcMain.handle('phone:signed-out', allowed(async (token) => {
    browserOwner = { account: '', session: '' };
    webtask.setAccount('');
    const own = local.withPassword !== null && local.withPassword === String(token || '');
    if (own) local.withPassword = null;
    const user = await accountOf(String(token || ''));
    if (user === 'local' || !user) local.withPassword = null;   // also when the engine could not say whose it was
    if (!user) return { ok: false };
    phoneSessions.delete(user);
    phone().removeDevicesOf(user);
    return { ok: true };
  }));
  ipcMain.handle('phone:pair', allowed(async (token) => {
    const user = await keepPhoneSession(token);
    // without the account's name the phone would be a phone of the "local" account of this PC
    if (!user) return { error: 'no-account' };
    if (!(await yes('pair'))) return notDone();
    const session = await phoneSessionFor(String(token));
    const p = await phone().preparePairing({ user, session });
    return p.error ? p : { ...p, qr: qrMatrix(p.uri) };
  }));
  ipcMain.handle('phone:cancel-pair', allowed(() => phone().cancelPairing()));
  ipcMain.handle('phone:answer-pair', allowed((id, allow) => phone().answerPairing(String(id || ''), allow === true)));
  ipcMain.handle('phone:remove', allowed((id) => phone().removeDevice(String(id || ''))));
  ipcMain.handle('phone:set-level', allowed(async (id, level) => {
    const d = (phone().status().devices || []).find((x) => x.id === String(id || ''));
    if (level === 'manage' && d && d.level !== 'manage' && !(await yes('manage', d.name))) return notDone();
    return phone().setLevel(String(id || ''), String(level || ''));
  }));
  ipcMain.handle('phone:set-away', allowed(async (on) => (on && !phone().status().away && !(await yes('away')) ? notDone() : phone().setAway(Boolean(on)))));
  ipcMain.handle('phone:set-device-away', allowed((id, on) => phone().setDeviceAway(String(id || ''), Boolean(on))));
  ipcMain.handle('phone:set-direct', allowed((on) => phone().setDirect(Boolean(on))));
  ipcMain.handle('phone:set-port-map', allowed(async (on) => (on && !(await yes('router')) ? notDone() : phone().setPortMap(Boolean(on)))));
}

let backupTimer = null;
function startBackupSchedule() {
  if (backupTimer) return;
  const tick = () => backupScheduler().tick().catch((e) => logLine(`backup schedule: ${e.message}`));
  setTimeout(tick, 2 * 60 * 1000);                      // not while the app is still starting
  backupTimer = setInterval(tick, 30 * 60 * 1000);
}

async function showApp() {
  if (!(await ours(APP_URL))) { await showUntrusted(); return; }   // before any key, password or session
  if (!engineUnlocked) {
    if (keyManager().status().passphrase) { await askPassphrase(); return; } // its page calls showApp() again once the key is handed over
    // a Mac may be asking for its Keychain: the start waits a short while, then the app opens and takes the key later
    if (!keyManager().status().hasKey || (await keyStart.keyAtStart())) await unlockEngine();
  }
  await local.obtain();
  const rest = SPLASH_MIN_MS - (Date.now() - splashShownAt);
  if (rest > 0) await wait(rest);
  if (!mainWindow || mainWindow.isDestroyed()) return;
  await mainWindow.webContents.executeJavaScript("document.body.classList.add('leaving')").catch(() => {});
  await wait(SPLASH_FADE_MS);
  if (!(await loadApp())) return;
  // the backup passphrase and the phones' sessions are sealed by the key store: after its answer (keychain-start.js)
  keyStart.open(() => { startBackupSchedule(); phone().start().catch((e) => logLine(`phone link: ${e.message}`)); });
}

async function askPassphrase() { await lockEngine({ apiUrl: apiUrl(), secret: engineSecret() }); if (mainWindow && !mainWindow.isDestroyed()) mainWindow.loadFile(UNLOCK_PAGE, { query: { lang: i18n.language(), ...(process.platform === 'darwin' ? { computer: 'Mac' } : {}) } }); }

// The key store of the computer while the app starts (keychain-start.js): a Mac that asks for its Keychain holds nothing up
const keyStart = createKeychainStart({ keychain, t, log: logLine, dataDir: () => app.getPath('userData'), status: (text) => setSplashStatus(text), unlock: () => unlockEngine(),
  deliver: async () => { deliverMailPasswords().catch((e) => logLine(`mail import: ${e.message}`)); for (const key of [cloudKey, searchKey]) key().tidy().catch((e) => logLine(`cloud key: ${e.message}`)); },
  reload: () => { if (mainWindow && !mainWindow.isDestroyed() && sameOrigin(mainWindow.webContents.getURL(), APP_URL)) mainWindow.webContents.reload(); },
});

// "Install Ollama for me" on the what-is-missing page: download, check the signature, install, start again.
async function installOllamaThenStart() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  splashShownAt = Date.now();
  await mainWindow.loadFile(path.join(__dirname, 'splash.html'));
  try {
    await installOllama({ onStatus: setSplashStatus, log: logLine });
  } catch (e) {
    logLine(`Ollama install failed: ${e.message}`);
    await dialog.showMessageBox(mainWindow, { type: 'warning', title: 'StarkLLM', message: t('Ollama could not be installed.'), detail: e.message });
  }
  startAndLoad();
}

function retryConnection() {
  if (mainWindow && !mainWindow.isDestroyed()) {
    splashShownAt = Date.now();
    mainWindow.loadFile(path.join(__dirname, 'splash.html')).then(startAndLoad);
  }
}

// The tray takes tray-dark.ico on a dark taskbar and the app icon on a light one. Both are the gold mark now
// (scripts/gold_icon.py); the two names stay so that each taskbar can get its own drawing again.
function winTrayIcon() {
  return nativeTheme.shouldUseDarkColorsForSystemIntegratedUI ? 'tray-dark.ico' : 'icon.ico';
}

function createTray() {
  try {
    // macOS: a template image (black with transparency), drawn in the colour of the menu bar
    const mac = process.platform === 'darwin';
    const iconPath = path.join(__dirname, 'assets', mac ? 'trayTemplate.png' : winTrayIcon());
    let trayIcon = nativeImage.createFromPath(iconPath);
    if (trayIcon.isEmpty()) {
      // tray.png is the hinted 16 px mark; Electron takes tray@2x.png (32 px) on 200 % displays
      trayIcon = nativeImage.createFromPath(path.join(__dirname, 'assets', 'tray.png'));
    }
    tray = new Tray(trayIcon);
    // Windows: follow the taskbar when it switches between dark and light
    if (process.platform === 'win32') nativeTheme.on('updated', () => {
      if (tray && !tray.isDestroyed()) tray.setImage(nativeImage.createFromPath(path.join(__dirname, 'assets', winTrayIcon())));
    });

    tray.setToolTip(t('StarkLLM — Local AI Desktop'));
    refreshTrayMenu();

    // on macOS a click opens the menu
    if (!mac) tray.on('double-click', openMainWindow);
  } catch (err) {
    console.warn('System tray creation non-fatal error:', err.message);
  }
}

// The switch lives in the app and in the engine; Settings and the tray menu set both (engine-offline.js: "offline"
// wins, and the engine accepts the desktop app, whoever is signed in).
// "On" is at least offline (a confidential app stays confidential), "off" is connected.
function switchAppAndEngineOffline(on, from) {
  return switchAppAndEngineLevel(on ? morePrivate(guard.getLevel(), 'offline') : 'connected', from);
}

// The privacy switch (privacy-level.js): connected, offline (the fully offline switch) or confidential. One state for
// the page, the tray menu and a phone; the more private side of app and engine wins.
async function switchAppAndEngineLevel(level, from) {
  const on = level !== 'connected';
  if (on) webtask.stopForOffline(); // a web task that runs ends with the switch
  if (on) mcp.stopEverything(); // tool servers end with the offline switch (and read tools allowed for the session)
  const setEngine = (value) => setEngineLevel({
    fetchFn: engineFetch('Fully offline switch of the engine on this computer'),
    apiUrl: apiUrl(), secret: engineSecret(), level: value
  });
  const r = await switchLevel({ guard, level, setEngine });
  if (r.level === 'connected') mcp.startAgain(); // the tool servers that ran before the switch closed
  logLine(`privacy switch: ${r.level} (${from}); engine: ${r.engineError ? `${r.engineError} ${r.engineDetail || ''}`.trim() : r.engineLevel}`);
  webtask.setOffline(r.offline);
  applyOffline();
  refreshTrayMenu();
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send('privacy:level', r.level);
  // fully offline closes the phone link; back online, it opens again if the user turned it on
  if (phoneLink) phoneLink.start().catch((e) => logLine(`phone link: ${e.message}`));
  return r;
}

// Changing the engine needs a restart: the running engine is stopped and the other one started. Chats and documents
// stay the same (both use the same data folder).
async function chooseEngine(choice) {
  const { response } = await dialog.showMessageBox(mainWindow && !mainWindow.isDestroyed() ? mainWindow : undefined, {
    type: 'question',
    title: 'StarkLLM',
    message: t('Restart StarkLLM to change the engine?'),
    detail: t('The engine without Docker is the default and needs nothing else. Docker Desktop is for advanced users who already run it. Your chats and documents stay the same: both engines use the same data folder.'),
    buttons: [t('Restart now'), t('Later')],
    defaultId: 0,
    cancelId: 1
  });
  if (response !== 0) {
    refreshTrayMenu();
    return;
  }
  nativeEngine.writeEngineChoice(engineSettingsFile(), choice);
  logLine(`engine choice: ${choice} (tray menu), restarting`);
  isQuitting = true;
  app.relaunch();
  app.quit();
}

// Integrated graphics for the AI models (igpu.js): on by default where Ollama would leave them out; off from here.
// Ollama is restarted with the new setting at the next start of StarkLLM.
async function chooseIntegratedGpu(on) {
  const { response } = await dialog.showMessageBox(mainWindow && !mainWindow.isDestroyed() ? mainWindow : undefined, {
    type: 'question',
    title: 'StarkLLM',
    message: t('Restart StarkLLM to change this?'),
    detail: t('StarkLLM restarts Ollama (the local AI runtime) with the new setting. Your chats and documents are not affected.'),
    buttons: [t('Restart now'), t('Later')],
    defaultId: 0,
    cancelId: 1
  });
  if (response !== 0) {
    refreshTrayMenu();
    return;
  }
  integratedGpu.writeSetting(engineSettingsFile(), { mode: on ? 'auto' : 'off' });
  logLine(`integrated graphics: ${on ? 'on' : 'off'} (tray menu), restarting`);
  isQuitting = true;
  app.relaunch();
  app.quit();
}

// Rebuilt when a setting shown in it changes.
function refreshTrayMenu() {
  if (!tray) return;
  tray.setContextMenu(Menu.buildFromTemplate([
    {
      label: t('Open StarkLLM'),
      click: () => {
        if (mainWindow) {
          mainWindow.show();
          mainWindow.focus();
        } else {
          createMainWindow();
        }
      }
    },
    {
      label: t('Reload Application'),
      click: () => {
        retryConnection();
      }
    },
    { type: 'separator' },
    {
      label: guard && guard.isConfidential() ? t('Confidential: on (StarkLLM sends no documents out of this computer)')
        : guard && guard.isOffline() ? t('Fully offline: on (no connections)') : t('Fully offline: off'),
      type: 'checkbox',
      checked: Boolean(guard && guard.isOffline()),
      click: async (item) => {
        try {
          // more private at once; less private only after a yes (privacy-level.js)
          const yes = item.checked || !isLoosening(guard.getLevel(), 'connected')
            || await confirmLoosening({ dialog, parent: mainWindow && !mainWindow.isDestroyed() ? mainWindow : undefined, t });
          if (yes) await switchAppAndEngineOffline(item.checked, 'tray menu');
        } catch (e) {
          logLine(`fully offline (tray menu): ${e.message}`);
        }
        refreshTrayMenu(); // the check mark shows what is set, not what was clicked
      }
    },
    ...(process.platform === 'win32' ? [{
      // the engine without Docker is the default; Docker Desktop is for people who already run it (advanced)
      label: t('Use Docker Desktop for the engine (advanced)'),
      type: 'checkbox',
      checked: nativeEngine.engineMode({ choice: nativeEngine.readEngineChoice(engineSettingsFile()) }) === 'docker',
      enabled: !process.env.STARKLLM_ENGINE,
      click: (item) => chooseEngine(item.checked ? 'docker' : 'native').catch((e) => logLine(`engine choice: ${e.message}`))
    }] : []),
    // shown once StarkLLM has seen integrated graphics on this PC
    ...(process.platform === 'win32' && integratedGpu.readSetting(engineSettingsFile()).name ? [{
      label: t('Use the integrated graphics for AI'),
      type: 'checkbox',
      checked: integratedGpu.readSetting(engineSettingsFile()).mode !== 'off',
      click: (item) => chooseIntegratedGpu(item.checked).catch((e) => logLine(`integrated graphics: ${e.message}`))
    }] : []),
    ...(!updater.available ? [] : [{
      label: t('Check for Updates...'),
      enabled: !(guard && guard.isOffline()),
      click: () => updater.check({ manual: true }).catch((e) => logLine(`update check: ${e.message}`))
    },
    {
      label: t('Check for Updates on Start'),
      type: 'checkbox',
      checked: updater.isEnabled(),
      click: (item) => {
        updater.setEnabled(item.checked);
        refreshTrayMenu();
      }
    }]),
    { type: 'separator' },
    {
      label: t('Quit StarkLLM'),
      click: () => {
        isQuitting = true;
        app.quit();
      }
    }
  ]));
}

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

// the port on the home router (Settings > Phone) is removed before StarkLLM ends; at most 1.5 seconds (quit-guard.js ends the app after 2)
let phonePortReleased = false;
app.on('before-quit', (event) => {
  const portMap = phoneLink && phoneLink.status().direct.portMap.state;
  if (!phonePortReleased && (portMap === 'mapped' || portMap === 'mapping')) {
    event.preventDefault();
    phonePortReleased = true;
    isQuitting = true;
    Promise.race([phoneLink.release().catch(() => {}), new Promise((r) => setTimeout(r, 1500))]).finally(() => app.quit());
    return;
  }
  isQuitting = true;
  if (updater) updater.installOnQuit();
  if (phoneLink) phoneLink.stop();
  // the engine without Docker is a child of the app; Docker's engine keeps running as before
  stopNativeEngine();
});

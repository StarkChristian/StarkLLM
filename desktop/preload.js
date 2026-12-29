// The only bridge from the web UI to the desktop app: an update check for Settings > About, opening the knowledge-base
// folder, and the local session
// (single user, no sign-up), which is placed before the web UI starts so it opens signed in.
const { contextBridge, ipcRenderer, webUtils } = require('electron');

const localToken = () => ipcRenderer.sendSync('desktop:local-token') || null;
// a place of the permissions page as plain values: { kind, host | origin | id }
const plainSubject = (s) => ({ kind: String((s && s.kind) || ''), host: String((s && s.host) || ''), origin: String((s && s.origin) || ''), id: String((s && s.id) || '') });

try {
  const t = localToken();
  if (t && !window.localStorage.getItem('token')) window.localStorage.setItem('token', t);
} catch {
  // the web UI shows its login instead
}

// The language the user chose is kept by the page (local storage) and by the desktop app (userData/language.json).
// When the page's copy is gone, the desktop's is put back before the page starts, so the page never falls back to the
// language of Windows over a choice (frontend/src/i18n/index.js reads 'starkllm_language').
try {
  const saved = ipcRenderer.sendSync('desktop:saved-language');
  if (saved && !window.localStorage.getItem('starkllm_language')) window.localStorage.setItem('starkllm_language', String(saved));
} catch {
  // the page picks its language itself
}

contextBridge.exposeInMainWorld('starkllmDesktop', {
  onMac: process.platform === 'darwin',  // the texts say "Mac" instead of "PC" (frontend/src/i18n/thisComputer.js)
  // the interface language the user chose: dialogs and the tray menu of the desktop app follow it
  setCalendar: (calendar) => ipcRenderer.send('desktop:set-calendar', String(calendar || '')),
  setLanguage: (code, chosen) => ipcRenderer.send('desktop:set-language', String(code || ''), chosen === true),
  checkForUpdates: () => ipcRenderer.invoke('updates:check'),
  // a chat or an answer as PDF: printed by the desktop app, saved where the user chooses (docs/roadmap-2026-12.md, R1)
  exportPdf: (html, name) => ipcRenderer.invoke('export:pdf', String(html || ''), String(name || '')),
  // a file made by the chat page (Word ...), saved with the app's save dialog
  saveFile: (name, bytes) => ipcRenderer.invoke('export:save', String(name || ''), bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || [])),
  // tool servers (MCP) of the user (docs/roadmap-2026-12.md, R6): Settings and the tool card in the chat
  mcp: {
    list: () => ipcRenderer.invoke('mcp:list'),
    add: (s) => ipcRenderer.invoke('mcp:add', {
      name: String((s && s.name) || ''), transport: s && s.transport === 'http' ? 'http' : 'stdio', command: String((s && s.command) || ''),
      args: String((s && s.args) || ''), url: String((s && s.url) || ''),
      env: s && s.env && typeof s.env === 'object' ? Object.fromEntries(Object.entries(s.env).map(([k, v]) => [String(k), String(v)])) : {},
    }),
    remove: (id) => ipcRenderer.invoke('mcp:remove', String(id || '')),
    start: (id) => ipcRenderer.invoke('mcp:start', String(id || '')),
    stop: (id) => ipcRenderer.invoke('mcp:stop', String(id || '')),
    setTool: (id, tool, on) => ipcRenderer.invoke('mcp:set-tool', String(id || ''), String(tool || ''), Boolean(on)),
    enabledTools: (opts) => ipcRenderer.invoke('mcp:enabled-tools', opts && typeof opts === 'object' ? { model: String(opts.model || '') } : {}),
    // approval: { confirmed, checked, chatId, content, asked } from the tool card (tool-policy.js decides what is enough)
    call: (name, args, approval) => ipcRenderer.invoke('mcp:call', String(name || ''), args && typeof args === 'object' ? JSON.parse(JSON.stringify(args)) : {}, {
      confirmed: Boolean(approval && approval.confirmed), checked: Boolean(approval && approval.checked), chatId: String((approval && approval.chatId) || ''), content: Boolean(approval && approval.content),
      // the user's latest message: an n8n create fills what the call left out from it (desktop/n8n-fill.js)
      asked: String((approval && approval.asked) || '').slice(0, 2000),
    }),
    check: (name, chatId, args, content) => ipcRenderer.invoke('mcp:check', String(name || ''), String(chatId || ''), args && typeof args === 'object' ? JSON.parse(JSON.stringify(args)) : null, content === true),
    allowSession: (name, chatId) => ipcRenderer.invoke('mcp:allow-session', String(name || ''), String(chatId || '')),
    acceptChanges: (id) => ipcRenderer.invoke('mcp:accept-changes', String(id || '')),
    stopAll: () => ipcRenderer.invoke('mcp:stop-all'),
    audit: (limit) => ipcRenderer.invoke('mcp:audit', Number(limit) || 200),
  },
  // the user's own n8n through its MCP server (Settings › Local Tools; docs/connections.md, "n8n")
  n8n: {
    get: () => ipcRenderer.invoke('n8n:get'),
    save: (c) => ipcRenderer.invoke('n8n:save', {
      url: String((c && c.url) || ''), token: String((c && c.token) || ''), auth: c && c.auth === 'token' ? 'token' : '',
      hosts: Array.isArray(c && c.hosts) ? c.hosts.map((h) => String(h)) : String((c && c.hosts) || ''),
    }),
    // sign in with OAuth: n8n's own page opens in the browser (desktop/n8n-oauth.js)
    discover: (c) => ipcRenderer.invoke('n8n:discover', {
      url: String((c && c.url) || ''), hosts: Array.isArray(c && c.hosts) ? c.hosts.map((h) => String(h)) : String((c && c.hosts) || ''),
    }),
    signIn: (c) => ipcRenderer.invoke('n8n:signin', {
      url: String((c && c.url) || ''), hosts: Array.isArray(c && c.hosts) ? c.hosts.map((h) => String(h)) : String((c && c.hosts) || ''),
    }),
    cancelSignIn: () => ipcRenderer.invoke('n8n:signin-cancel'),
    connect: () => ipcRenderer.invoke('n8n:connect'),
    disconnect: () => ipcRenderer.invoke('n8n:disconnect'),
    openBackups: () => ipcRenderer.invoke('n8n:open-backups'),
    // is n8n there? ("Reconnect" and the panel's opening; desktop/n8n.js health)
    health: () => ipcRenderer.invoke('n8n:health'),
    // a step in the chat could not reach n8n: open the page of n8n the user needs (n8n, its MCP settings, the sign-in)
    openPage: (code) => ipcRenderer.invoke('n8n:open-page', String(code || '')),
    // the backups per workflow, and restoring one after the yes in the panel's dialog
    backups: () => ipcRenderer.invoke('n8n:backups'),
    restore: (backupId) => ipcRenderer.invoke('n8n:restore', String(backupId || '')),
  },
  // Settings › Connections (docs/connections.md): the catalog, installation, .mcpb bundles
  connections: {
    catalog: (lang) => ipcRenderer.invoke('connections:catalog', String(lang || 'en')),
    pickFolder: () => ipcRenderer.invoke('connections:pick-folder'),
    install: (id, values, opts) => ipcRenderer.invoke('connections:install', String(id || ''), JSON.parse(JSON.stringify(values || {})), { acknowledged: Boolean(opts && opts.acknowledged), lang: String((opts && opts.lang) || 'en') }),
    uninstall: (serverId) => ipcRenderer.invoke('connections:uninstall', String(serverId || '')),
    giveFolder: (serverId) => ipcRenderer.invoke('connections:give-folder', String(serverId || '')),
    chooseBundle: () => ipcRenderer.invoke('connections:choose-bundle'),
    // a dropped file: its path comes from Electron (webUtils), never from the page
    previewDroppedBundle: (file) => ipcRenderer.invoke('connections:preview-bundle', webUtils.getPathForFile(file)),
    hasPendingBundle: () => ipcRenderer.invoke('connections:has-pending'),
    pendingBundle: () => ipcRenderer.invoke('connections:pending-bundle'),
    installBundle: (token, values) => ipcRenderer.invoke('connections:install-bundle', String(token || ''), JSON.parse(JSON.stringify(values || {}))),
    onProgress: (cb) => {
      const handler = (_event, p) => cb(p);
      ipcRenderer.on('connections:progress', handler);
      return () => ipcRenderer.removeListener('connections:progress', handler);
    },
    onOpenBundle: (cb) => {
      const handler = () => cb();
      ipcRenderer.on('connections:open-mcpb', handler);
      return () => ipcRenderer.removeListener('connections:open-mcpb', handler);
    },
  },
  // files opened with StarkLLM in Explorer (open-with.js): the page sees a name and a token, never a path; the content
  // only after the user chose what to do with the file
  openWith: {
    files: () => ipcRenderer.invoke('open-with:files'),
    read: (token) => ipcRenderer.invoke('open-with:read', String(token || '')),
    dismiss: (token) => ipcRenderer.invoke('open-with:dismiss', String(token || '')),
    onFile: (cb) => {
      const handler = () => cb();
      ipcRenderer.on('open-with:file', handler);
      return () => ipcRenderer.removeListener('open-with:file', handler);
    },
  },
  openKnowledgeFolder: () => ipcRenderer.invoke('kb:open-folder'),
  // Settings > Letters from a folder: the folder dialog; the page gets the chosen path ({ folder } or { canceled })
  chooseFolder: () => ipcRenderer.invoke('watch:choose-folder'),
  // the chosen folder is added by the desktop app, with the session of the window
  addWatchFolder: (session, folder) => ipcRenderer.invoke('watch:add', String(session || ''), folder && typeof folder === 'object' ? JSON.parse(JSON.stringify(folder)) : {}),
  watchChosenOnly: () => ipcRenderer.invoke('watch:chosen-only'),
  // the login page: a new account
  registerAccount: (username, password) => ipcRenderer.invoke('auth:register', String(username || ''), String(password || '')),
  // "Record a meeting": the sound of this PC (an online call) can be recorded too, on Windows (loopback)
  meeting: {
    systemAudio: process.platform === 'win32',
    armSystemAudio: () => ipcRenderer.invoke('meeting:arm-system-audio'),
  },
  // download progress of an update: cb({ phase: 'downloading' | 'done', percent }); returns an unsubscribe function
  onUpdateStatus: (cb) => {
    const handler = (_event, status) => cb(status);
    ipcRenderer.on('updates:status', handler);
    return () => ipcRenderer.removeListener('updates:status', handler);
  },
  // Settings > Privacy: the fully offline switch of the app and the list of its outgoing connections
  getPrivacy: () => ipcRenderer.invoke('privacy:get'),
  setOffline: (on) => ipcRenderer.invoke('privacy:set-offline', Boolean(on)),
  // the privacy switch of the top bar: 'connected', 'offline' (the fully offline switch) or 'confidential'
  setPrivacyLevel: (level) => ipcRenderer.invoke('privacy:set-level', String(level)),
  // the engine watch (engine-watch-core.js): 'restarting' while the engine is started again, then 'running'
  onEngineState: (cb) => {
    const handler = (_event, state) => cb(state === 'restarting' ? 'restarting' : 'running');
    ipcRenderer.on('engine:state', handler);
    return () => ipcRenderer.removeListener('engine:state', handler);
  },
  onPrivacyLevel: (cb) => {
    const handler = (_event, level) => cb(level);
    ipcRenderer.on('privacy:level', handler);
    return () => ipcRenderer.removeListener('privacy:level', handler);
  },
  getNetworkLog: (limit) => ipcRenderer.invoke('privacy:log', limit),
  clearNetworkLog: () => ipcRenderer.invoke('privacy:clear-log'),
  localToken,
  // after a restored backup: a new session of the account "local" for the one the engine refused ({ token } or { error })
  renewSession: (refused) => ipcRenderer.invoke('desktop:renew-session', String(refused || '')),
  // Settings > Protection: the key is created, wrapped and handed to the engine by the desktop app; the page only
  // gets the recovery key (once, to show it) and answers.
  // Settings > Letters from e-mail: the password goes to the Windows key store of the desktop app (mail-secrets.js) and
  // from there to the engine's memory; the page cannot read it back
  mail: {
    available: () => ipcRenderer.invoke('mail:available'),
    setPassword: (id, password) => ipcRenderer.invoke('mail:set-password', Number(id) || 0, String(password || '')),
    forgetPassword: (id) => ipcRenderer.invoke('mail:forget-password', Number(id) || 0),
    deliver: () => ipcRenderer.invoke('mail:deliver'),
  },
  // Settings > Model, an online AI service: its key goes to the key store of the computer (cloud-key.js) and from there to
  // the engine's memory; the page learns that one is saved and for which address, never the key
  cloudKey: {
    status: (session) => ipcRenderer.invoke('cloud-key:status', String(session || '')),
    save: (session, key, address) => ipcRenderer.invoke('cloud-key:save', String(session || ''), String(key || ''), String(address || '')),
    remove: (session) => ipcRenderer.invoke('cloud-key:remove', String(session || '')),
    deliver: (session) => ipcRenderer.invoke('cloud-key:deliver', String(session || '')),
    signedOut: (session) => ipcRenderer.invoke('cloud-key:signed-out', String(session || '')),
  },
  // the user's own key of a search service (docs/search-key.md): the same, with the name of the service as its address
  searchKey: {
    status: (session) => ipcRenderer.invoke('search-key:status', String(session || '')),
    save: (session, key, service) => ipcRenderer.invoke('search-key:save', String(session || ''), String(key || ''), String(service || '')),
    remove: (session) => ipcRenderer.invoke('search-key:remove', String(session || '')),
    deliver: (session) => ipcRenderer.invoke('search-key:deliver', String(session || '')),
    signedOut: (session) => ipcRenderer.invoke('search-key:signed-out', String(session || '')),
  },
  // Settings > Backup: automatic weekly backup into a folder the user chooses (backup-schedule.js)
  backup: {
    status: () => ipcRenderer.invoke('backup:status'),
    chooseFolder: () => ipcRenderer.invoke('backup:choose-folder'),
    configure: (settings) => ipcRenderer.invoke('backup:configure', settings),
    runNow: () => ipcRenderer.invoke('backup:run-now'),
    // a backup made by hand: the app asks where and writes it ({ ok, name } or { canceled } or { error, message })
    save: ({ id, filename, token } = {}) => ipcRenderer.invoke('backup:save', { id: String(id || ''), filename: String(filename || ''), token: String(token || '') }),
    disable: () => ipcRenderer.invoke('backup:disable'),
  },
  // Settings > Phone: the phone link (phonelink.js). The page gets the QR code as squares to draw; the device tokens
  // never leave the desktop app.
  phoneLink: {
    status: () => ipcRenderer.invoke('phone:status'),
    setEnabled: (on) => ipcRenderer.invoke('phone:enable', Boolean(on)),
    // the session of the account signed in in this window: a phone paired now belongs to that account
    startPairing: (session) => ipcRenderer.invoke('phone:pair', String(session || '')),
    setUserSession: (session) => ipcRenderer.invoke('phone:user-session', String(session || '')),
    signedOut: (session) => ipcRenderer.invoke('phone:signed-out', String(session || '')),
    cancelPairing: () => ipcRenderer.invoke('phone:cancel-pair'),
    answerPairing: (id, allow) => ipcRenderer.invoke('phone:answer-pair', String(id || ''), allow === true),
    removeDevice: (id) => ipcRenderer.invoke('phone:remove', String(id || '')),
    setLevel: (id, level) => ipcRenderer.invoke('phone:set-level', String(id || ''), String(level || '')),
    setAway: (on) => ipcRenderer.invoke('phone:set-away', Boolean(on)),
    setDeviceAway: (id, on) => ipcRenderer.invoke('phone:set-device-away', String(id || ''), Boolean(on)),
    // phones away from home: the direct way first, and a port on the home router (UPnP / NAT-PMP)
    setDirect: (on) => ipcRenderer.invoke('phone:set-direct', Boolean(on)),
    setPortMap: (on) => ipcRenderer.invoke('phone:set-port-map', Boolean(on)),
    onChange: (cb) => {
      const handler = () => cb();
      ipcRenderer.on('phone:changed', handler);
      return () => ipcRenderer.removeListener('phone:changed', handler);
    },
  },
  // Ctrl/Cmd + Plus, Minus, 0 (text-size.js): one step of the text size of Settings > Look (1, -1, 0 = normal)
  textSize: {
    onStep: (cb) => {
      const handler = (_event, dir) => cb(dir);
      ipcRenderer.on('text-size:step', handler);
      return () => ipcRenderer.removeListener('text-size:step', handler);
    },
  },
  // "Your answer is ready" (answer-notice.js): the page names the chat, a click on the notice opens it
  answers: {
    allow: () => ipcRenderer.send('answer:allow'), // the user wants notices: macOS asks for its permission now
    ready: (place) => ipcRenderer.send('answer:ready', { workspaceId: Number(place && place.workspaceId) || 0, chatId: Number(place && place.chatId) || 0 }),
    onOpen: (cb) => {
      const handler = (_event, place) => cb(place);
      ipcRenderer.on('answer:open', handler);
      return () => ipcRenderer.removeListener('answer:open', handler);
    },
  },
  // Web tasks (docs/web-tasks.md): StarkLLM does a task on websites in its own browser window. Each step, each
  // question for the user and the answer come as events; the page answers questions with reply().
  // Who may do what (permissions.js): the user's levels per site and connection; widening asks in a dialog of the app
  permissions: {
    list: () => ipcRenderer.invoke('permissions:list'),
    levels: (subjects) => ipcRenderer.invoke('permissions:levels', Array.isArray(subjects) ? subjects.slice(0, 200).map(plainSubject) : []),
    set: (subject, cls, level) => ipcRenderer.invoke('permissions:set', plainSubject(subject), String(cls || ''), typeof level === 'string' ? level : ''),
    reset: (subject) => ipcRenderer.invoke('permissions:reset', plainSubject(subject)),
  },
  webTask: {
    // off on macOS (platform-features.js, which the sandboxed preload cannot load; webtask.js refuses anyway)
    available: process.platform !== 'darwin',
    start: (opts) => ipcRenderer.invoke('webtask:start', {
      task: String((opts && opts.task) || ''), model: String((opts && opts.model) || ''), language: String((opts && opts.language) || ''),
      previous: opts && opts.previous ? { task: String(opts.previous.task || ''), answer: String(opts.previous.answer || '') } : null,
      folder: opts && opts.folder ? String(opts.folder) : '',
      // a task with a project folder uses the browser only when the user switched the web task on too
      browser: Boolean(opts && opts.browser),
      // the user was told that the model is small and goes on with it
      smallOk: Boolean(opts && opts.smallOk),
      // a task of a temporary chat: its pages are not kept in the history of the window
      temporary: Boolean(opts && opts.temporary),
    }),
    // the temporary chat was closed: its running task ends
    temporaryClosed: () => ipcRenderer.invoke('webtask:temporary-closed'),
    // how the installed models suit web tasks ({ fits: { name: 'good' | 'limited' | 'unsuitable' | '' } }), and for one
    // model a stronger one that is already on this PC ({ fit, stronger }); nothing is downloaded
    modelFits: (models) => ipcRenderer.invoke('webtask:model-fits', (Array.isArray(models) ? models : []).slice(0, 40).map((m) => String(m || '').slice(0, 200))),
    modelAdvice: (model) => ipcRenderer.invoke('webtask:model-advice', String(model || '').slice(0, 200)),
    // the terminal: the project folder (chosen in the folder dialog), and undoing the file changes of the last task
    chooseFolder: () => ipcRenderer.invoke('webtask:choose-folder'),
    undo: (taskId) => ipcRenderer.invoke('webtask:undo', String(taskId || '')),
    reply: (qid, answer) => ipcRenderer.invoke('webtask:reply', String(qid || ''), {
      ok: Boolean(answer && answer.ok), text: String((answer && answer.text) || ''), remember: Boolean(answer && answer.remember),
      choice: answer && (answer.choice === 'accept' || answer.choice === 'necessary') ? answer.choice : '',
    }),
    // the user's choice for cookie banners (Settings): { cookies: 'accept' | 'necessary' | '' (not decided yet) }
    settings: () => ipcRenderer.invoke('webtask:settings'),
    setCookies: (value) => ipcRenderer.invoke('webtask:set-cookies', ['accept', 'necessary', ''].includes(value) ? value : 'invalid'),
    // the user's site rules (Settings): { rules: { host: 'allow' | 'block' } }; rule null removes one
    sites: () => ipcRenderer.invoke('webtask:sites'),
    setSiteRule: (host, rule) => ipcRenderer.invoke('webtask:site-rule', String(host || ''), rule === 'allow' || rule === 'block' ? rule : null),
    // local tools the user allowed (Settings): { origins: [{ origin, added, used }] }. Adding one asks in a dialog of the
    // app itself; the text is only what the user typed
    localTools: () => ipcRenderer.invoke('webtask:local-origins'),
    addLocalTool: (text) => ipcRenderer.invoke('webtask:local-origin-add', String(text || '').slice(0, 200)),
    removeLocalTool: (origin) => ipcRenderer.invoke('webtask:local-origin-remove', String(origin || '').slice(0, 200)),
    stop: () => ipcRenderer.invoke('webtask:stop'),
    // the user takes over the window and hands it back
    pause: () => ipcRenderer.invoke('webtask:pause'),
    resume: () => ipcRenderer.invoke('webtask:resume'),
    // the text of the page the window shows, to save it to the workspace
    pageText: () => ipcRenderer.invoke('webtask:page'),
    showWindow: () => ipcRenderer.invoke('webtask:show'),
    // the user's own browser window; url: the page whose button the user clicked in the chat
    openBrowser: (url) => ipcRenderer.invoke('webtask:open-browser', typeof url === 'string' ? url.slice(0, 2000) : ''),
    // the colours of the chosen theme for the browser window (checked in webtask-titlebar.js)
    theme: (colours) => ipcRenderer.invoke('webtask:theme', colours && typeof colours === 'object' ? { ...colours } : null),
    // scheduled web tasks (docs/roadmap-2026-12.md, R5): looking only, run by the desktop app
    schedules: {
      list: () => ipcRenderer.invoke('webtask:schedules'),
      add: (opts) => ipcRenderer.invoke('webtask:schedule-add', {
        task: String((opts && opts.task) || ''), model: String((opts && opts.model) || ''), language: String((opts && opts.language) || ''),
        rule: opts && opts.rule ? { every: String(opts.rule.every || ''), time: String(opts.rule.time || ''), weekday: Number(opts.rule.weekday) } : null,
        workspaceId: Number(opts && opts.workspaceId) || null, signedIn: Boolean(opts && opts.signedIn),
      }),
      setSignedIn: (id, on) => ipcRenderer.invoke('webtask:schedule-signed-in', String(id || ''), Boolean(on)),
      setEnabled: (id, enabled) => ipcRenderer.invoke('webtask:schedule-enabled', String(id || ''), Boolean(enabled)),
      remove: (id) => ipcRenderer.invoke('webtask:schedule-remove', String(id || '')),
      runNow: (id) => ipcRenderer.invoke('webtask:schedule-run', String(id || '')),
      onChange: (cb) => {
        const handler = () => cb();
        ipcRenderer.on('webtask:schedules-changed', handler);
        return () => ipcRenderer.removeListener('webtask:schedules-changed', handler);
      },
    },
    clearData: () => ipcRenderer.invoke('webtask:clear-data'),
    onEvent: (cb) => {
      const handler = (_event, e) => cb(e);
      ipcRenderer.on('webtask:event', handler);
      return () => ipcRenderer.removeListener('webtask:event', handler);
    },
  },
  protection: {
    status: () => ipcRenderer.invoke('protection:status'),
    createKey: (opts) => ipcRenderer.invoke('protection:create-key', { keepOld: Boolean(opts && opts.keepOld === true) }),
    unlock: (passphrase) => ipcRenderer.invoke('protection:unlock', passphrase),
    recover: (recoveryKey) => ipcRenderer.invoke('protection:recover', recoveryKey),
    storeKey: (keyBase64) => ipcRenderer.invoke('protection:store-key', keyBase64),
    setPassphrase: (passphrase) => ipcRenderer.invoke('protection:set-passphrase', passphrase),
    removePassphrase: (passphrase) => ipcRenderer.invoke('protection:remove-passphrase', passphrase),
    forgetKey: () => ipcRenderer.invoke('protection:forget-key'),
  },
  // the app lock with Windows Hello / Touch ID (hello-lock.js); turning it on or off asks Windows Hello first
  appLock: {
    status: () => ipcRenderer.invoke('app-lock:status'),
    setEnabled: (on) => ipcRenderer.invoke('app-lock:set-enabled', Boolean(on)),
    setMinutes: (minutes) => ipcRenderer.invoke('app-lock:set-minutes', Number(minutes)),
  },
});

// The start-up passphrase page (unlock.html) is a local file, not the app: it gets its own two calls and nothing else.
if (window.location.protocol === 'file:' && window.location.pathname.endsWith('unlock.html')) {
  contextBridge.exposeInMainWorld('starkllmUnlock', {
    submit: (passphrase) => ipcRenderer.invoke('unlock:submit', passphrase),
    recover: (recoveryKey) => ipcRenderer.invoke('unlock:recover', recoveryKey),
  });
}

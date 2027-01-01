// The app lock with Windows Hello (Touch ID on a Mac) in the window: the rules are in hello-lock-core.js.
// While StarkLLM is locked, a lock page lies over the whole window (the app keeps running under it, nothing is lost), the
// keys do not reach the app, its title stays "StarkLLM", other windows (the built-in browser) are hidden, and phones are
// refused (phonelink.js asks isLocked()). On a Mac where Touch ID is truly absent the lock switches itself off when asked.
// Settings > Protection turns it on (off by default). StarkLLM stores no PIN or password: Windows Hello or Touch ID only
// says yes or no.
//
// Windows: Windows Hello is asked through UserConsentVerifier (WinRT) by the Windows PowerShell that is part of Windows,
// started with a fixed command (helloScript); no native module, nothing installed. The Hello window belongs to Windows.
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const { t, language, direction } = require('./i18n');
const { createLockState, helloResult, helloScript } = require('./hello-lock-core');
const { system32 } = require('./programs');

const PAGE = path.join(__dirname, 'hello-lock.html');
const TICK_MS = 15 * 1000;
const ASK_MS = 2 * 60 * 1000;
const AVAILABLE_MS = 60 * 1000;

let state = null;
const isLocked = () => Boolean(state && state.isLocked());

function runHello(mode, message) {
  const exe = system32('powershell.exe');   // the full path in %SystemRoot%\System32, never one of PATH
  return new Promise((resolve) => {
    execFile(exe, ['-NoProfile', '-NonInteractive', '-Command', helloScript(mode)],
      { windowsHide: true, timeout: mode === 'check' ? 20 * 1000 : ASK_MS, env: { ...process.env, STARKLLM_HELLO_MSG: message || '' } },
      (_err, stdout) => resolve(helloResult(stdout)));
  });
}

// how this system checks the person: windows (Windows Hello), mac (Touch ID) or none
// Mac: how many fingers are enrolled for this user (bioutil -c of macOS, e.g. "User 501:<tab>2 biometric template(s)");
// only the line of this uid counts; anything else is null (not known: StarkLLM stays locked)
function fingersFrom(stdout, uid = typeof process.getuid === 'function' ? process.getuid() : null) {
  if (!Number.isInteger(uid)) return null;
  for (const line of String(stdout || '').split(/\r*\n/)) {
    const m = line.match(/^User (\d+):[\t ]+(\d+) biometric template\(s\)$/);
    if (m && Number(m[1]) === uid) return Number(m[2]);
  }
  return null;
}
function enrolledFingers() {
  return new Promise((resolve) => {
    execFile('/usr/bin/bioutil', ['-c'], { timeout: 5000 }, (_err, stdout) => resolve(fingersFrom(stdout)));
  });
}

function platformLock(platform, systemPreferences, fingers = enrolledFingers) {
  if (platform === 'win32') return { kind: 'windows', available: () => runHello('check'), verify: () => runHello('verify', t('Unlock StarkLLM')) };
  if (platform === 'darwin' && systemPreferences && typeof systemPreferences.promptTouchID === 'function') {
    return {
      kind: 'mac',
      available: async () => (systemPreferences.canPromptTouchID() ? 'available' : 'not-set-up'),
      // at unlock: canPromptTouchID is also false after too many wrong fingers, so it alone never switches the lock off
      reach: async (settings) => {
        if (systemPreferences.canPromptTouchID()) return 'available';
        if (!settings.touchIdAtEnable) return 'absent';
        return (await fingers()) === 0 ? 'absent' : 'locked-out';
      },
      verify: () => systemPreferences.promptTouchID(t('unlock StarkLLM')).then(() => 'ok', () => 'canceled'),
    };
  }
  return { kind: 'none', available: async () => 'not-supported', verify: async () => 'not-supported' };
}

function pageTexts(kind) {
  const mac = kind === 'mac';
  return {
    title: t('StarkLLM is locked'),
    intro: t('Your chats and documents stay hidden until you unlock.'),
    button: mac ? t('Unlock with Touch ID') : t('Unlock with Windows Hello'),
    waiting: mac ? t('Waiting for Touch ID...') : t('Waiting for Windows Hello...'),
    signIn: t('You can also open StarkLLM by locking the computer (Windows key + L) and signing in to Windows again.'),
    errors: {
      canceled: t('Not unlocked. Try again.'),
      'not-set-up': mac ? t('Touch ID is not set up on this Mac.') : t('Windows Hello is not set up on this computer. Set it up in Windows Settings > Accounts > Sign-in options.'),
      busy: t('Busy. Try again in a moment.'),
      'too-many': t('Too many tries. Try again later.'),
      blocked: t('The lock is turned off on this computer by your organisation.'),
      failed: t('Not unlocked. Try again.'),
      'locked-out': t('Touch ID is blocked after too many tries. Lock your Mac screen (Ctrl+Cmd+Q) and unlock it with your Mac password, or reconnect the keyboard with Touch ID, then try again.'),
    },
  };
}

function register({ ipcMain, app, fromApp, getWindow, log = () => {}, electron = require('electron'), lock = platformLock(process.platform, electron.systemPreferences) }) {
  const { WebContentsView, powerMonitor, BrowserWindow, dialog } = electron;
  const file = path.join(app.getPath('userData'), 'app-lock.json');
  let saved = {};
  try {
    saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    // first use: off
  }
  state = createLockState({
    settings: saved,
    save: (s) => {
      try { fs.writeFileSync(file, JSON.stringify(s)); } catch (e) { log(`app lock: settings not saved (${e.message})`); }
    },
  });
  let availableAt = 0;
  let availableWas = null;
  const available = async () => {
    if (availableWas === null || Date.now() - availableAt > AVAILABLE_MS) {
      availableWas = await lock.available();
      availableAt = Date.now();
    }
    return availableWas;
  };

  let cover = null;       // { win, view } while locked
  let asked = false;      // the question was asked once by itself since StarkLLM locked
  const usable = (w) => Boolean(w && !w.isDestroyed());

  function fit() {
    if (!cover || !usable(cover.win)) return;
    const b = cover.win.getContentBounds();
    cover.view.setBounds({ x: 0, y: 0, width: b.width, height: b.height });
  }

  function askByItself() {
    if (!cover || asked || !usable(cover.win) || !cover.win.isFocused() || cover.view.webContents.isLoading()) return;
    asked = true;
    cover.view.webContents.send('hello-lock:ask');
  }

  // the lock page over the window while locked, none when not
  function refresh() {
    const win = getWindow();
    if (state.isLocked() && usable(win) && !(cover && cover.win === win)) {
      if (cover) refreshOff();
      const view = new WebContentsView({ webPreferences: { preload: path.join(__dirname, 'hello-lock-preload.js'), sandbox: true, contextIsolation: true, nodeIntegration: false, devTools: require('./devtools-lock').devToolsAllowed(app), spellcheck: false, partition: 'starkllm-lock' } });
      view.setBackgroundColor('#0a0d14');
      view.webContents.on('will-navigate', (e) => e.preventDefault());
      view.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
      view.webContents.on('did-finish-load', () => { if (cover && cover.view === view) { view.webContents.focus(); askByItself(); } });
      win.contentView.addChildView(view);
      cover = { win, view };
      fit();
      win.setTitle('StarkLLM');
      view.webContents.loadFile(PAGE).catch((e) => log(`app lock: page not shown (${e.message})`));
    } else if (!state.isLocked() && cover) {
      refreshOff();
    }
    if (state.isLocked()) hideOthers();
    else showOthers();
  }
  function refreshOff() {
    const { win, view } = cover;
    cover = null;
    try { if (usable(win)) win.contentView.removeChildView(view); } catch { /* the window is gone */ }
    try { view.webContents.close(); } catch { /* closed already */ }
    if (usable(win)) win.webContents.focus();
  }

  function lockedNow() {
    asked = false;
    log('app lock: locked');
    refresh();
  }

  const visible = (w) => usable(w) && w.isVisible() && !w.isMinimized();
  function returned() {
    if (!visible(getWindow())) return;
    const was = state.isLocked();
    if (state.back() && !was) lockedNow();
  }

  function attach(win) {
    for (const ev of ['resize', 'maximize', 'unmaximize', 'enter-full-screen', 'leave-full-screen']) win.on(ev, fit);
    for (const ev of ['minimize', 'hide', 'closed']) win.on(ev, () => state.away());
    for (const ev of ['restore', 'show']) win.on(ev, returned);
    win.on('focus', () => {
      returned();
      if (cover && cover.win === win) { cover.view.webContents.focus(); askByItself(); }
    });
    win.on('page-title-updated', (e) => { if (state.isLocked()) e.preventDefault(); });
    win.webContents.on('before-input-event', (e) => { if (state.isLocked()) e.preventDefault(); });
    returned();   // a window opened again from the tray: the time away ends here (or StarkLLM locks now)
    refresh();
  }

  // the other windows (the built-in browser, a text window) are hidden while locked and shown again after; windows that
  // were hidden already (a scheduled web task) stay as they are
  const hidden = new Set();
  function hideOthers() {
    if (!state.isLocked() || !BrowserWindow) return;
    for (const w of BrowserWindow.getAllWindows()) {
      if (w === getWindow() || !usable(w) || !w.isVisible()) continue;
      hidden.add(w);
      w.hide();
    }
  }
  function showOthers() {
    for (const w of hidden) if (usable(w)) w.showInactive();
    hidden.clear();
  }

  // a new main window (also after it was closed to the tray) is covered before its page shows anything; another window
  // that shows itself while locked is hidden until StarkLLM is unlocked
  app.on('browser-window-created', (_e, win) => setImmediate(() => {
    if (!usable(win)) return;
    if (win === getWindow()) { attach(win); return; }
    win.on('show', () => { if (state.isLocked() && win !== getWindow()) { hidden.add(win); win.hide(); } });
    hideOthers();
  }));
  if (powerMonitor) {
    // the PC is locked or goes to sleep: StarkLLM locks at once
    for (const ev of ['lock-screen', 'suspend']) powerMonitor.on(ev, () => { if (state.lockNow()) lockedNow(); });
    powerMonitor.on('lock-screen', () => state.screenLocked());
    // signed in to Windows again while Windows Hello could not be asked: StarkLLM opens (hello-lock-core.js)
    powerMonitor.on('unlock-screen', () => { if (state.signedInAgain()) { log('app lock: opened after signing in to Windows again'); refresh(); } });
    for (const ev of ['unlock-screen', 'resume']) powerMonitor.on(ev, returned);
  }
  const timer = setInterval(() => {
    let idle = 0;
    try { idle = powerMonitor ? powerMonitor.getSystemIdleTime() : 0; } catch { /* not known: only the window counts */ }
    if (state.tick(idle)) lockedNow();
  }, TICK_MS);
  if (timer.unref) timer.unref();

  function tellSwitchedOff() {
    const win = getWindow();
    const message = t('Touch ID is not available, so the lock was switched off. Your Mac account still protects your data.');
    if (!dialog) return;
    const shown = usable(win) ? dialog.showMessageBox(win, { type: 'info', message, buttons: ['OK'] }) : dialog.showMessageBox({ type: 'info', message, buttons: ['OK'] });
    Promise.resolve(shown).catch(() => {});
  }

  const fromLockPage = (event) => Boolean(cover && event.sender === cover.view.webContents);
  ipcMain.handle('hello-lock:texts', (event) => (fromLockPage(event) ? { lang: language(), dir: direction(), ...pageTexts(lock.kind) } : null));
  ipcMain.handle('hello-lock:unlock', async (event) => {
    if (!fromLockPage(event)) return { error: 'not-allowed' };
    availableWas = null;
    const r = await state.unlock(lock.verify, { ...(lock.reach ? { reach: lock.reach } : {}), signIn: lock.kind === 'windows' });
    log(`app lock: ${r.switchedOff ? 'Touch ID not available, the lock switched itself off' : r.ok ? 'unlocked' : `not unlocked (${r.error})`}`);
    refresh();
    if (r.switchedOff) tellSwitchedOff();
    return r;
  });

  const status = async () => ({ kind: lock.kind, available: lock.kind === 'none' ? 'not-supported' : await available(), locked: state.isLocked(), ...state.settings() });
  ipcMain.handle('app-lock:status', async (event) => (fromApp(event) ? status() : { error: 'not-allowed' }));
  ipcMain.handle('app-lock:set-enabled', async (event, on) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    availableWas = null;
    const r = await state.setEnabled(on, { available, verify: lock.verify, touchId: lock.kind === 'mac' });
    if (r.ok) log(`app lock: ${state.settings().enabled ? 'on' : 'off'}`);
    return r.ok ? { ok: true, ...(await status()) } : r;
  });
  ipcMain.handle('app-lock:set-minutes', async (event, minutes) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    const r = state.setMinutes(minutes);
    return r.ok ? { ok: true, ...(await status()) } : r;
  });
  return { isLocked, lockNow: () => { if (state.lockNow()) lockedNow(); } };
}

module.exports = { register, isLocked, platformLock, pageTexts, fingersFrom };

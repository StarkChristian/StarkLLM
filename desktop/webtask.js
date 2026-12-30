// Web tasks (docs/web-tasks.md): StarkLLM's own browser window, in which the local AI model does a task on websites
// while the user watches. The loop and its rules are in webtask-core.js; this file is the Electron part:
//  * a separate window with its own storage ("persist:starkllm-web"): no access to the user's own browser, its
//    sign-ins or its cookies, and none to StarkLLM's own page or token;
//  * every request of the window goes through the network layer (netguard.js, feature "web_task"): recorded in the
//    network log and refused while StarkLLM is fully offline; requests of web pages to this PC or the home network are
//    refused (a page must not reach the engine, Ollama or a router);
//  * no permissions (camera, microphone, location, notifications ...), no pop-up windows; downloads only when the user
//    starts one, with the save dialog, never during a web task;
//  * tabs, favourites, history, find in page, zoom and a downloads list like other browsers (docs/browser-features.md;
//    the rules in browser-core.js); the lists are kept per StarkLLM account, encrypted with Windows;
//  * the AI model is the local Ollama on this PC; the chat page shows each step, asks the user's yes before risky
//    clicks and hands passwords, payments and CAPTCHAs to the user (IPC "webtask:*"); each task works in a tab of its own;
//  * with a project folder the user chose in a folder dialog, the terminal (terminal-core.js): files and commands in
//    that folder only, each change and command after the user's yes, the file changes can be undone afterwards.
//    Commands run as the user, with the user's rights, without the secrets of StarkLLM's own environment;
//  * scheduled web tasks (schedule-core.js) run in a hidden window and only look.
const { app, BrowserWindow, WebContentsView, ipcMain: barIpc, session, dialog, Notification, shell, Menu, clipboard, systemPreferences, screen } = require('electron');
const keychain = require('./keychain-gate');
const fs = require('fs');
const os = require('os');
const { engineBase } = require('./native-engine');
const path = require('path');
const { spawn, execFile } = require('child_process');
// runTask stops at paying, buying and moving money: the user's own step, never a click (webtask-userstep.js)
const { runTask, findingsOf } = require('./webtask-core');
const { readSettings, writeCookies } = require('./webtask-settings');
const { taskLanguage } = require('./task-language');
const { createTerminal, commandEnv } = require('./terminal-core');
const { boxFor, sweep: sweepBoxes } = require('./terminal-box'); // the wall around the commands: off until its helper is released
const { namesOtherPlace } = require('./safe-path');
const schedule = require('./schedule-core');
const browser = require('./browser-core');
const start = require('./browser-start');
const { words } = require('./webtask-bar-words');
const frame = require('./webtask-frame');
const titleBar = require('./webtask-titlebar');
const { createLine } = require('./webtask-line');
const { createIcons } = require('./webtask-icons');
const { withoutPasskeys } = require('./webtask-passkey');
const PAGE_PRELOAD = path.join(__dirname, 'webtask-page-preload.js'); // no passkeys in a task's pages (zh W13)
const chatPlace = require('./webtask-place').createChatPlace(() => screen, browser.chatBesideTask);
const { PAGE_SCRIPT, pageCall, untilQuiet } = require('./webtask-page');
const { createHold } = require('./webtask-effect');
const { plainHost } = require('./webtask-rules');
const { modelHost, remoteOf } = require('./model-host');
const { modelProfile, visionInstalled, suitableInstalled, readToldSmall, rememberToldSmall, readModelSettings, plannerOf, suitabilityOf, adviceFor } = require('./webtask-model');
const { getShared, isLocalTarget } = require('./netguard');
const localAllow = require('./local-allow');
const perms = require('./permissions');
const { featureOn } = require('./platform-features');
const { t, language, dateLocale } = require('./i18n');
const contextSize = require('./context-size');

const { onThisPc } = require('./local-address');
const { system32 } = require('./programs');
const OLLAMA_URL = onThisPc(process.env.STARKLLM_OLLAMA_URL || 'http://127.0.0.1:11434', { ipv6: false });
const PARTITION = 'persist:starkllm-web';
// scheduled runs have a storage of their own, kept nowhere: none of the user's sign-ins, unless the user allowed it for a
// schedule
const SCHEDULED_PARTITION = 'starkllm-web-scheduled';
// the world of the page reader (webtask-page.js) inside a page: the page's own scripts cannot see or change it
const READER_WORLD = 1077;
// names are looked up only for what is opened; a covered window is no hidden one (Windows occlusion: its clicks never
// arrived, MSI real app 17 Dec, 13 of 34 tasks), added to any features already off
if (app && app.commandLine) app.commandLine.appendSwitch('dns-prefetch-disable');
if (app && app.commandLine) app.commandLine.appendSwitch('disable-features', [app.commandLine.getSwitchValue('disable-features'), 'CalculateNativeWinOcclusion'].filter(Boolean).join(','));
// the interface languages; a task is answered in its own language when that can be told (task-language.js, §53)
const LANGUAGE_NAMES = { en: 'English', de: 'German', es: 'Spanish', fr: 'French', it: 'Italian', tr: 'Turkish', ar: 'Arabic', fa: 'Persian', zh: 'Chinese', ja: 'Japanese' };

let win = null;
let current = null; // { id, signal, sender, scheduled?, tabId? }
let lastTaskTab = null; // the tab of the last task: a follow-up goes on there
let lastTerminal = null; // the terminal of the last task, for "Undo the file changes"
let lastTerminalTask = '';
const running = new Set(); // child processes of commands that run now
let stopTask = async () => {}; // 'webtask:stop', also for the strip of the window (set in register)
let userStarting = false; // the user's own task is starting: no scheduled run begins meanwhile
const pending = new Map(); // question id -> resolve
const nativeQuestions = new Map(); // question id -> { type, folder, ...what is shown, asking } (a command, a file that runs)
const foldersOfThisRun = new Set(); // chosen in the folder dialog, or confirmed natively, since StarkLLM started
// "Stop" (or closing the window) and no end after this long: a second "Stop" lets the run go (the chat's own wait)
const STOP_GRACE_MS = 4000; // a little under the chat's own wait (WEB_TASK_STOP_GRACE_MS), so its second stop counts
const sessionsReady = new Map(); // partition -> its session
const hold = createHold(); // requests that wait for the user's yes
const notSent = new Set(); // addresses of refused requests: no "could not be opened" page for them
const foundLocal = new Set(); // hosts whose address turned out to be this PC or the home network (netguard.js)
const icons = createIcons({ blocked: (host) => isLocalTarget(host) || foundLocal.has(host), changed: () => { if (win && !win.isDestroyed()) win.webContents.send('webbar:icons', icons.sites()); } });
let leftSite = ''; // a site the rules do not allow, that the task was about to load
let lastTaskPrivate = false; // the last task read files of the user or pages of a signed-in site
const cloudAllowed = new Set(); // cloud models the user allowed for web tasks, since StarkLLM started
let lastTaskLocal = ''; // the local tool the last task worked in ('' for a task on the internet)
let ownPorts = () => []; // the ports of StarkLLM itself (set in register): never a "local tool"

function hostOf(url) { try { return plainHost(new URL(url).hostname); } catch { return ''; } }

// a host of a test of this program itself (never in an installed StarkLLM)
function testHost(host) { return !app.isPackaged && String(process.env.STARKLLM_WEBTASK_TEST_HOSTS || '').split(',').includes(host); }

function isWeb(url) { return /^https?:\/\//i.test(String(url || '')); }

// ── The user's lists (favourites, history, downloads), per StarkLLM account ──
// The account comes from the app page (main.js, after sign-in); another account or signing out closes the window.
let account = '';
let profile = null;
let saveTimer = null;

// keychain-gate.js: a Mac is asked for its Keychain in the background; until the yes the lists are in memory only
const sealer = () => { try { return keychain.shared().sealer(); } catch { return null; } };
let profileSealed = false;
function getProfile() {
  if (profile && !profileSealed && keychain.shared().available()) profile = null; // the key store opened meanwhile: the saved lists
  if (!profile) {
    const s = sealer();
    profileSealed = Boolean(s);
    profile = browser.createProfile({ dir: path.join(app.getPath('userData'), 'browser'), account, seal: s && s.seal, unseal: s && s.unseal });
  }
  return profile;
}

function saveProfile() {
  if (saveTimer) { clearTimeout(saveTimer); saveTimer = null; }
  try { if (profile) profile.save(); } catch { /* the next change tries again */ }
}

function touched() {
  if (saveTimer) clearTimeout(saveTimer);
  saveTimer = setTimeout(saveProfile, 1500);
}

function setAccount(user) {
  const next = String(user || '');
  if (next === account && profile) return;
  saveProfile();
  if (next !== account && win && !win.isDestroyed()) win.close();
  if (next !== account) icons.clear();
  account = next;
  perms.setAccount(next);
  profile = null;
  localCache = null;
}

// ── Local tools the user allowed (Settings > Privacy & network; the rules are in local-allow.js) ──
// Per StarkLLM account, empty at first. Only 'webtask:local-origin-add' adds to it, after the user's yes in a dialog of
// the main process; no page, no task and no AI model can.
let localCache = null;
// a number picker takes no typing (MSI round 12, W10: bahn.de "Stunden"): the arrow keys, as often as needed, then read back
async function spinTo(wc, i, spin, text) {
  const want = /^\s*-?\d+\s*$/.test(String(text)) ? Number(text) : NaN;
  if (!Number.isFinite(want) || want < spin.min || want > spin.max || Math.abs(want - spin.now) > 100) throw new Error('the field did not take the value');
  for (let k = 0, key = want > spin.now ? 'Up' : 'Down'; k < Math.abs(want - spin.now); k++) sendInput(wc, { type: 'keyDown', keyCode: key }, { type: 'keyUp', keyCode: key });
  await sleep(150);
  const now = await inPage(wc, `window.__starkllm.spinNow(${Number(i)})`).catch(() => null);
  if (!now || now.now !== want) throw new Error('the field did not take the value');
}
function localFile() { return path.join(app.getPath('userData'), 'webtask-local.json'); }

function localList() {
  if (!localCache) localCache = localAllow.readList(localFile(), account);
  return localCache;
}

function writeLocalList(list) {
  localAllow.writeList(localFile(), account, list);
  localCache = null;
}

// the listed local tool an address belongs to, or '' (never while fully offline: web pages are off then)
function localFor(url) {
  const o = isWeb(url) ? localAllow.originOfRequest(url) : '';
  return o && !getShared().isOffline() && localAllow.isListed(localList(), o) ? o : '';
}

// the local tool a tab was opened for ('' for an ordinary tab); a tab is one or the other for as long as it lives
function localOfTab(id) {
  const v = views.get(id);
  return (v && v.local) || '';
}

function localOfContents(wcId) {
  for (const v of views.values()) if (v.local && !v.view.webContents.isDestroyed() && v.view.webContents.id === wcId) return v.local;
  return '';
}

// A local tool has a storage of its own, and every request of it is asked here: only the tool itself, only from a tab
// that was opened for it, only while it is listed. The storage of ordinary pages (prepareSession) knows no exception.
function prepareLocalSession(origin) {
  const partition = localAllow.partitionOf(origin);
  const ses = session.fromPartition(partition);
  if (sessionsReady.has(partition)) return ses;
  sessionsReady.set(partition, ses);
  getShared().attachSession(ses, {
    feature: 'web_task_local',
    onlyOrigin: (details) => localAllow.originOfRequest(details.url) === origin
      && localAllow.mayRequest({ url: details.url, tabOrigin: localOfContents(details.webContentsId), list: localList() }),
    hold: holdRequest,
  });
  ses.setPermissionRequestHandler((_wc, _permission, callback) => callback(false));
  ses.setPermissionCheckHandler(() => false);
  ses.on('will-download', (event, item) => refuseDownload(event, item, 'local tool'));
  if (getShared().isOffline()) cutOff(ses);
  return ses;
}

// the entry is taken away: its tabs close (a task working there ends), and what the tool stored in StarkLLM's browser goes
function removeLocal(origin) {
  const o = String(origin || '');
  writeLocalList(localList().filter((e) => e.origin !== o));
  for (const [id, v] of Array.from(views)) if (v.local === o) closeTab(id);
  if (current && current.local === o) { current.signal.stopped = true; current.signal.resume(); if (current.abortCall) current.abortCall(); }
  if (lastTaskLocal === o) lastTaskLocal = '';
  const ses = sessionsReady.get(localAllow.partitionOf(o));
  if (ses && ses.clearStorageData) ses.clearStorageData().catch(() => {});
}

// a link of a local tool that would open a new window: the tool's own pages in the same tab, nothing else
function localOpenHandler(wc, origin, later = setImmediate) {
  return ({ url }) => {
    if (isWeb(url) && localAllow.originOfRequest(url) === origin) later(() => { if (!wc.isDestroyed()) wc.loadURL(url).catch(() => {}); });
    return { action: 'deny' };
  };
}

// ── Downloads: only the user's, with the save dialog; never during a web task or a scheduled run ──
const downloadItems = new Map(); // list id -> DownloadItem of this run
const allowedOnce = new Set(); // addresses of risky files the user chose to save anyway

function refuseDownload(event, item, why) {
  event.preventDefault();
  getShared().record({ feature: 'web_task', host: hostOf(item.getURL()), purpose: 'Download in the StarkLLM browser window', outcome: 'blocked', error: why });
}

function onDownload(event, item, wc) {
  const url = item.getURL();
  const tabId = tabOfContents(wc);
  const name = browser.safeFileName(item.getFilename());
  const rule = browser.downloadRule({ userTab: Boolean(win && !win.isDestroyed() && tabId != null), taskWorks: taskWorksIn(tabId),
    offline: getShared().isOffline(), risky: browser.isRiskyFile(name), allowedOnce: allowedOnce.has(url) });
  if (rule.action === 'refuse') return refuseDownload(event, item, rule.why);
  if (rule.action === 'warn') {
    event.preventDefault();
    dialog.showMessageBox(win, {
      type: 'warning',
      title: t('Save the download'),
      message: t('{name} can run programs or change your computer.', { name }),
      detail: t('Only save it if you trust {site}.', { site: hostOf(url) }),
      buttons: [t('Cancel'), t('Save anyway')],
      defaultId: 0,
      cancelId: 0,
    }).then((r) => {
      if (r.response !== 1 || wc.isDestroyed()) return;
      allowedOnce.add(url);
      wc.downloadURL(url);
    }).catch(() => {});
    return undefined;
  }
  allowedOnce.delete(url);
  item.setSaveDialogOptions({ title: t('Save the download'), defaultPath: path.join(app.getPath('downloads'), name) });
  const p = getProfile();
  const d = p.addDownload({ name, host: hostOf(url) });
  downloadItems.set(d.id, item);
  touched();
  let lastSent = 0;
  item.on('updated', (_e, _state) => {
    p.updateDownload(d.id, { path: item.getSavePath(), received: item.getReceivedBytes(), total: item.getTotalBytes(), name: path.basename(item.getSavePath() || name),
      state: 'progressing' });
    if (Date.now() - lastSent > 500) { lastSent = Date.now(); sendBar(); }
  });
  item.once('done', (_e, state) => {
    downloadItems.delete(d.id);
    const where = item.getSavePath();
    p.updateDownload(d.id, { path: where, received: item.getReceivedBytes(), total: item.getTotalBytes(), name: where ? path.basename(where) : name,
      state: state === 'completed' ? 'completed' : state === 'cancelled' ? 'cancelled' : 'interrupted' });
    // the save dialog was cancelled: nothing was saved, nothing to list
    if (state === 'cancelled' && !where) p.removeDownload(d.id);
    touched();
    sendBar();
  });
  sendBar();
  return undefined;
}

// the page a task (not paused) works on now, by the number of its web contents
function taskContents() {
  if (!current || current.signal.paused || current.signal.stopped) return -1;
  if (current.scheduled) return bgWin && !bgWin.isDestroyed() ? bgWin.webContents.id : -1;
  const wc = current.tabId != null ? viewOf(current.tabId) : null;
  return wc ? wc.id : -1;
}

// a page or a frame of a site the user's rules block: not loaded at all while a task works there
function refuseFrame(details) {
  if (details.resourceType !== 'mainFrame' && details.resourceType !== 'subFrame') return false;
  if (details.webContentsId === undefined || details.webContentsId !== taskContents()) return false;
  const host = hostOf(details.url);
  if (perms.levels().siteRule(host) !== 'block') return false;
  if (details.resourceType === 'mainFrame') { leftSite = host; remember(details.url); }
  return true;
}

function remember(url) {
  if (notSent.size > 200) notSent.clear();
  notSent.add(String(url));
}

// a request that waits for the user's yes (webtask-effect.js)
function holdRequest(details) {
  const held = hold.check(details);
  return held ? held.then((yes) => { if (!yes) remember(details.url); return yes; }) : null;
}

function prepareSession(partition = PARTITION) {
  const ses = session.fromPartition(partition);
  if (sessionsReady.has(partition)) return ses;
  sessionsReady.set(partition, ses);
  getShared().attachSession(ses, {
    feature: 'web_task',
    blockLocal: true,
    allowLocal: testHost,
    found: (details, late) => {
      if (foundLocal.size > 500) foundLocal.clear();
      foundLocal.add(hostOf(details.url));
      if (late) leaveLocal(details);
    },
    refuse: refuseFrame,
    hold: holdRequest,
    headers: withoutPasskeys, // no passkey dialog of the system in a task (zh W13)
  });
  ses.setPermissionRequestHandler((_wc, _permission, callback) => callback(false));
  ses.setPermissionCheckHandler(() => false);
  ses.on('will-download', onDownload);
  if (getShared().isOffline()) cutOff(ses);
  return ses;
}

// fully offline: nothing of this session reaches a network, also what does not pass the request rules (WebTransport, a
// worker, a connection that is already open)
function cutOff(ses) {
  try { if (ses.enableNetworkEmulation) ses.enableNetworkEmulation({ offline: true }); } catch { /* the request rules hold */ }
  try { if (ses.closeAllConnections) ses.closeAllConnections().catch(() => {}); } catch { /* closed with the pages */ }
}

// A link with target="_blank" or a window.open() of the page while a task works there (2.5.0 acceptance test:
// "Öffnungszeiten" on serviceportal.aachen.de did nothing): never a new window; a web address opens in the same page,
// like a normal click, so it goes through the same checks (will-navigate, the network layer, and the site rules of a
// task, which look at the page after each step). The page is loaded after the handler has returned, not from inside
// it, so the refused new window cannot take the navigation with it. Anything but http/https is dropped.
function openHereHandler(wc, later = setImmediate) {
  return ({ url }) => {
    if (isWeb(url)) {
      later(() => {
        if (!wc.isDestroyed()) wc.loadURL(url).catch(() => {});
      });
    }
    return { action: 'deny' };
  };
}

// The same for a tab of the user's window: a new tab, as in other browsers (browser.linkTarget decides)
function openLinkHandler(wc, tabId, later = setImmediate) {
  const here = openHereHandler(wc, later);
  return (details) => {
    const where = browser.linkTarget({ taskWorksHere: taskWorksIn(tabId), full: tabs.full(), disposition: details.disposition });
    if (where === 'here') return here(details);
    if (isWeb(details.url)) later(() => { if (win && !win.isDestroyed()) newTab('user', details.url, { activate: where === 'new-tab', afterActive: true }); });
    return { action: 'deny' };
  };
}

// "aachen.de" -> https://aachen.de, a web address as it is, anything else -> a DuckDuckGo search
function addressOf(text) {
  const s = String(text || '').trim();
  if (!s) return '';
  if (/^https?:\/\//i.test(s)) return s;
  if (!/\s/.test(s) && /^[^/]+\.[a-z]{2,}(:\d+)?(\/.*)?$/i.test(s)) return `https://${s}`;
  return `https://duckduckgo.com/?q=${encodeURIComponent(s)}`;
}

// ── Tabs: one page view per tab under the bar (webtask-bar.html); only the active one is shown ──
const tabs = browser.createTabs();
const views = new Map(); // tab id -> { view, failedUrl }
const ui = { panel: '', find: false, findText: '', findTab: null, found: null, steps: false };

function viewOf(id) { const v = views.get(id); return v && !v.view.webContents.isDestroyed() ? v.view.webContents : null; }

function tabOfContents(wc) { for (const [id, v] of views) if (v.view.webContents === wc) return id; return null; }

// the page the user sees now (the hidden window of scheduled runs has no tabs)
function activePage() { return tabs.active == null ? null : viewOf(tabs.active); }

// a task works in this tab now (not paused by the user)
function taskWorksIn(tabId) { return Boolean(current && !current.scheduled && current.tabId === tabId && !current.signal.paused); }

// the tab shows the start page of the window itself (browser-start.js): its own page stays hidden
function onStart(id = tabs.active) {
  const wc = viewOf(id);
  return Boolean(wc) && start.showsStart({ url: wc.getURL(), failed: views.get(id).failedUrl, local: localOfTab(id), loading: wc.isLoading(), id, kind: (tabs.get(id) || {}).kind, task: current });
}

function showsFavouritesBar() {
  const p = getProfile();
  return p.showBar && p.favourites().length > 0;
}

// the width of the open panel beside the page; 0: none, or it covers the page (a narrow window)
const panelSide = () => (ui.panel && win && !win.isDestroyed() ? frame.panelWidth(win.getContentSize()[0]) : 0);
const pageCovered = () => Boolean(ui.panel) && !panelSide();

function layout() {
  if (!win || win.isDestroyed()) return;
  const [w, h] = win.getContentSize();
  const top = browser.topHeight({ favouritesBar: showsFavouritesBar(), find: ui.find, local: Boolean(localOfTab(tabs.active)) });
  for (const [id, v] of views) {
    const shown = id === tabs.active && !pageCovered() && !onStart(id);
    v.view.setBounds(frame.pageBounds({ width: w, height: h, top, space: frameOf(id).space, side: panelSide(), rtl: ['ar', 'fa'].includes(language()), steps: ui.steps, working: frameOf(id).mode === 'working' }));
    v.view.setVisible(shown);
  }
  placeShield();
}

// ── The frame around the page while the AI works (webtask-frame.js decides, webtask-bar.html paints) ──
let shield = null; // the transparent view above the page: the user's clicks end there, the task's input does not
let shieldState = ''; // 'trying', 'ok' (it is see-through) or '' (no shield yet)
let shieldFails = process.env.STARKLLM_NO_SHIELD ? 9 : 0; // tries that did not show a see-through shield; 3 = without one
let barGone = false; // the bar's page crashed: no strip with its buttons, so no shield either
let nudgedUntil = 0; // the user just clicked or typed while the AI works: the strip asks "Do you want to take over?"
let sendingInput = false; // a key or click of the task is sent right now
let placedKey = '';

function frameOf(tabId) {
  const v = views.get(tabId);
  return frame.frameOf({ task: current, tabId, crashed: Boolean(v && v.crashed), waiting: Boolean(current && frame.waitsForUser(current.id, pending.keys())) });
}

// what the window shows now (no frame in another tab or while a panel covers the page)
function frameNow() { return tabs.active == null || pageCovered() || barGone ? frame.OFF : frameOf(tabs.active); }

const frameKey = () => `${tabs.active} ${frameNow().mode} ${frameNow().space} ${onStart()} ${ui.steps}`;

function placeShield() {
  placedKey = frameKey();
  const page = views.get(tabs.active);
  if (!frameNow().shield || !page || shieldFails >= 3) return dropShield();
  const at = page.view.getBounds();
  if (!shield || shield.webContents.isDestroyed()) {
    shieldState = 'trying';
    shield = new WebContentsView({ webPreferences: { devTools: require('./devtools-lock').devToolsAllowed(app), preload: path.join(__dirname, 'webtask-overlay-preload.js'), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } });
    const wc = shield.webContents;
    shield.setBackgroundColor('#00000000');
    wc.on('will-navigate', (event) => event.preventDefault());
    wc.setWindowOpenHandler(() => ({ action: 'deny' }));
    wc.on('before-input-event', (event, input) => onKey(wc, event, input));
    // it crashed: the page is free again (the next change of the window makes a new one)
    wc.on('render-process-gone', () => { dropShield(); shield = null; setImmediate(() => { if (!wc.isDestroyed()) wc.close(); }); });
    trySeeThrough(shield);
  }
  // until it has shown that it is see-through: a few pixels of the frame's space, never over the page
  const to = shieldState === 'ok' ? at : { x: 0, y: at.y, width: frame.EDGE, height: frame.EDGE };
  if (JSON.stringify(shield.getBounds()) !== JSON.stringify(to)) { hidePointer(); shield.setBounds(to); }
  const kids = win.contentView.children;
  if (kids[kids.length - 1] !== shield) win.contentView.addChildView(shield); // on top
  return undefined;
}

// A shield that is not see-through (a graphics driver, a system) would hide the page: it is tried beside the page first.
// The fallback is no shield: the frame and the strip stay, keys and clicks in the page are held back by onKey and onMouse.
async function trySeeThrough(view) {
  const wc = view.webContents;
  let ok = null;
  try {
    await wc.loadFile(path.join(__dirname, 'webtask-overlay.html'));
    const limit = new Promise((resolve) => setTimeout(resolve, 3000, null));
    const picture = await Promise.race([wc.capturePage(), limit]);
    ok = picture ? frame.seeThrough(picture.toBitmap()) : null;
  } catch { /* no picture: not known */ }
  if (shield !== view) return;
  if (ok) { shieldState = 'ok'; if (win && !win.isDestroyed()) layout(); return; }
  shieldFails = ok === false ? 9 : shieldFails + 1;
  dropShield();
  shield = null;
  if (!wc.isDestroyed()) wc.close();
  if (shieldFails < 3) setTimeout(() => { if (win && !win.isDestroyed()) layout(); }, 2000); // no picture (a hidden window): again
}

function dropShield() {
  hidePointer();
  if (shield && win && !win.isDestroyed() && win.contentView.children.includes(shield)) win.contentView.removeChildView(shield);
}

// ── The AI's pointer: where the next click or text goes, drawn in the shield (the real pointer is not touched) ──
let pointer = null; // the point it is at, in px of the page view; null: not shown

function sendPointer(p) { if (shield && !shield.webContents.isDestroyed()) shield.webContents.send('weboverlay:pointer', p); }

function hidePointer() {
  if (pointer) sendPointer({ type: 'hide' });
  pointer = null;
}

// only in a page in which the user sees the AI work (not in scheduled runs, a hidden window or another tab)
function pointerOn(wc) {
  return Boolean(frameNow().shield && wc === activePage() && shield && shieldState === 'ok' && win.isVisible() && !win.isMinimized());
}

function reducedMotion() { try { return systemPreferences.getAnimationSettings().prefersReducedMotion; } catch { return false; } }

// at: the middle of the element as the page measures it (CSS px). Returns how long the glide takes.
function movePointer(wc, at, jump = false) {
  if (!pointerOn(wc)) return 0;
  const to = at && browser.pointOf(at, wc.getZoomFactor());
  const size = shield.getBounds();
  if (!frame.inView(to, size)) { hidePointer(); return 0; }
  const from = pointer || { x: Math.round(size.width / 2), y: Math.round(size.height / 2) };
  if (pointer && from.x === to.x && from.y === to.y) return 0;
  const ms = jump ? 0 : frame.glideMs(from, to, reducedMotion() || !VISIBLE_STEPS);
  pointer = to;
  sendPointer({ type: 'move', ...to, fromX: from.x, fromY: from.y, ms });
  return ms;
}

function nudge() {
  if (Date.now() < nudgedUntil) return;
  nudgedUntil = Date.now() + 4000;
  sendBar();
  setTimeout(sendBar, 4050);
}

// A key in the page or in the shield: the shortcuts of the window; while the AI works, the user's other keys do not
// reach the page (Esc takes over). The task's own keys do.
function onKey(wc, event, input) {
  if (sendingInput) return;
  const s = browser.shortcutOf(input);
  if (s) { event.preventDefault(); command(s.action, s.n).catch(() => {}); return; }
  if (!frameNow().shield || !(wc === activePage() || (shield && wc === shield.webContents))) return;
  const rule = frame.keyRule(input);
  if (rule === 'pass') return;
  event.preventDefault();
  if (rule === 'take-over') takeOver();
  else if (rule === 'strip') focusBar('strip');
  else if (input.type === 'keyDown') nudge();
}

// The user's mouse in the page while the AI works, where the shield does not catch it (the wheel stays free there)
function onMouse(wc, event, mouse) {
  if (sendingInput || !frameNow().shield || wc !== activePage()) return;
  event.preventDefault();
  if (mouse.type === 'mouseDown') nudge();
}

function sendInput(wc, ...events) {
  sendingInput = true;
  try { for (const e of events) wc.sendInputEvent(e); } finally { sendingInput = false; }
}

// "Take over" in the strip, or Esc: like the button of the chat
function takeOver() {
  if (!current || current.scheduled || current.signal.paused) return;
  current.signal.paused = true;
  sendBar();
  const wc = activePage();
  if (wc) wc.focus();
}

// the task goes on in its own tab, in sight (not behind another tab or a panel)
function handBack() {
  showTaskTab();
  current.signal.resume();
  sendBar();
}

function titleOfTab(id) {
  const wc = viewOf(id);
  if (!wc || onStart(id)) return wc ? t('Start page') : ''; // Electron calls the empty page "about:blank"
  const url = wc.getURL();
  const v = views.get(id);
  return wc.getTitle() && !String(url).startsWith('data:') ? wc.getTitle() : hostOf(v && v.failedUrl ? v.failedUrl : url) || t('New tab');
}

function urlOfTab(id) {
  const wc = viewOf(id);
  if (!wc) return '';
  const now = wc.getURL();
  const v = views.get(id);
  if (isWeb(now) && v) v.failedUrl = '';
  return now.startsWith('data:') && v && v.failedUrl ? v.failedUrl : now;
}

function barState() {
  if (!win || win.isDestroyed()) return null;
  const wc = activePage();
  const h = wc && wc.navigationHistory;
  const p = getProfile();
  const url = tabs.active == null ? '' : urlOfTab(tabs.active);
  const taskTabState = (id) => (current && !current.scheduled && current.tabId === id ? (current.signal.paused ? 'paused' : 'running') : '');
  return {
    tabs: tabs.list.map((x) => {
      const pc = viewOf(x.id);
      return { id: x.id, title: titleOfTab(x.id), url: urlOfTab(x.id), loading: Boolean(pc && pc.isLoading()), task: taskTabState(x.id) };
    }),
    active: tabs.active,
    url,
    title: wc ? wc.getTitle() : '',
    loading: Boolean(wc && wc.isLoading()),
    canBack: Boolean(h && h.canGoBack()),
    canForward: Boolean(h && h.canGoForward()),
    task: tabs.active != null ? taskTabState(tabs.active) : '',
    starred: p.isFavourite(url),
    zoom: wc ? Math.round(wc.getZoomFactor() * 100) : 100,
    favourites: p.favourites(),
    favouritesBar: showsFavouritesBar(),
    showBar: p.showBar,
    downloads: p.downloads(),
    kept: p.persistent,
    panel: ui.panel,
    find: ui.find,
    found: ui.found,
    heights: browser.HEIGHTS,
    frame: { mode: frameNow().mode, why: frameNow().why, nudge: frameNow().shield && Date.now() < nudgedUntil, strip: frame.STRIP, steps: frameNow().space && ui.steps ? frame.STEPS : 0 },
    line: frameNow().space && current && current.line ? current.line.data() : null, // what Lucy does, her last steps (webtask-line.js)
    // a tab of a local tool says so, for as long as it is shown
    local: localOfTab(tabs.active) ? { origin: localOfTab(tabs.active), text: t('Local tool allowed: {origin}', { origin: localOfTab(tabs.active) }),
      hint: t('A tool on this computer that you allowed in Settings. This tab reaches only this address, nothing else.') } : null,
    side: panelSide(),
    start: onStart() && !pageCovered() ? start.startData({ history: p.history('', Infinity), settings: p.start, offline: getShared().isOffline(), allowed: (u) => !isLocalTarget(hostOf(u)) || Boolean(localFor(u)) }) : null,
    lang: language(),
    dateLocale: dateLocale(),
    words: words(),
  };
}

function sendBar() {
  const s = barState();
  if (s && placedKey !== frameKey()) layout(); // the frame comes, changes or goes
  if (s && !win.webContents.isDestroyed()) win.webContents.send('webbar:state', s);
  if (s && tabs.active != null) win.setTitle(`${titleOfTab(tabs.active)} · StarkLLM`);
}

// the user uses the window while a task runs: the task waits (like "Take over"); a step it is doing now finishes first
// (at most 15 s), so it cannot type into the page the user opens
async function userTakesOver() {
  if (!current || current.scheduled) return;
  if (!current.signal.paused) {
    current.signal.paused = true;
    sendBar();
  }
  // the model's answer would be for a page that is the user's now
  if (current.abortCall) current.abortCall();
  // nothing is pressed or typed any more (electronBrowser looks before each press); the step that began ends
  const until = Date.now() + 15000;
  while (current && !current.atPause && !pending.size && !current.signal.stopped && Date.now() < until) await sleep(100);
}

// the user acts on this tab (navigates it): a task working there waits
async function userUses(tabId) { if (taskWorksIn(tabId)) await userTakesOver(); }

// the task's tab goes out of sight (another tab, a panel): the task waits, it never works in a hidden tab
async function userLeavesTask() { if (current && !current.scheduled && tabs.active === current.tabId && taskWorksIn(current.tabId)) await userTakesOver(); }

// a page of StarkLLM itself: a title, a sentence and the address it is about
function messagePage(title, text, url) {
  const esc = (x) => String(x).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  return `<!doctype html><meta charset="utf-8"><title>${esc(title)}</title>`
    + '<body style="font:15px Segoe UI,system-ui,sans-serif;margin:48px;color:#29251f;background:#fffdf9">'
    + `<h2 style="margin:0 0 12px">${esc(title)}</h2><p>${esc(text)}</p><p style="color:#5f574a;word-break:break-all">${esc(url)}</p>`;
}

const localWords = () => t('Lucy by StarkLLM does not open pages of this computer or your home network (for example your router).');

// An answer from this PC or the home network had already begun when its address showed (a public name that leads
// there the second time): the page does not stay, whatever part of it asked; the same page as for a local address.
function leaveLocal(details) {
  const wc = details && details.webContents;
  if (!wc || wc.isDestroyed()) return;
  const url = details.resourceType === 'mainFrame' ? details.url : wc.getURL();
  try { wc.stop(); } catch { /* nothing was loading */ }
  for (const v of views.values()) if (v.view.webContents === wc) v.failedUrl = url;
  wc.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(messagePage(t('Not opened'), localWords(), url))}`).catch(() => {});
}

// what every page of this browser gets: no way around the request rules, and the reader in its own world from the start
// (it notes which fields the user types into, so that those are not read)
function guardPage(wc) {
  try { wc.setWebRTCIPHandlingPolicy('disable_non_proxied_udp'); } catch { /* as it is */ }
  wc.on('dom-ready', () => { if (isWeb(wc.getURL())) wc.executeJavaScriptInIsolatedWorld(READER_WORLD, [{ code: PAGE_SCRIPT }]).catch(() => {}); });
  const id = wc.id;
  wc.once('destroyed', () => hold.forget(id));
}

function setupPage(view, id) {
  const wc = view.webContents;
  guardPage(wc);
  // a page that crashed has no frame and no shield; the next page has them again
  const crashed = (is) => { const v = views.get(id); if (v) v.crashed = is; };
  wc.on('render-process-gone', () => { crashed(true); sendBar(); });
  wc.on('did-navigate', () => crashed(false));
  for (const e of ['did-navigate', 'did-navigate-in-page', 'did-start-loading', 'did-stop-loading', 'page-title-updated']) wc.on(e, () => sendBar());
  wc.on('did-fail-load', (_event, code, _desc, url, isMainFrame) => {
    if (!isMainFrame || code === -3 || !isWeb(url)) return;   // -3: the user or a new address stopped it
    if (notSent.delete(url)) return; // the user's own no: the page before stays
    const offline = getShared().isOffline();
    // also a public name whose address is this PC or the home network (found by the network layer)
    const local = !offline && (isLocalTarget(hostOf(url)) || foundLocal.has(hostOf(url)));
    const tool = localOfTab(id);
    const text = offline ? t('StarkLLM is fully offline: web pages are not opened.')
      : tool && localAllow.originOfRequest(url) !== tool ? t('This tab is only for the local tool {origin}. Other addresses are not opened in it.', { origin: tool })
      : local && !tool ? localWords()
        : t('This page could not be opened.');
    const html = messagePage(t('Not opened'), text, url);
    const v = views.get(id);
    if (v) v.failedUrl = url;
    wc.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(html)}`).catch(() => {});
  });
  // the history of this window: the pages the user and the tasks opened in it (not the hidden scheduled runs)
  wc.on('did-navigate', (_event, url) => { if (getProfile().visit(url, '', taskWorksIn(id), Boolean(current && current.temporary && current.tabId === id))) touched(); });
  wc.on('did-navigate-in-page', (_event, url, isMainFrame) => { if (isMainFrame && getProfile().visit(url, wc.getTitle(), taskWorksIn(id), Boolean(current && current.temporary && current.tabId === id))) touched(); });
  icons.watch(wc, () => !localOfTab(id) && !taskWorksIn(id));
  wc.on('page-title-updated', (_event, title) => { getProfile().titleOf(wc.getURL(), title); touched(); });
  // links that would open a new window: a new tab, or the same page while a task works there
  const tool = localOfTab(id);
  wc.setWindowOpenHandler(tool ? localOpenHandler(wc, tool) : openLinkHandler(wc, id));
  // a tab of a local tool stays in that tool
  wc.on('will-navigate', (event, url) => { if (!isWeb(url) || (tool && localAllow.originOfRequest(url) !== tool)) event.preventDefault(); });
  wc.on('before-input-event', (event, input) => onKey(wc, event, input));
  wc.on('before-mouse-event', (event, mouse) => onMouse(wc, event, mouse));
  // Ctrl + mouse wheel
  wc.on('zoom-changed', (_event, dir) => { command(dir === 'in' ? 'zoom-in' : 'zoom-out').catch(() => {}); });
  wc.on('found-in-page', (_event, r) => {
    if (r.finalUpdate) { ui.found = { n: r.activeMatchOrdinal, total: r.matches }; sendBar(); }
  });
  wc.on('context-menu', (_event, params) => contextMenu(wc, id, params));
}

// local: the listed local tool this tab is for (its own storage, its own request rules); '' for an ordinary tab
function newTab(kind = 'user', url = '', { activate = true, afterActive = false, local = '' } = {}) {
  if (!win || win.isDestroyed()) return null;
  if (local && !localAllow.isListed(localList(), local)) local = '';
  const tab = tabs.add(kind, { activate, afterActive });
  if (!tab) return null;
  if (local) {
    prepareLocalSession(local);
    writeLocalList(localList().map((e) => (e.origin === local ? { ...e, used: new Date().toISOString() } : e)));
  }
  const view = new WebContentsView({ webPreferences: { devTools: require('./devtools-lock').devToolsAllowed(app), partition: local ? localAllow.partitionOf(local) : PARTITION, preload: PAGE_PRELOAD, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } });
  views.set(tab.id, { view, failedUrl: '', local });
  win.contentView.addChildView(view);
  setupPage(view, tab.id);
  if (activate) { ui.found = null; if (ui.find) view.webContents.stopFindInPage('clearSelection'); }
  layout();
  if (isWeb(url)) view.webContents.loadURL(url).catch(() => {});
  sendBar();
  return tab.id;
}

function closeTab(id) {
  const v = views.get(id);
  if (!v) return;
  // closing the tab of a task ends the task, like closing the window
  if (current && !current.scheduled && current.tabId === id) { current.signal.stopped = true; current.signal.resume(); }
  if (lastTaskTab === id) lastTaskTab = null;
  const wc = v.view.webContents;
  tabs.remove(id, wc.isDestroyed() ? '' : urlOfTab(id));
  views.delete(id);
  if (win && !win.isDestroyed()) win.contentView.removeChildView(v.view);
  if (!wc.isDestroyed()) wc.close();
  if (!tabs.count) { if (win && !win.isDestroyed()) win.close(); return; }
  ui.found = null; layout(); sendBar();
}

// An address the user gave (typed, a favourite, the history): a listed local tool opens in a tab of its own kind, an
// address of the internet never in such a tab. Links of pages do not come here.
async function openForUser(url, { fresh = false, activate = true, afterActive = false } = {}) {
  const local = localFor(url);
  if (fresh || tabs.active == null || local !== localOfTab(tabs.active)) {
    await userLeavesTask();
    setPanel('');
    newTab('user', url, { activate, afterActive, local });
    return;
  }
  await userUses(tabs.active);
  setPanel('');
  const wc = activePage();
  if (wc) wc.loadURL(url).catch(() => {});
}

function activateTab(id) {
  if (!tabs.activate(id)) return;
  const old = activePage();
  if (old && ui.find) old.stopFindInPage('clearSelection');
  ui.found = null; layout(); sendBar();
}

function focusBar(what) {
  if (!win || win.isDestroyed()) return;
  win.webContents.focus();
  win.webContents.send('webbar:focus', what);
}

function zoomPage(wc, dir) {
  if (!wc) return;
  wc.setZoomFactor(browser.zoomStep(wc.getZoomFactor(), dir));
  sendBar();
}

// a new text starts a new search (findNext: true in Electron's words); the same text again goes to the next match
function find(text, forward = true) {
  const wc = activePage();
  const next = String(text || '').slice(0, 500);
  const fresh = next !== ui.findText || ui.findTab !== tabs.active;
  ui.findText = next;
  ui.findTab = tabs.active;
  if (!wc) return;
  if (!next) { wc.stopFindInPage('clearSelection'); ui.found = null; sendBar(); return; }
  wc.findInPage(next, { forward, findNext: fresh });
}

// the ⋮ menu of the bar: a menu of Windows, so it is never hidden behind the page
function barMenu() {
  if (!win || win.isDestroyed()) return;
  const p = getProfile();
  const url = tabs.active != null ? urlOfTab(tabs.active) : '';
  const run = (action) => () => { command(action).catch(() => {}); };
  Menu.buildFromTemplate([
    { label: t('New tab'), accelerator: 'CmdOrCtrl+T', click: run('new-tab') },
    { label: t('Reopen closed tab'), accelerator: 'CmdOrCtrl+Shift+T', click: run('reopen-tab') },
    { type: 'separator' },
    { label: p.isFavourite(url) ? t('Remove from favourites') : t('Add to favourites'), accelerator: 'CmdOrCtrl+D', enabled: isWeb(url), click: run('favourite') },
    { label: t('Manage favourites'), accelerator: 'CmdOrCtrl+Shift+O', click: run('favourites') },
    { label: p.showBar ? t('Hide the favourites bar') : t('Show the favourites bar'), accelerator: 'CmdOrCtrl+Shift+B', click: run('favourites-bar') },
    { type: 'separator' },
    { label: t('History'), accelerator: 'CmdOrCtrl+H', click: run('history') },
    { label: t('Downloads'), accelerator: 'CmdOrCtrl+J', click: run('downloads') },
    { type: 'separator' },
    { label: t('Find in page'), accelerator: 'CmdOrCtrl+F', enabled: isWeb(url), click: run('find') },
    { label: t('Zoom in'), accelerator: 'CmdOrCtrl+=', click: run('zoom-in') },
    { label: t('Zoom out'), accelerator: 'CmdOrCtrl+-', click: run('zoom-out') },
    { label: t('Reset zoom'), accelerator: 'CmdOrCtrl+0', click: run('zoom-reset') },
    { type: 'separator' },
    { label: t('Open in your browser'), enabled: isWeb(url), click: () => openExternal(url) },
  ]).popup({ window: win });
}

function setPanel(name) {
  ui.panel = ['favourites', 'history', 'downloads'].includes(name) ? name : '';
  layout();
  sendBar();
}

function openExternal(url) { if (isWeb(url)) shell.openExternal(url).catch(() => {}); }

// What a shortcut, a button of the bar or the menu does. Navigation in the task's tab, or hiding it, makes the task wait.
async function command(action, arg) {
  if (!win || win.isDestroyed()) return;
  const id = tabs.active;
  const wc = activePage();
  switch (action) {
    case 'new-tab': await userLeavesTask(); setPanel(''); newTab('user'); focusBar('address'); break;
    case 'reopen-tab': { const u = tabs.reopen(); if (u) await openForUser(u, { fresh: true }); break; }
    case 'close-tab': if (id != null) closeTab(id); break;
    case 'next-tab': case 'prev-tab': await userLeavesTask(); tabs.step(action === 'next-tab' ? 1 : -1); activateTab(tabs.active); break;
    case 'nth-tab': await userLeavesTask(); tabs.nth(Number(arg) || 1); activateTab(tabs.active); break;
    case 'address': focusBar('address'); break;
    case 'find': ui.find = true; layout(); sendBar(); focusBar('find'); break;
    case 'find-next': case 'find-prev':
      if (!ui.find || !ui.findText) { ui.find = true; layout(); sendBar(); focusBar('find'); } else find(ui.findText, action === 'find-next');
      break;
    case 'favourite': if (wc) { const r = getProfile().toggleFavourite(urlOfTab(id), wc.getTitle()); if (r.ok) { touched(); layout(); sendBar(); } } break;
    case 'favourites-bar': getProfile().setShowBar(!getProfile().showBar); touched(); layout(); sendBar(); break;
    case 'favourites': case 'history': case 'downloads': if (ui.panel === action) setPanel(''); else { await userLeavesTask(); setPanel(action); } break;
    case 'reload': if (wc) { await userUses(id); wc.reload(); } break;
    case 'back': if (wc && wc.navigationHistory.canGoBack()) { await userUses(id); wc.navigationHistory.goBack(); } break;
    case 'forward': if (wc && wc.navigationHistory.canGoForward()) { await userUses(id); wc.navigationHistory.goForward(); } break;
    case 'home': if (wc) { await userUses(id); wc.loadURL(localOfTab(id) ? `${localOfTab(id)}/` : 'about:blank').catch(() => {}); } break;
    case 'zoom-in': zoomPage(wc, 1); break;
    case 'zoom-out': zoomPage(wc, -1); break;
    case 'zoom-reset': zoomPage(wc, 0); break;
    case 'menu': barMenu(); break;
    default: break;
  }
}

function contextMenu(wc, id, params) {
  if (!win || win.isDestroyed()) return;
  const items = [];
  const link = isWeb(params.linkURL) ? params.linkURL : '';
  if (link) {
    // a link of a local tool to itself stays in that tool; every other link opens as a page of the internet
    const tool = localOfTab(id) && localAllow.originOfRequest(link) === localOfTab(id) ? localOfTab(id) : '';
    items.push({ label: t('Open link in new tab'), click: () => newTab('user', link, { activate: false, afterActive: true, local: tool }) });
    items.push({ label: t('Copy link address'), click: () => clipboard.writeText(link) });
    items.push({ type: 'separator' });
  }
  if (params.mediaType === 'image' && isWeb(params.srcURL)) {
    items.push({ label: t('Save image as…'), click: () => wc.downloadURL(params.srcURL) });
    items.push({ type: 'separator' });
  }
  if (params.isEditable) {
    items.push({ label: t('Cut'), role: 'cut', enabled: params.editFlags.canCut });
    items.push({ label: t('Copy'), role: 'copy', enabled: params.editFlags.canCopy });
    items.push({ label: t('Paste'), role: 'paste', enabled: params.editFlags.canPaste });
    items.push({ label: t('Select all'), role: 'selectAll' });
    items.push({ type: 'separator' });
  } else if (params.selectionText) {
    items.push({ label: t('Copy'), role: 'copy' });
    items.push({ type: 'separator' });
  }
  const h = wc.navigationHistory;
  items.push({ label: t('Back'), enabled: h.canGoBack(), click: () => command('back') });
  items.push({ label: t('Forward'), enabled: h.canGoForward(), click: () => command('forward') });
  items.push({ label: t('Reload'), click: () => command('reload') });
  if (isWeb(urlOfTab(id))) items.push({ label: t('Open in your browser'), click: () => openExternal(urlOfTab(id)) });
  Menu.buildFromTemplate(items).popup({ window: win });
}

let barReady = false;
function registerBar() {
  if (barReady) return;
  barReady = true;
  const fromBar = (event) => win && !win.isDestroyed() && event.sender === win.webContents;
  barIpc.on('webbar:go', async (event, what) => {
    if (!fromBar(event)) return;
    if (what === 'refresh') { event.sender.send('webbar:icons', icons.sites()); return sendBar(); }
    const wc = activePage();
    if (what === 'stop') { if (wc) wc.stop(); return sendBar(); }
    if (['back', 'forward', 'reload', 'home'].includes(what)) await command(what);
    return sendBar();
  });
  barIpc.on('webbar:open', async (event, text, newTabToo) => {
    if (!fromBar(event)) return;
    const url = addressOf(text);
    if (!isWeb(url) || !win || win.isDestroyed()) return;
    await openForUser(url, { fresh: Boolean(newTabToo) });
    sendBar();
  });
  // the other buttons of the bar: tabs, favourites, history, downloads, find, zoom, panels, the system browser
  barIpc.on('webbar:act', async (event, what, arg = {}) => {
    if (!fromBar(event)) return;
    const a = arg && typeof arg === 'object' ? arg : {};
    const p = getProfile();
    const id = Number(a.id);
    switch (String(what)) {
      case 'activate':
        if (tabs.has(id) && id !== tabs.active) {
          if (!(current && current.tabId === id)) await userLeavesTask();
          setPanel('');
          activateTab(id);
        }
        break;
      case 'close': if (tabs.has(id)) closeTab(id); break;
      case 'find': find(a.text, a.forward !== false); break;
      case 'find-close': { ui.find = false; ui.found = null; ui.findText = ''; const wc = activePage(); if (wc) wc.stopFindInPage('clearSelection'); layout(); sendBar(); break; }
      case 'panel': if (a.name) await userLeavesTask(); setPanel(String(a.name || '')); break;
      // the buttons of the strip while a task works
      case 'task-take-over': takeOver(); break;
      case 'task-hand-back': if (current && !current.scheduled && current.signal.paused) handBack(); break;
      case 'task-steps': ui.steps = !ui.steps; sendBar(); break;
      case 'task-stop': if (current && !current.scheduled) await stopTask(); break;
      case 'task-chat': { const w = chatToFront(); if (w) w.focus(); break; } // "Zum Chat": the chat in front, the card in view
      case 'external': if (tabs.active != null) openExternal(urlOfTab(tabs.active)); break;
      case 'fav-edit': p.editFavourite(String(a.fav || ''), { title: a.title === undefined ? undefined : String(a.title), url: a.url === undefined ? undefined : String(a.url) }); touched(); break;
      case 'fav-remove': p.removeFavourite(String(a.fav || '')); touched(); layout(); break;
      case 'fav-move': p.moveFavourite(String(a.fav || ''), String(a.before || '')); touched(); break;
      case 'history-remove': p.removeHistory(String(a.entry || '')); touched(); break;
      case 'history-clear': p.clearHistory(); icons.clear(); touched(); break;
      case 'start-hide': case 'start-forget': case 'start-lists': start.act(p, what, a); touched(); break;
      case 'download-show': {
        const d = p.download(String(a.download || ''));
        if (d && d.path && fs.existsSync(d.path)) shell.showItemInFolder(d.path);
        break;
      }
      case 'download-cancel': { const item = downloadItems.get(String(a.download || '')); if (item) item.cancel(); break; }
      case 'download-remove': p.removeDownload(String(a.download || '')); touched(); break;
      case 'downloads-clear': p.clearDownloads(); touched(); break;
      // a favourite or a history entry: in this tab, or in a new one (Ctrl+click, middle click)
      case 'open-url': {
        const url = browser.cleanUrl(a.url);
        if (!url) break;
        await openForUser(url, { fresh: Boolean(a.newTab), activate: !a.background, afterActive: true });
        break;
      }
      default: await command(String(what), a.n); return;
    }
    sendBar();
  });
  // a click or the wheel on the shield above the page
  barIpc.on('weboverlay:input', (event) => { if (shield && event.sender === shield.webContents && frameNow().shield) nudge(); });
  // the history panel asks for the entries that match its search field
  barIpc.handle('webbar:history', (event, query) => (fromBar(event) ? getProfile().history(String(query || '').slice(0, 200)) : []));
}

// open StarkLLM's browser for the user's own use (no task): the start page in a tab
function openBrowserForUser() {
  if (!featureOn('webTasks')) return { error: 'not-on-mac' };
  const w = openWindow();
  if (!tabs.count) newTab('user');
  if (w.isMinimized()) w.restore(); else w.show();
  w.focus();
  return { ok: true };
}

// A task's window in front without the focus (owner, live demo 17 Dec): once when the task opens its page, again for a
// confirm card or a question; placed beside the chat once per window (the user's own arrangement is kept after that).
// Minimised by the user during the task: left so until the next task. The chat keeps the keyboard.
let placed = false;
let userHid = false;
let userShown = false; // the user brought the window up himself (his browser, "Show window", a click into it): it stays after the task
const VISIBLE_STEPS = !process.env.STARKLLM_FAST_STEPS; // the pointer glides, text is typed visibly (V3/V4); test runs set it off
function presentTask() {
  if (!win || win.isDestroyed() || !current || current.scheduled || userHid) return;
  const chat = current.sender && !current.sender.isDestroyed() ? BrowserWindow.fromWebContents(current.sender) : null;
  if (chat && !placed && screen) { win.setBounds(browser.taskWindowBounds(screen.getDisplayMatching(chat.getBounds()).workArea)); placed = true; }
  if (win.isMinimized() || !win.isVisible()) { if (!win.isVisible()) userShown = false; win.showInactive(); }
  win.moveTop();
  if (chat && !current.arranged) { current.arranged = true; chatPlace.arrange(chat, win); } // the chat left of it (demo v2)
}
// a question or a confirm card: the chat in front without the keyboard; send: the card in view again ("Zum Chat")
function chatToFront(send = true) {
  const c = current && current.sender && !current.sender.isDestroyed() ? BrowserWindow.fromWebContents(current.sender) : null;
  if (c) { chatPlace.front(c); if (send) current.sender.send('webtask:event', { id: current.id, type: 'show-card' }); }
  return c;
}

function openWindow() {
  if (win && !win.isDestroyed()) return win;
  prepareSession();
  registerBar();
  getProfile();
  win = new BrowserWindow({
    width: 1180,
    height: 860 + browser.topHeight({}),
    minWidth: 420,
    minHeight: 360,
    show: false, // shown by the caller: the user's own browser with the focus, a task without it (presentTask)
    title: 'StarkLLM', autoHideMenuBar: true, ...titleBar.options(browser.HEIGHTS.tabs),
    webPreferences: { devTools: require('./devtools-lock').devToolsAllowed(app), preload: path.join(__dirname, 'webtask-bar-preload.js'), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false },
  });
  win.webContents.loadFile(path.join(__dirname, 'webtask-bar.html')).catch(() => {});
  win.webContents.on('will-navigate', (event) => event.preventDefault()); // the bar never navigates anywhere
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  barGone = false;
  win.webContents.on('render-process-gone', () => { barGone = true; layout(); });
  // the shortcuts work in the bar too (Ctrl+T in the address field)
  win.webContents.on('before-input-event', (event, input) => {
    const s = browser.shortcutOf(input);
    if (s) { event.preventDefault(); command(s.action, s.n).catch(() => {}); }
  });
  win.on('resize', () => { layout(); if (ui.panel) sendBar(); }); // a panel beside the page or over it
  win.on('minimize', () => { if (current && !current.scheduled) userHid = true; });
  win.on('focus', () => { userShown = true; }); chatPlace.follow(win, () => current); // the chat goes back when the window goes
  win.on('page-title-updated', (event) => event.preventDefault());
  titleBar.follow(win, browser.HEIGHTS.tabs);
  const own = win;
  win.on('closed', () => {
    for (const v of views.values()) if (!v.view.webContents.isDestroyed()) v.view.webContents.close();
    views.clear();
    if (shield && !shield.webContents.isDestroyed()) shield.webContents.close();
    shield = null;
    for (const x of tabs.list) tabs.remove(x.id);
    lastTaskTab = null;
    Object.assign(ui, { panel: '', find: false, findText: '', found: null });
    if (win === own) { win = null; placed = false; userShown = false; }
    if (current && !current.scheduled) {
      // closing the window ends the task, also a paused one (it waited for "Resume" for ever: 2.7.0 rc1 §50)
      current.signal.stopped = true;
      if (current.signal.resume) current.signal.resume();
      current.stopAsked = current.stopAsked || Date.now();
      if (current.sender && !current.sender.isDestroyed()) current.sender.send('webtask:event', { id: current.id, type: 'window-closed' });
    }
    for (const resolve of pending.values()) resolve({ ok: false });
    pending.clear();
    nativeQuestions.clear();
    saveProfile();
  });
  return win;
}

// the tab a task works in, from its first page on; a follow-up goes on in the tab before. A new task takes over the tab of
// a finished one (browser-core.js taskTabChoice): each task added a tab, and from the 21st task on (MAX_TABS) every
// task failed with "Cannot read properties of null" (MSI 16 Dec, B1). No tab at all: an error the task says as it is.
function taskPage() {
  openWindow();
  if (!current || current.scheduled) return activePage() || viewOf(newTab('user'));
  if (!current.shown) { current.shown = true; presentTask(); } // in front once, at the task's first page (D4)
  // a task in a local tool works in a tab of that tool, every other task in an ordinary tab
  const local = current.local || '';
  if (current.tabId == null || !tabs.has(current.tabId) || localOfTab(current.tabId) !== local) {
    const c = browser.taskTabChoice(tabs.list, { last: lastTaskTab, fits: (id) => localOfTab(id) === local, full: tabs.full() });
    if (c.close != null) closeTab(c.close);
    current.tabId = c.reuse != null ? c.reuse : newTab('task', '', { local });
    if (current.tabId == null) throw Object.assign(new Error('too many tabs are open'), { code: 'STARKLLM_TABS' });
    if (c.reuse != null) activateTab(c.reuse);
    if (viewOf(current.tabId)) viewOf(current.tabId).setBackgroundThrottling(false); // a covered task tab keeps working
    sendBar(); // the frame of the task's new tab
  }
  return viewOf(current.tabId);
}

// the task's tab to the front (the task starts, goes on after "Hand back", or needs the user there)
function showTaskTab() {
  if (!current || current.tabId == null || !tabs.has(current.tabId)) return;
  setPanel('');
  activateTab(current.tabId);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// after a click or Enter: give the page time to start loading, then wait until it is done (at most 15 s)
async function settle(wc) {
  await sleep(600);
  const until = Date.now() + 15000;
  while (!wc.isDestroyed() && wc.isLoading() && Date.now() < until) await sleep(200);
  await sleep(300);
}

// A script in the page, with a time limit: a page that never answers must not stop the task for ever.
// el.click() on a button that sends: the page may leave before the answer comes back (owner demo 17 Dec, D3: booked, and
// "the element is no longer on the page"). A page that went on counts as clicked; the element is never clicked twice.
async function clickedInPage(wc, i, before) {
  if (await inPage(wc, `window.__starkllm.clickHere(${Number(i)})`).catch(() => false)) return true;
  await sleep(300);
  return !wc.isDestroyed() && (wc.getURL() !== before || wc.isLoading());
}
async function inPage(wc, expression, ms = 10000) {
  let timer;
  const limit = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('the page did not answer')), ms); });
  try {
    // the reader and the call in one run: a navigation between two runs left the page without a reader (pageCall)
    return await Promise.race([wc.executeJavaScriptInIsolatedWorld(READER_WORLD, [{ code: pageCall(expression) }], false), limit]);
  } finally { clearTimeout(timer); }
}

// A hidden window of its own for a scheduled run: the same storage as the web-task window, never shown, closed after
// the run. The user's own window (if open) is not touched.
let bgWin = null;
let bgPartition = SCHEDULED_PARTITION; // PARTITION (with the user's sign-ins) only when the user allowed it for the schedule
function openBackgroundWindow() {
  if (bgWin && !bgWin.isDestroyed()) return bgWin;
  prepareSession(bgPartition);
  bgWin = new BrowserWindow({
    width: 1180,
    height: 860,
    show: false,
    webPreferences: { devTools: require('./devtools-lock').devToolsAllowed(app), partition: bgPartition, preload: PAGE_PRELOAD, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false },
  });
  const wc = bgWin.webContents;
  guardPage(wc);
  wc.setWindowOpenHandler(openHereHandler(wc));
  wc.on('will-navigate', (event, url) => { if (!isWeb(url)) event.preventDefault(); });
  bgWin.on('closed', () => { bgWin = null; });
  return bgWin;
}

function closeBackgroundWindow() {
  if (bgWin && !bgWin.isDestroyed()) bgWin.destroy();
  bgWin = null;
}

// the page a task works on: the hidden window of a scheduled run, or the task's own tab in the user's window
function electronBrowser(getWindow = null, signal = null) {
  const hidden = Boolean(getWindow);
  // right before the task acts on the page: not after the user took over or stopped it (webtask-core.js goes on from there)
  const userHasIt = () => Boolean(signal && (signal.stopped || (signal.paused && !hidden)));
  const mayAct = () => { if (userHasIt()) throw Object.assign(new Error('the user took over'), { code: 'STARKLLM_USER' }); };
  const w = () => (hidden ? getWindow().webContents : taskPage());
  // the AI's pointer glides to a field; its place is measured again at the end, hidden when something covers it
  const pointAt = async (wc, i) => {
    if (!pointerOn(wc)) return;
    const r = await inPage(wc, `window.__starkllm.rect(${Number(i)})`);
    if (!r) return hidePointer();
    await sleep(movePointer(wc, r));
    const h = await inPage(wc, `window.__starkllm.hit(${Number(i)})`);
    if (h && h.ok) movePointer(wc, h, true); else hidePointer();
  };
  return {
    // a follow-up task continues on the page of the task before (its tab, if the user did not close it)
    hasPage: () => {
      if (hidden) return Boolean(bgWin && !bgWin.isDestroyed() && isWeb(bgWin.webContents.getURL()));
      const wc = current && current.tabId != null ? viewOf(current.tabId) : null;
      return Boolean(wc && isWeb(wc.getURL()));
    },
    // the address as the browser knows it, not as the page says
    address: () => {
      const wc = hidden ? (bgWin && !bgWin.isDestroyed() ? bgWin.webContents : null) : (current && current.tabId != null ? viewOf(current.tabId) : null);
      return wc && isWeb(wc.getURL()) ? wc.getURL() : '';
    },
    async open(url, { stop = () => false } = {}) {
      if (stop()) return;
      if (!hidden) hidePointer();
      const wc = w();
      if (!hidden && win && !win.isVisible()) presentTask();
      await wc.loadURL(url).catch((e) => {
        // a page that redirects or stops early still counts; a blocked request (offline) does not
        if (getShared().isOffline()) {
          const err = new Error(t('StarkLLM is fully offline: web tasks are off.'));
          err.code = 'STARKLLM_OFFLINE';
          throw err;
        }
        if (!/ERR_ABORTED/.test(String(e && e.message))) throw e;
      });
      await settle(wc);
    },
    async snapshot(opts = {}) {
      const wc = w();
      const o = JSON.stringify({ strict: Boolean(opts.strict), mine: (opts.mine || []).slice(-40) });
      let s;
      let url;
      // a single-page app builds its page after the load: read it when it has been built (at most 6 s)
      await untilQuiet(() => inPage(wc, 'window.__starkllm.quiet()', 3000));
      for (let k = 0; k < 3; k++) {
        url = wc.getURL();
        s = await inPage(wc, `window.__starkllm.snapshot(${o})`);
        if (wc.getURL() === url) break;
      }
      const blocked = leftSite;
      leftSite = '';
      return { ...s, url, ...(blocked ? { blocked } : {}) };
    },
    async click(i, acts = {}) {
      const wc = w();
      const stop = acts.stop || (() => false);
      const opts = JSON.stringify({ strict: Boolean(acts.strict) });
      if (stop()) return { stopped: 'taken' };
      const r = await inPage(wc, `window.__starkllm.rect(${Number(i)})`);
      if (!r) throw new Error('the element is no longer on the page');
      await sleep(Math.max(150, hidden ? 0 : movePointer(wc, r))); // scrolling into view, and the AI's pointer glides there
      // a page that counts as hidden (its window covered or minimised) gets no mouse buttons
      if (wc.backgroundThrottling) { wc.setBackgroundThrottling(false); await sleep(150); }
      const link = await inPage(wc, `window.__starkllm.linkOf(${Number(i)})`).catch(() => null);
      await inPage(wc, 'window.__starkllm.armClick()');
      const before = wc.getURL();
      // the last look: what is there now, and what a press at that point reaches
      const h = await inPage(wc, `window.__starkllm.hit(${Number(i)}, ${opts})`);
      if (!h) throw new Error('the element is no longer on the page');
      if (wc.getURL() !== before) return { stopped: 'changed' };
      if (h.frame) return { stopped: 'frame', now: h.now };
      const bad = acts.verify ? acts.verify(h.now, h.pressed) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      if (stop()) { if (!hidden) hidePointer(); return { stopped: 'taken' }; }
      mayAct();
      const step = acts.effect ? hold.begin({ wcId: wc.id, host: hostOf(before), level: acts.effectLevel || 'all', pays: acts.pays, wide: acts.wide, decide: acts.effect }) : null;
      try {
        if (h.ok) {
          // the page reader measures in CSS pixels; a zoomed tab needs window pixels
          const { x, y } = browser.pointOf(h, wc.getZoomFactor());
          if (!hidden) { movePointer(wc, h, true); if (pointer) sendPointer({ type: 'click' }); }
          sendInput(wc, { type: 'mouseMove', x, y }, { type: 'mouseDown', x, y, button: 'left', clickCount: 1 }, { type: 'mouseUp', x, y, button: 'left', clickCount: 1 });
        } else {
          if (!hidden) hidePointer(); // the place of this click is not known
          // something else is at that point (a banner, a page still scrolling): the element itself was clicked, if it is there
          if (!(await clickedInPage(wc, i, before))) throw new Error('the element is no longer on the page');
        }
        await settle(wc);
        const held = step ? await step.settled() : { asked: false, refused: false };
        if (held.refused) return { refused: true };
        if (held.asked) { await settle(wc); return { done: true }; }
        // a link that the click did not follow (MSI §43: the page stayed where it was): click it inside the page
        if (link && h.ok && !h.pressed && !wc.isDestroyed() && wc.getURL() === before && !stop()
            && (await inPage(wc, `window.__starkllm.clickHere(${Number(i)})`).catch(() => false))) {
          await settle(wc);
          if (step && (await step.settled()).refused) return { refused: true };
        } else if (h.ok && !wc.isDestroyed() && wc.getURL() === before
            && (await inPage(wc, 'window.__starkllm.clickArrived()').catch(() => null)) === false) {
          // no press arrived (a covered window): once, the same checked and confirmed element, clicked inside the page
          const covered = !hidden && Boolean(win && !win.isDestroyed() && (win.isMinimized() || !win.isVisible()));
          if (!(await clickedInPage(wc, i, before))) throw Object.assign(new Error(`the click did not reach the page and nothing was pressed${covered ? '; the browser window is minimised or hidden' : ''}`), { code: 'CLICK_LOST', covered });
          await settle(wc);
          if (step && (await step.settled()).refused) return { refused: true };
        }
      } finally { if (step) step.end(); }
      return { done: true };
    },
    async focusInfo(i) { return inPage(w(), `window.__starkllm.focusField(${Number(i)})`); },
    async type(i, text, enter, acts = {}) {
      const wc = w();
      const stop = acts.stop || (() => false);
      if (stop()) return { stopped: 'taken' };
      if (!hidden) await pointAt(wc, i);
      const info = await inPage(wc, `window.__starkllm.focusField(${Number(i)})`);
      if (!info) throw new Error('the field is no longer on the page');
      const bad = acts.verify ? acts.verify(info) : '';
      if (bad || info.focused === false) return { stopped: bad || 'changed' };
      if (stop()) { if (!hidden) hidePointer(); return { stopped: 'taken' }; }
      mayAct();
      const step = acts.effect ? hold.begin({ wcId: wc.id, host: hostOf(wc.getURL()), level: acts.effectLevel || 'all', pays: acts.pays, wide: acts.wide, decide: acts.effect }) : null;
      try {
        if (pointer && !hidden) sendPointer({ type: 'typing', on: true });
        if (acts.fill) { const f = await inPage(wc, `window.__starkllm.fillValue(${Number(i)}, ${JSON.stringify(String(text))})`); if (!f || !f.ok) throw new Error('the field did not take the value'); } else if (info.spin) await spinTo(wc, i, info.spin, text); else { if (info.chip) sendInput(wc, { type: 'keyDown', keyCode: 'Backspace' }, { type: 'keyUp', keyCode: 'Backspace' }); if (!hidden && VISIBLE_STEPS && win && win.isVisible() && !win.isMinimized()) await frame.typeInParts(text, { insert: (s) => wc.insertText(s), stop, wait: sleep }); else await wc.insertText(String(text)); }
        await inPage(wc, `window.__starkllm.wrote(${Number(i)})`).catch(() => {});
        if (enter) {
          if (stop()) return { stopped: 'taken' };
          if (!(await inPage(wc, `window.__starkllm.inField(${Number(i)})`))) return { stopped: 'changed' };
          if (stop()) return { stopped: 'taken' };
          sendInput(wc, { type: 'keyDown', keyCode: 'Enter' }, { type: 'char', keyCode: '\r' }, { type: 'keyUp', keyCode: 'Enter' });
        }
        await settle(wc);
        const held = step ? await step.settled() : { asked: false, refused: false };
        if (held.refused) return { refused: true };
        if (held.asked) await settle(wc);
      } finally {
        if (step) step.end();
        if (!hidden) sendPointer({ type: 'typing', on: false });
      }
      return info;
    },
    // A ready workflow onto the page of an allowed local tool (webtask-knowledge.js): the page gets the paste event that
    // the user's Ctrl+V would give it, with this text. The user's clipboard is not read and not changed.
    async paste(text) {
      const wc = w();
      await inPage(wc, `(() => { const d = new DataTransfer(); d.setData('text/plain', ${JSON.stringify(String(text))}); (document.activeElement && document.activeElement !== document.documentElement ? document.activeElement : document.body).dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); return true; })()`);
      await sleep(600);
      await settle(wc);
    },
    async select(i, option, acts = {}) {
      const wc = w();
      const stop = acts.stop || (() => false);
      if (stop()) return { stopped: 'taken' };
      const now = await inPage(wc, `window.__starkllm.facts(${Number(i)})`);
      if (!now) throw new Error('the element is no longer on the page');
      const bad = acts.verify ? acts.verify(now) : '';
      if (bad) return { stopped: bad, now };
      if (!hidden) await pointAt(wc, i);
      if (stop()) { if (!hidden) hidePointer(); return { stopped: 'taken' }; }
      mayAct();
      if (pointer && !hidden) sendPointer({ type: 'click' });
      const step = acts.effect ? hold.begin({ wcId: wc.id, host: hostOf(wc.getURL()), level: acts.effectLevel || 'all', pays: acts.pays, decide: acts.effect }) : null;
      try {
        const chosen = await inPage(wc, `window.__starkllm.choose(${Number(i)}, ${JSON.stringify(String(option))})`);
        await settle(wc);
        const held = step ? await step.settled() : { asked: false, refused: false };
        if (held.refused) return { refused: true };
        if (held.asked) await settle(wc);
        return { chosen };
      } finally { if (step) step.end(); }
    },
    async scroll(dir) { mayAct(); const wc = w(); if (!hidden) hidePointer(); await inPage(wc, `window.__starkllm.scrollPage(${JSON.stringify(dir)})`); await sleep(400); },
    async back() {
      mayAct();
      if (!hidden) hidePointer();
      const wc = w();
      const h = wc.navigationHistory;
      if (h && h.canGoBack()) { h.goBack(); await settle(wc); }
    },
    async read(opts = {}) { return inPage(w(), `window.__starkllm.read(${JSON.stringify({ strict: Boolean(opts.strict) })})`); },
    // one section of the page (its heading and the text under it); the page goes there. null: no such section
    async readSection(n, opts = {}) {
      const wc = w();
      const sec = await inPage(wc, `window.__starkllm.section(${Number(n) || 0}, ${JSON.stringify({ strict: Boolean(opts.strict) })})`);
      if (sec) await sleep(150);
      return sec;
    },
    // A page with nothing to read (drawn as a picture, or a canvas): a description of a screenshot by an image model that is
    // already on this PC. Nothing is downloaded, and the picture goes only to Ollama on this PC. '' when there is no such
    // model or no answer.
    async describe() {
      const wc = w();
      const model = await visionInstalled({ post: ollamaPost(), baseUrl: OLLAMA_URL }).catch(() => '');
      if (!model) return '';
      const limit = new Promise((resolve) => setTimeout(resolve, 5000, null));
      const picture = await Promise.race([wc.capturePage(), limit]).catch(() => null);
      if (!picture || picture.isEmpty()) return '';
      return describePicture(model, picture.toPNG().toString('base64'));
    },
    // a site the rules do not allow: back to the page before, or an empty page
    async leave() {
      const wc = w();
      const h = wc.navigationHistory;
      if (h && h.canGoBack()) h.goBack();
      else await wc.loadURL('about:blank').catch(() => {});
      await settle(wc);
    },
  };
}

// The user's settings for web tasks (webtask-settings.js): what is chosen on a cookie banner
const settingsFile = () => path.join(app.getPath('userData'), 'webtask-settings.json');

// The user's site rules (Settings > Privacy & network): { "host": "allow" | "block" }, kept in the profile folder.
function rulesFile() { return path.join(app.getPath('userData'), 'webtask-sites.json'); }

function readRules() {
  try {
    const r = JSON.parse(fs.readFileSync(rulesFile(), 'utf8'));
    return r && typeof r === 'object' ? r : {};
  } catch { return {}; }
}

function writeRule(host, rule) {
  const h = plainHost(String(host || '').trim());
  if (!/^[a-z0-9.-]{1,253}$/.test(h)) return false;
  const rules = readRules();
  if (rule === 'allow' || rule === 'block') rules[h] = rule;
  else delete rules[h];
  fs.writeFileSync(rulesFile(), JSON.stringify(rules, null, 1));
  return true;
}

// ── Terminal ──
// The project folders the user chose in the folder dialog (only those can be used), kept in the profile folder.
function foldersFile() { return path.join(app.getPath('userData'), 'webtask-folders.json'); }

function readFolders() {
  try {
    const f = JSON.parse(fs.readFileSync(foldersFile(), 'utf8'));
    return Array.isArray(f) ? f.filter((x) => typeof x === 'string') : [];
  } catch { return []; }
}

// a whole drive, the user's own folder, Windows or the programs: not a project folder
function unsuitableFolder(dir) {
  const d = path.resolve(dir);
  const norm = (x) => path.resolve(x).toLowerCase().replace(/[\\/]+$/, '');
  if (path.parse(d).root === d || norm(d) === norm(path.parse(d).root)) return 'drive';
  const home = os.homedir();
  const system = [home, path.dirname(home), path.join(home, 'Desktop'), path.join(home, 'Documents'), path.join(home, 'Downloads'), app.getPath('userData'),
    process.env.WINDIR, process.env.ProgramFiles, process.env['ProgramFiles(x86)'], process.env.ProgramData, process.env.APPDATA, process.env.LOCALAPPDATA,
    '/etc', '/usr', '/bin', '/var', '/System', '/Library', '/Applications'].filter(Boolean);
  if (system.some((s) => norm(s) === norm(d))) return 'system';
  // also: StarkLLM's own program and engine, keys of other programs, what starts with Windows
  const own = app.isPackaged ? [path.dirname(process.execPath), process.resourcesPath, engineBase()] : [];
  const keys = ['.ssh', '.gnupg', '.aws', '.azure', '.kube'].map((x) => path.join(home, x));
  const start = process.env.APPDATA ? [path.join(process.env.APPDATA, 'Microsoft', 'Windows', 'Start Menu')] : [];
  if ([process.env.WINDIR, process.env.ProgramFiles, process.env['ProgramFiles(x86)'], app.getPath('userData'), ...own, ...keys, ...start].filter(Boolean)
    .some((s) => (norm(d) + path.sep).startsWith(norm(s) + path.sep))) return 'system';
  return '';
}

function killTree(child) {
  if (!child || child.exitCode !== null) return;
  if (process.platform === 'win32') execFile(system32('taskkill'), ['/pid', String(child.pid), '/T', '/F'], { windowsHide: true }, () => {});
  else { try { process.kill(-child.pid, 'SIGKILL'); } catch { try { child.kill('SIGKILL'); } catch { /* gone */ } } }
}

// one command in the project folder: PowerShell on Windows, bash elsewhere; no input; ends after the time limit,
// when the task is stopped, or when StarkLLM quits (with every program it started)
function runCommand(command, { cwd, timeoutMs, signal }) {
  if (!featureOn('terminal')) return Promise.reject(new Error('the terminal is off on this system'));
  return new Promise((resolve) => {
    const win32 = process.platform === 'win32';
    const child = win32
      ? spawn(system32('powershell'), ['-NoLogo', '-NoProfile', '-NonInteractive', '-Command',
        `[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; ${command}`],
      { cwd, env: commandEnv(cwd, { offline: getShared().isOffline() }), windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] })
      : spawn('bash', ['-c', command], { cwd, env: commandEnv(cwd, { offline: getShared().isOffline() }), detached: true, stdio: ['ignore', 'pipe', 'pipe'] });
    running.add(child);
    let out = '';
    const add = (b) => { if (out.length < 400000) out += b.toString('utf8'); };
    child.stdout.on('data', add);
    child.stderr.on('data', add);
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; killTree(child); }, timeoutMs);
    const watch = setInterval(() => { if (signal && signal.stopped) killTree(child); }, 300);
    const done = (code) => {
      clearTimeout(timer);
      clearInterval(watch);
      running.delete(child);
      resolve({ code: code == null ? -1 : code, output: out.replace(/\x1b\[[0-9;]*[A-Za-z]/g, ''), timedOut });
    };
    child.on('error', (e) => { add(Buffer.from(String(e.message))); done(-1); });
    child.on('close', done);
  });
}

function stopCommands() { for (const child of running) killTree(child); }

const ollamaPost = () => getShared().wrapFetch(fetch, 'web_task', 'The local AI model (Ollama on this computer) describes a web page that has no readable text');

// What a screenshot of the page shows, in a few sentences, by a local image model (webtask-core.js puts it in the page
// text for the model of the task, marked as a description). At most 60 s; '' on any problem.
async function describePicture(model, png) {
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), 60000);
  try {
    const res = await ollamaPost()(OLLAMA_URL + '/api/chat', {
      method: 'POST',
      signal: abort.signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model, stream: false, options: { temperature: 0, num_predict: 400 },
        messages: [{ role: 'user', content: 'Describe this screenshot of a web page for someone who cannot see it: what kind of page it is, its visible texts, buttons and fields, and any boxes and arrows between them, in order. Only what is visible; at most 12 short sentences.', images: [png] }],
      }),
    });
    if (!res.ok) return '';
    const j = await res.json();
    if (remoteOf(j)) return '';
    return String((j.message && j.message.content) || '').trim().slice(0, 3000);
  } catch {
    return '';
  } finally { clearTimeout(timer); }
}

// The context window per model (context-size.js: the model's limit, the video memory, STARKLLM_CONTEXT_MAX), shared by
// all web tasks of this run so the size per model only grows.
let sizer = null;
function contextSizer() {
  if (!sizer) {
    const post = getShared().wrapFetch(fetch, 'web_task', 'The local AI model (Ollama on this computer): the context size of a model for a web task');
    sizer = contextSize.createContextSizer({ post, ollamaUrl: OLLAMA_URL, hardwareFile: contextSize.hardwareFileIn(app.getPath('userData')) });
  }
  return sizer;
}

// The local AI model (Ollama on this PC). Recorded by the network layer like every connection of the app.
// run: the task the call is for: "Stop" and "Take over" end a call that runs (run.abortCall).
function ollamaChat(model, run, { cloud = false } = {}) {
  const post = getShared().wrapFetch(fetch, 'web_task', 'The local AI model (Ollama on this computer) chooses the next step of a web task');
  // call: what webtask-small.js chose for this step: { options: sampling, think, format: the JSON schema of the reply }.
  // A model without tools gets none (Ollama answers 400 to tools it cannot use): its reply is held to the schema instead.
  return async (messages, tools, call = {}) => {
    const abort = new AbortController();
    const stop = () => abort.abort();
    run.abortCall = stop;
    if (run.abort) run.abort.signal.addEventListener('abort', stop, { once: true });
    try {
      const numCtx = await contextSizer().numCtx(model, messages, tools, call.options && call.options.num_predict);
      const res = await post(OLLAMA_URL + '/api/chat', {
        method: 'POST',
        signal: abort.signal,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model, messages, ...(Array.isArray(tools) && tools.length ? { tools } : {}), ...(call.format ? { format: call.format } : {}),
          stream: false, think: call.think === true, options: { temperature: 0.1, ...call.options, num_ctx: numCtx },
        }),
      });
      if (!res.ok) {
        const detail = await res.text().catch(() => '');
        throw new Error(`Ollama ${res.status}: ${detail.slice(0, 200)}`);
      }
      const j = await res.json();
      if (!cloud && remoteOf(j)) throw new Error('The AI model does not run on this computer.');
      return require('./webtask-replies').withoutThought(j.message, !call.format && contextSizer().alwaysThinks(model));
    } finally {
      if (run.abort) run.abort.signal.removeEventListener('abort', stop);
      if (run.abortCall === stop) run.abortCall = null;
    }
  };
}

// '' for a model of this PC; otherwise why a task does not start with it. A cloud model only when the user said yes to it
// in a question of the main process (confirm), never fully offline and never in a scheduled run.
async function modelNotAllowed(model, confirm) {
  const post = getShared().wrapFetch(fetch, 'web_task', 'Ollama on this computer says where the model of a web task runs');
  const m = await modelHost({ model, post, baseUrl: OLLAMA_URL });
  if (m.unknown) return { error: 'model-unknown' };
  if (!m.host) return { error: '', cloud: false };
  if (getShared().isOffline() || !confirm || !confirm.useCloudModel) return { error: 'cloud-model' };
  if (cloudAllowed.has(model)) return { error: '', cloud: true };
  if (!(await confirm.useCloudModel({ model, host: m.host }))) return { error: 'cancelled' };
  if (getShared().isOffline()) return { error: 'cloud-model' };
  cloudAllowed.add(model);
  return { error: '', cloud: true };
}

// Before a task starts: can the model do it, and how (webtask-model.js)? -> { error: '', profile } or { error, ... } for the page.
// A model without tools does a task on websites with JSON actions (profile.json, webtask-small.js). Only a task in a
// project folder needs real tool calls: 'model-no-tools', the task does not start; installed: fitting models that are
// already on this PC (nothing is downloaded).
// 'model-small': told once per model; the user goes on with smallOk. A scheduled run (nobody is there) is not held up by it.
const toldSmallFile = () => path.join(app.getPath('userData'), 'webtask-small-models.json');
const modelSettingsFile = () => path.join(app.getPath('userData'), 'webtask-model-settings.json');
async function modelCheck(model, { smallOk = false, scheduled = false, folder = false } = {}) {
  const post = getShared().wrapFetch(fetch, 'web_task', 'Ollama on this computer says whether the model of a task can use tools and how large it is');
  const settings = readModelSettings(modelSettingsFile(), fs);
  const fit = await modelProfile({ model, post, baseUrl: OLLAMA_URL, settings });
  // a small model plans its task first (webtask-small.js): by itself, or, when the setting says so, a larger model that
  // is already on this PC plans and the small one acts. Nothing is downloaded for it.
  const profile = { json: fit.json, small: fit.small, plan: plannerOf(settings) !== 'off', planner: '' };
  if (fit.small && plannerOf(settings) === 'bigger' && !folder) profile.planner = (await suitableInstalled({ post, baseUrl: OLLAMA_URL, not: model, limit: 1 }))[0] || '';
  if (fit.verdict === 'no-tools' && folder) return { error: 'model-no-tools', model, installed: await suitableInstalled({ post, baseUrl: OLLAMA_URL, not: model }) };
  if (fit.verdict !== 'small' || scheduled || readToldSmall(toldSmallFile(), fs).includes(model)) return { error: '', profile };
  if (!smallOk) return { error: 'model-small', model, size: fit.size };
  rememberToldSmall(toldSmallFile(), fs, model);
  return { error: '', profile };
}

// ── Scheduled web tasks (docs/roadmap-2026-12.md, R5; rules in schedule-core.js) ──
function schedulesFile() { return path.join(app.getPath('userData'), 'webtask-schedules.json'); }

function readSchedules() {
  try {
    const list = JSON.parse(fs.readFileSync(schedulesFile(), 'utf8'));
    return Array.isArray(list) ? list : [];
  } catch { return []; }
}

function writeSchedules(list) { fs.writeFileSync(schedulesFile(), JSON.stringify(list.slice(0, schedule.MAX_SCHEDULES), null, 1)); }

const scheduleListeners = new Set(); // chat pages that show the list
function scheduleChanged() { for (const wc of scheduleListeners) if (!wc.isDestroyed()) wc.send('webtask:schedules-changed'); }

async function stopScheduledRun() {
  if (!current || !current.scheduled) return;
  current.signal.stopped = true;
  current.signal.preempted = true; // the user's own task: this run did not happen, it runs again later
  if (current.abort) current.abort.abort(); // the model call that runs now ends at once
  for (let k = 0; k < 300 && current; k++) await sleep(100);
}

// One scheduled task, in a hidden window, looking only: every question is answered "no" by itself.
async function runScheduled(id, { log = () => {}, notify = true } = {}) {
  if (!featureOn('webTasks')) return { error: 'not-on-mac' };
  const s = readSchedules().find((x) => x.id === id);
  if (!s) return { error: 'unknown' };
  if (current || userStarting) return { error: 'busy' };
  if (getShared().isOffline()) return { error: 'offline' };
  const where = await modelNotAllowed(s.model, null);
  if (where.error) return { error: where.error };
  const fit = await modelCheck(s.model, { scheduled: true });
  if (fit.error) return fit;
  if (current || userStarting) return { error: 'busy' };
  const signal = { stopped: false, paused: false, untilResumed: async () => {}, resume: () => {} };
  const abort = new AbortController();
  current = { id: `sch-${s.id}`, signal, sender: null, scheduled: true, abort };
  bgPartition = s.signedIn === true ? PARTITION : SCHEDULED_PARTITION;
  let url = '';
  let result;
  try {
    const r = await runTask({
      task: s.task, language: taskLanguage(s.task) || LANGUAGE_NAMES[s.language] || 'English', browser: electronBrowser(openBackgroundWindow, signal), llm: ollamaChat(s.model, current),
      ask: schedule.lookingOnlyAsk, emit: (e) => { if (e.type === 'answer' && e.url) url = e.url; }, signal,
      siteRule: (host) => perms.levels().siteRule(host), saveSiteRule: () => {},
      maxSteps: 20, maxMinutes: 8, lookOnly: true, model: fit.profile, contextWindow: () => contextSizer().maxContext(s.model), cookies: readSettings(settingsFile(), fs).cookies,
      planner: fit.profile && fit.profile.planner ? ollamaChat(fit.profile.planner, current) : null,
    });
    result = { status: r.status, answer: r.answer || r.error || '', url, userStep: Boolean(r.facts && r.facts.userStep) };
  } catch (e) {
    result = { status: 'error', answer: String(e && e.message), url };
  } finally {
    current = null;
    // the hidden window of the run is closed; a window the user has open stays
    closeBackgroundWindow();
    const ses = sessionsReady.get(SCHEDULED_PARTITION);
    if (ses && ses.clearStorageData) ses.clearStorageData().catch(() => {});
  }
  // a run that gave way to the user's own task, or ended with StarkLLM, is not recorded: it runs again later
  if (signal.preempted) return { error: 'preempted' };
  const list = readSchedules();
  const k = list.findIndex((x) => x.id === id);
  if (k < 0) return { error: 'unknown' };
  const done = schedule.recordRun(list[k], result);
  const { isChange, change, ...kept } = done;
  list[k] = kept;
  writeSchedules(list);
  log(`scheduled web task ${id}: ${result.status}${isChange ? ' (changed)' : ''}`);
  if (isChange && notify && Notification.isSupported()) {
    const n = new Notification({ title: t('StarkLLM: the answer changed'), body: `${s.task.slice(0, 80)}\n${schedule.changeText(change, result.answer, t)}` });
    n.on('click', () => {
      const main = BrowserWindow.getAllWindows().find((x) => x !== win && !x.isDestroyed());
      if (main) { main.show(); main.focus(); }
    });
    n.show();
  }
  scheduleChanged();
  return { ok: true, schedule: kept, changed: isChange };
}

let scheduleTimer = null;
let scheduleStart = null;
// The main window closed: no more scheduled runs, the one that runs ends now and its hidden window is closed, so
// StarkLLM does not stay open unseen. The user's web-task window closes too: left open, it kept StarkLLM running
// without a main window, and starting StarkLLM again then showed nothing (2.7.0 rc2 §51).
function shutdown() {
  if (scheduleStart) { clearTimeout(scheduleStart); scheduleStart = null; }
  if (scheduleTimer) { clearInterval(scheduleTimer); scheduleTimer = null; }
  if (current) {
    current.signal.stopped = true;
    current.signal.preempted = Boolean(current.scheduled);
    if (current.abort) current.abort.abort();
    if (current.abortCall) current.abortCall();
    current.signal.resume();
  }
  stopCommands();
  closeBackgroundWindow();
  if (win && !win.isDestroyed()) win.close();
}

function startScheduler(log) {
  if (scheduleTimer || !featureOn('webTasks')) return;
  const tick = async () => {
    if (current || getShared().isOffline()) return;
    const due = schedule.dueSchedules(readSchedules(), new Date());
    if (due.length) await runScheduled(due[0].id, { log });
  };
  // the first check two minutes after the start (a run missed while the PC was off), then every minute
  scheduleStart = setTimeout(() => { tick().catch(() => {}); }, 120000);
  scheduleTimer = setInterval(() => { tick().catch(() => {}); }, 60000);
}

// IPC for the chat page. fromApp(event) is the same check as for the other bridges: only StarkLLM's own page.
function register(ipcMain, { fromApp, log = () => {}, confirm = null, ports = () => [] }) {
  ownPorts = () => {
    const mine = [];
    try { const u = new URL(OLLAMA_URL); mine.push(Number(u.port) || (u.protocol === 'https:' ? 443 : 80)); } catch { /* no address */ }
    try { mine.push(...ports()); } catch { /* none known */ }
    return mine;
  };
  // a site that asks who the user is gets no certificate of Windows or macOS by itself (Electron would send the first one)
  app.on('select-client-certificate', (event, _wc, _url, _list, callback) => { event.preventDefault(); callback(); });
  sweepBoxes({ dir: app.getPath('userData'), tempRoot: os.tmpdir(), fs, spawn }).catch(() => {}); // walls left open by a crash
  const allowed = (fn) => async (event, ...args) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      return await fn(event, ...args);
    } catch (e) {
      return { error: 'failed', message: e.message };
    }
  };

  // a folder of an earlier run: asked once in this run
  async function folderConfirmed(folder) {
    if (!readFolders().includes(folder) || unsuitableFolder(folder) || namesOtherPlace(folder) || !fs.existsSync(folder)) return 'folder';
    const real = fs.realpathSync(folder);
    if (unsuitableFolder(real)) return 'folder';
    if (foldersOfThisRun.has(real)) return '';
    if (!confirm || !(await confirm.useFolder({ folder, real }))) return 'cancelled';
    if (!fs.existsSync(folder) || fs.realpathSync(folder) !== real) return 'folder';
    foldersOfThisRun.add(real);
    return '';
  }

  ipcMain.handle('webtask:start', allowed(async (event, opts = {}) => {
    const task = String(opts.task || '').trim().slice(0, 2000);
    const model = String(opts.model || '').trim();
    // a terminal task is a web task with a folder: neither starts where its feature is off (platform-features.js)
    if (!featureOn('webTasks') || (opts.folder && !featureOn('terminal'))) return { error: 'not-on-mac' };
    if (!task) return { error: 'empty' };
    if (!model) return { error: 'no-model' };
    if (current && !current.scheduled) return { error: 'busy' };
    if (opts.folder) {
      const why = await folderConfirmed(String(opts.folder));
      if (why) return { error: why };
    }
    const where = await modelNotAllowed(model, confirm);
    if (where.error) return { error: where.error };
    // a model of this PC without tools works with JSON actions on websites and does not start in a project folder; a
    // small one is told once (a cloud model is not of this PC)
    let profile = null;
    if (!where.cloud) {
      const fit = await modelCheck(model, { smallOk: opts.smallOk === true, folder: Boolean(opts.folder) });
      if (fit.error) return fit;
      profile = fit.profile;
    }
    if (current && !current.scheduled) return { error: 'busy' };
    if (current && current.scheduled) {
      userStarting = true; // the user's own task comes first
      try { await stopScheduledRun(); } finally { setTimeout(() => { userStarting = false; }, 2000); }
    }
    if (current) return { error: 'busy' };
    // confidential (the privacy switch): no task at all, also none in a project folder
    if (getShared().isConfidential()) return { error: 'confidential' };
    // the terminal: only a folder the user chose in the folder dialog
    let terminal = null;
    let box = null;
    if (opts.folder) {
      const folder = String(opts.folder);
      if (namesOtherPlace(folder) || !fs.existsSync(folder) || !foldersOfThisRun.has(fs.realpathSync(folder))) return { error: 'folder' };
      box = boxFor({ folder, runCommand, tempRoot: os.tmpdir(), dir: app.getPath('userData'), spawn, fs, env: () => commandEnv(folder, { offline: getShared().isOffline() }) });
      terminal = createTerminal({ root: folder, fs, run: box.run, offline: () => getShared().isOffline(), walled: box.walled, walledFor: box.walledFor });
    }
    // fully offline: without a project folder there is nothing to do; with one, the folder only (no browser)
    const offline = getShared().isOffline();
    if (offline && !terminal) return { error: 'offline' };
    // a task with a project folder gets the browser only when the user switched the web task on as well
    const browserOn = !offline && (!terminal || opts.browser === true);
    const id = `t${Date.now()}`;
    // pause: the loop waits before its next step until resume() (or stop) is called
    let wake = null;
    const signal = {
      stopped: false,
      paused: false,
      untilResumed: () => new Promise((resolve) => { if (!signal.paused || signal.stopped) resolve(); else wake = resolve; }),
      resume: () => { signal.paused = false; if (wake) { const w = wake; wake = null; w(); } },
    };
    const sender = event.sender;
    // A task works in a local tool only when the user's own words name its listed address: then in that tool only, with
    // a model of this PC, without a project folder. Decided here, once, for the whole task.
    const local = browserOn && !terminal && !where.cloud ? localAllow.taskOrigin(task, localList()) : '';
    const line = createLine({ changed: () => { if (current && current.line === line) sendBar(); } });
    current = { id, signal, sender, local, line, temporary: opts.temporary === true }; // temporary: a task of a temporary chat, its pages stay out of the history
    userHid = false; // a new task: the window comes forward again
    const send = (e) => {
      if (!sender.isDestroyed()) sender.send('webtask:event', { id, ...e });
      // the loop is waiting at its pause point (nothing of the task acts on the page now)
      if (current && current.id === id && (e.type === 'paused' || e.type === 'resumed')) current.atPause = e.type === 'paused';
      if (line.event(e) || ['started', 'ask', 'paused', 'resumed', 'ended'].includes(e.type)) sendBar();
    };
    let q = 0;
    const ask = (question) => (question.type === 'confirm' && perms.levels().outwardClosed(question.url) ? Promise.resolve({ ok: false }) : new Promise((resolve) => { // "never" on the permissions page
      const qid = `${id}-q${++q}`;
      pending.set(qid, (v) => { resolve(v); if (question.type !== 'handoff') try { presentTask(); } catch { /* only the place */ } }); // answered: the task window on top again
      if (question.native || question.type === 'command') nativeQuestions.set(qid, { type: question.type, command: String(question.text), ...question.native, folder: opts.folder ? String(opts.folder) : '', asking: false });
      // a step for the user happens in the browser window: bring it to the front
      if (question.type === 'handoff' && win && !win.isDestroyed()) { showTaskTab(); win.show(); win.focus(); } else try { presentTask(); chatToFront(false); } catch { /* placing windows never stops a task */ } // a card: seen, not focused; the chat above the window
      // native: after the yes on the card the main process asks once more in a dialog of its own; the card says so and waits
      send({ type: 'ask', qid, ask: question.type, text: question.text, url: question.url || '', kind: question.kind || '', extra: question.extra || null, ...(nativeQuestions.has(qid) ? { native: true } : {}) });
    }));
    // a short follow-up ("ja", "weiter") has the language of the task before, not of the interface (MSI B1: English end text)
    const language = taskLanguage(task) || (opts.previous && taskLanguage(String(opts.previous.task || ''))) || LANGUAGE_NAMES[String(opts.language || '').slice(0, 2)] || 'English';
    // a follow-up: the task before it and its answer (from the chat, so plain text and short)
    // what a task read in a local tool is not handed to a task on the internet, nor the other way round
    const prev = opts.previous && typeof opts.previous === 'object' && lastTaskLocal === local
      ? { task: String(opts.previous.task || '').slice(0, 2000), answer: String(opts.previous.answer || '').slice(0, 4000), private: lastTaskPrivate, findings: findingsOf(opts.previous.findings) }
      : null;
    // each task works in a tab of its own (made when it opens its first page); a follow-up goes on in the tab of the
    // task before, if it is still open. A new task does not see the page of an earlier one.
    if (prev && prev.task && lastTaskTab != null && tabs.has(lastTaskTab) && localOfTab(lastTaskTab) === local) {
      current.tabId = lastTaskTab;
      tabs.setKind(lastTaskTab, 'task');
      showTaskTab();
    }
    send({ type: 'started', task, folder: terminal ? terminal.folderName : '', taskId: id, local });
    if (terminal) { lastTerminal = terminal; lastTerminalTask = id; }
    runTask({ task, language, browser: line.watch(electronBrowser(null, signal)), llm: ollamaChat(model, current, { cloud: where.cloud }), ask, emit: send, signal, previous: prev && prev.task ? prev : null,
      siteRule: (host) => perms.levels().siteRule(host), // permissions.js: the user's levels per account
      saveSiteRule: (host, rule) => { perms.fromCard(host, rule); },
      terminal, browserOn, offline, localTool: local, model: profile, contextWindow: () => contextSizer().maxContext(model),
      // a larger model of this PC that plans for a small one (only when the setting says so)
      planner: profile && profile.planner ? ollamaChat(profile.planner, current) : null,
      // the notes and ready workflows of a known tool (webtask-knowledge.js) only at the address the user allowed for this task
      localAllowed: local ? { origins: [local], model: where.cloud ? '' : model } : null,
      cookies: readSettings(settingsFile(), fs).cookies, saveCookies: (choice) => { writeCookies(settingsFile(), fs, choice); } })
      .then((r) => { lastTaskPrivate = Boolean(terminal || (r && r.private)); lastTaskLocal = local; })
      .catch((e) => send({ type: 'error', text: e.message }))
      .finally(() => {
        // a run that was let go by a second "Stop" (see webtask:stop) leaves the task after it alone
        const mine = !current || current.id === id;
        if (mine) {
          stopCommands();
          if (current && current.tabId != null && tabs.has(current.tabId)) lastTaskTab = current.tabId;
          current = null;
          for (const resolve of pending.values()) resolve({ ok: false });
          pending.clear();
          nativeQuestions.clear();
          // V1: the task's window goes away 5 s after the end (its last page seen), unless the user brought it up himself
          setTimeout(() => { if (!current && !userShown) { if (win && !win.isDestroyed() && win.isVisible()) win.hide(); chatPlace.restore(); } }, 5000);
        }
        if (box) box.close().catch(() => {}); // the wall's rights and temp folder go with the task
        send({ type: 'ended' });
        log(`web task ${id} ended`);
      });
    return { ok: true, id };
  }));

  // How the installed models suit web tasks (the badge in the model list), and for the chosen model a stronger one
  // that is already on this PC (webtask-model.js). Ollama on this PC is asked; nothing is downloaded.
  const fitPost = () => getShared().wrapFetch(fetch, 'web_task', 'Ollama on this computer says whether a model can use tools and how large it is');
  ipcMain.handle('webtask:model-fits', allowed(async (_event, models) => {
    if (!featureOn('webTasks') || getShared().isConfidential()) return { fits: {} };
    return { fits: await suitabilityOf({ models, post: fitPost(), baseUrl: OLLAMA_URL }) };
  }));
  ipcMain.handle('webtask:model-advice', allowed(async (_event, model) => {
    const name = String(model || '').trim().slice(0, 200);
    if (!name || !featureOn('webTasks') || getShared().isConfidential()) return { fit: '', stronger: '' };
    return adviceFor({ model: name, post: fitPost(), baseUrl: OLLAMA_URL });
  }));

  ipcMain.handle('webtask:reply', allowed(async (_event, qid, answer = {}) => {
    const id = String(qid);
    const resolve = pending.get(id);
    if (!resolve) return { error: 'unknown' };
    let ok = Boolean(answer.ok);
    // a command, and a change of a file that runs or decides what runs, only after the yes in a dialog of the main
    // process, which shows exactly this
    const q = nativeQuestions.get(id);
    if (q && ok) {
      if (q.asking) return { error: 'asking' }; // its dialog is open: that answer counts, the card keeps waiting
      q.asking = true;
      const wanted = () => pending.get(id) === resolve;
      const again = Boolean(answer.remember) && !q.deletes && q.canRemember === true;
      try {
        ok = confirm ? (await confirm[q.type === 'command' ? 'runCommand' : 'changeFile']({ ...q, again }, wanted)) === true : false;
      } catch {
        q.asking = false; // no answer was given: the question stays
        return { error: 'busy' };
      }
      if (!wanted()) return { error: 'unknown' }; // the task was stopped meanwhile
    }
    nativeQuestions.delete(id);
    pending.delete(id);
    // choice: the answer to the question about a cookie banner
    resolve({ ok, text: String(answer.text || '').slice(0, 1000), remember: ok && Boolean(answer.remember), choice: ok && (answer.choice === 'accept' || answer.choice === 'necessary') ? answer.choice : '' });
    sendBar(); // the AI goes on
    return { ok: true };
  }));

  // The terminal: the user chooses the project folder in the system's folder dialog (StarkLLM never picks one itself)
  ipcMain.handle('webtask:choose-folder', allowed(async (event) => {
    if (!featureOn('terminal')) return { error: 'not-on-mac' };
    const parent = BrowserWindow.fromWebContents(event.sender);
    const r = await dialog.showOpenDialog(parent, { title: t('Choose the project folder for the terminal'), properties: ['openDirectory'] });
    if (r.canceled || !r.filePaths || !r.filePaths[0]) return { canceled: true };
    const folder = r.filePaths[0];
    const why = unsuitableFolder(folder);
    if (why) return { error: 'unsuitable', why };
    const folders = [folder, ...readFolders().filter((f) => f !== folder)].slice(0, 10);
    fs.writeFileSync(foldersFile(), JSON.stringify(folders, null, 1));
    foldersOfThisRun.add(fs.realpathSync(folder));
    return { ok: true, folder, name: path.basename(folder) };
  }));

  // "Undo the file changes" of the last task (not while a task runs)
  ipcMain.handle('webtask:undo', allowed(async (_event, taskId) => {
    if (current && !current.scheduled) return { error: 'busy' };
    if (!lastTerminal) return { error: 'nothing' };
    if (taskId && String(taskId) !== lastTerminalTask) return { error: 'not-latest' };
    const files = lastTerminal.undo();
    return { ok: true, files };
  }));
  // Scheduled web tasks: list, add (from a finished web task), pause, run now, remove
  ipcMain.handle('webtask:schedules', allowed(async (event) => {
    scheduleListeners.add(event.sender);
    return { schedules: readSchedules() };
  }));
  ipcMain.handle('webtask:schedule-add', allowed(async (_event, opts = {}) => {
    if (!featureOn('webTasks')) return { error: 'not-on-mac' };
    const list = readSchedules();
    if (list.length >= schedule.MAX_SCHEDULES) return { error: 'too-many' };
    const s = schedule.makeSchedule(opts);
    if (!s) return { error: 'invalid' };
    const where = await modelNotAllowed(s.model, null);
    if (where.error) return { error: where.error };
    const fit = await modelCheck(s.model, { scheduled: true });
    if (fit.error) return fit;
    if (s.signedIn && !(confirm && confirm.useSignIns && await confirm.useSignIns({ task: s.task }))) return { error: 'cancelled' };
    writeSchedules([...readSchedules(), s].slice(0, schedule.MAX_SCHEDULES));
    scheduleChanged();
    return { ok: true, schedule: s };
  }));
  ipcMain.handle('webtask:schedule-signed-in', allowed(async (_event, id, on) => {
    const one = readSchedules().find((x) => x.id === String(id));
    if (!one) return { error: 'unknown' };
    if (on === true && !(confirm && confirm.useSignIns && await confirm.useSignIns({ task: one.task }))) return { error: 'cancelled' };
    writeSchedules(readSchedules().map((x) => (x.id === one.id ? { ...x, signedIn: on === true } : x)));
    scheduleChanged();
    return { ok: true };
  }));
  ipcMain.handle('webtask:schedule-enabled', allowed(async (_event, id, enabled) => {
    const list = readSchedules().map((x) => (x.id === String(id) ? { ...x, enabled: Boolean(enabled) } : x));
    writeSchedules(list);
    scheduleChanged();
    return { ok: true };
  }));
  ipcMain.handle('webtask:schedule-remove', allowed(async (_event, id) => {
    writeSchedules(readSchedules().filter((x) => x.id !== String(id)));
    scheduleChanged();
    return { ok: true };
  }));
  ipcMain.handle('webtask:schedule-run', allowed(async (_event, id) => runScheduled(String(id), { log })));
  startScheduler(log);

  // Settings: the user's site rules, to see and remove them
  // (permissions.js keeps them per account now; removing a "never" asks in a dialog of the app)
  perms.register(ipcMain, { allowed, confirm, log, legacy: readRules, mirror: writeRule });
  ipcMain.handle('webtask:sites', allowed(async () => ({ rules: perms.levels().siteRules() })));
  ipcMain.handle('webtask:site-rule', allowed(async (_event, host, rule) => perms.siteRule(confirm, host, rule)));

  // Settings: the user's choice for cookie banners ('accept' | 'necessary' | '' = not decided, ask at the next banner);
  // it holds from the next task on
  ipcMain.handle('webtask:settings', allowed(async () => readSettings(settingsFile(), fs)));
  ipcMain.handle('webtask:set-cookies', allowed(async (_event, value) => writeCookies(settingsFile(), fs, typeof value === 'string' ? value : 'invalid') || { error: 'invalid' }));

  // Settings: the local tools the user allowed. Adding one: the address is checked, then the main process asks in a
  // dialog of its own; only that yes counts. Removing needs no question.
  ipcMain.handle('webtask:local-origins', allowed(async () => ({ origins: localList() })));
  ipcMain.handle('webtask:local-origin-add', allowed(async (_event, text) => {
    if (!featureOn('webTasks')) return { error: 'not-on-mac' };
    const entry = localAllow.parseEntry(text);
    if (entry.error) return { error: entry.error };
    if (localAllow.isOwnAddress(entry.origin, ownPorts())) return { error: 'own' };
    if (localList().some((e) => e.origin === entry.origin)) return { ok: true, origins: localList() };
    if (localList().length >= localAllow.MAX_ENTRIES) return { error: 'too-many' };
    const owner = account;
    if (!confirm || !confirm.allowLocalTool || (await confirm.allowLocalTool({ origin: entry.origin })) !== true) return { error: 'cancelled' };
    if (account !== owner) return { error: 'cancelled' }; // another account signed in meanwhile
    writeLocalList([...localList().filter((e) => e.origin !== entry.origin), { origin: entry.origin, added: new Date().toISOString(), used: '' }]);
    log('a local tool was allowed for the browser window');
    return { ok: true, origins: localList() };
  }));
  ipcMain.handle('webtask:local-origin-remove', allowed(async (_event, origin) => {
    removeLocal(String(origin || ''));
    return { ok: true, origins: localList() };
  }));

  // the user takes over: the task waits after its current step; the window comes to the front
  ipcMain.handle('webtask:pause', allowed(async () => {
    if (!current) return { error: 'not-running' };
    if (win && !win.isDestroyed()) { win.show(); win.focus(); }
    await userTakesOver();
    return { ok: true };
  }));

  ipcMain.handle('webtask:resume', allowed(async () => {
    if (!current) return { error: 'not-running' };
    handBack();
    return { ok: true };
  }));

  // the user's own use of StarkLLM's browser (the web task chip in the chat)
  ipcMain.handle('webtask:open-browser', allowed(async (_event, url) => (getShared().isOffline() ? { error: 'offline' } : require('./user-page').show(url, { isWeb, hasTabs: () => tabs.count > 0, openWindow: openBrowserForUser, openPage: openForUser }))));

  // "Save the page to the workspace": the text the window shows now (also after a sign-in or a search), for the
  // engine to keep as a document. Only the page of StarkLLM's own window, only when no task runs.
  ipcMain.handle('webtask:page', allowed(async () => {
    if (current) return { error: 'busy' };
    if (!win || win.isDestroyed()) return { error: 'no-window' };
    const wc = activePage();
    const url = wc ? wc.getURL() : '';
    if (!isWeb(url)) return { error: 'no-page' };
    const text = await inPage(wc, 'window.__starkllm.read()');
    return { url, title: wc.getTitle(), text: String(text || '') };
  }));

  ipcMain.handle('webtask:temporary-closed', allowed(async () => (current && current.temporary && !current.scheduled ? (await stopTask(), { ok: true }) : { ok: false }))); // its chat was closed: the task ends
  ipcMain.handle('webtask:stop', allowed(stopTask = async () => {
    if (current && !current.scheduled && current.stopAsked && Date.now() - current.stopAsked >= STOP_GRACE_MS) {
      // stopped before and still not ended (a step that does not come back): the chat is not held by it any longer;
      // the run's own end, when it comes, no longer counts (2.7.0 rc1 §50)
      const old = current;
      current = null;
      stopCommands();
      for (const resolve of pending.values()) resolve({ ok: false });
      pending.clear();
      nativeQuestions.clear();
      if (old.sender && !old.sender.isDestroyed()) old.sender.send('webtask:event', { id: old.id, type: 'ended' });
      sendBar();
      return { ok: true, forced: true };
    }
    if (current) {
      current.signal.stopped = true;
      current.signal.resume(); // a paused task ends too
      if (current.abortCall) current.abortCall();
      if (!current.scheduled) current.stopAsked = current.stopAsked || Date.now();
    }
    stopCommands();
    for (const resolve of pending.values()) resolve({ ok: false });
    pending.clear();
    nativeQuestions.clear();
    sendBar();
    return { ok: true };
  }));

  ipcMain.handle('webtask:theme', allowed(async (_e, theme) => titleBar.setTheme(theme)));
  ipcMain.handle('webtask:show', allowed(async () => {
    if (win && !win.isDestroyed()) { win.show(); win.focus(); return { ok: true }; }
    return { ok: false };
  }));

  // Settings: forget everything the StarkLLM browser stored (cookies, sign-ins, cache)
  ipcMain.handle('webtask:clear-data', allowed(async () => {
    await session.fromPartition(PARTITION).clearStorageData();
    await session.fromPartition(PARTITION).clearCache();
    for (const e of localList()) {
      const ses = session.fromPartition(localAllow.partitionOf(e.origin));
      await ses.clearStorageData();
      await ses.clearCache();
    }
    return { ok: true };
  }));
}

// the fully offline switch closes a task that runs
function stopForOffline() {
  if (current) {
    current.signal.stopped = true;
    current.signal.resume();
    if (current.abort) current.abort.abort();
    if (current.abortCall) current.abortCall();
    sendBar();
  }
  stopCommands();
  closeBackgroundWindow();
  // the open pages end: what they keep open (a socket, a call) would go on sending
  for (const [id, v] of views) {
    const wc = v.view.webContents;
    if (wc.isDestroyed() || !isWeb(wc.getURL())) continue;
    v.failedUrl = wc.getURL();
    wc.stop();
    wc.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(messagePage(titleOfTab(id) || t('Not opened'), t('StarkLLM is fully offline: web pages are not opened.'), v.failedUrl))}`).catch(() => {});
  }
  for (const ses of sessionsReady.values()) cutOff(ses);
}

// the switch is off again: the pages can be loaded again
function setOffline(on) {
  setImmediate(sendBar); // the start page says it
  if (on) return stopForOffline();
  for (const ses of sessionsReady.values()) { try { if (ses.disableNetworkEmulation) ses.disableNetworkEmulation(); } catch { /* as it is */ } }
  return undefined;
}

module.exports = { register, runCommand, stopForOffline, setOffline, electronBrowser, hold, SCHEDULED_PARTITION, localFor, stopCommands, shutdown, PARTITION, readSchedules, unsuitableFolder: (d) => unsuitableFolder(d), addressOf, openHereHandler,
  refreshBar: () => sendBar(), setAccount, saveProfile };

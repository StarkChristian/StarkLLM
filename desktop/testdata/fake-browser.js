// A stand-in for Electron for tests of the browser window (webtask.js): windows, page views and the bar's messages.
// Load it before webtask.js. Not in test/: node --test runs every file there, and this one never ends by itself.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { EventEmitter } = require('events');
const Module = require('module');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-window-'));
const wins = [];
let ids = 0;
function contents() {
  const pages = [''];
  let destroyed = false;
  const wc = Object.assign(new EventEmitter(), {
    id: ++ids, sent: [], loads: [],
    isDestroyed: () => destroyed, close() { destroyed = true; }, getURL: () => pages.at(-1), getTitle: () => (String(pages.at(-1)).startsWith('about:') ? pages.at(-1) : pages.at(-1) ? `Page ${pages.at(-1)}` : ''), isLoading: () => false,
    loadURL: async (u) => { wc.loads.push(u); const href = new URL(u).href; pages.push(href); wc.emit('did-navigate', {}, href); wc.emit('did-stop-loading'); }, loadFile: async (f) => { pages.push(f); },
    capturePage: async () => ({ toBitmap: () => Buffer.alloc(8) }),
    navigationHistory: { canGoBack: () => pages.length > 2, canGoForward: () => false }, getZoomFactor: () => 1, focus() {}, stopFindInPage() {},
    setWindowOpenHandler() {}, send: (ch, s) => wc.sent.push([ch, s]), sendInputEvent() {}, insertText() {},
    setWebRTCIPHandlingPolicy() {}, setBackgroundThrottling() {}, stop() {}, executeJavaScriptInIsolatedWorld: async () => null,
  });
  return wc;
}
class View {
  constructor() { this.webContents = contents(); }
  setBounds(b) { this.bounds = b; }
  getBounds() { return this.bounds || {}; }
  setVisible(v) { this.visible = v; }
  setBackgroundColor() {}
}
class Win extends EventEmitter {
  constructor(options) {
    super();
    this.options = options;
    this.size = [1180, 940];
    this.webContents = contents();
    const children = [];
    this.contentView = { children, addChildView: (v) => { this.contentView.removeChildView(v); children.push(v); }, removeChildView: (v) => { const k = children.indexOf(v); if (k >= 0) children.splice(k, 1); } };
    this.gone = false;
    wins.push(this);
  }
  static fromWebContents() { return null; }
  static getAllWindows() { return wins.filter((w) => !w.gone); }
  getContentSize() { return this.size; }
  isDestroyed() { return this.gone; }
  isVisible() { return true; }
  isMinimized() { return false; }
  show() {}
  showInactive() {}
  moveTop() {}
  focus() {}
  setTitle(t) { this.title = t; }
  setTitleBarOverlay(o) { this.overlay = o; }
  close() { this.gone = true; this.emit('closed'); }
}
const barHandlers = {};
const barIpc = Object.assign(new EventEmitter(), { handle: (n, fn) => { barHandlers[n] = fn; } });
const electron = {
  app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {}, getLocale: () => 'en' },
  BrowserWindow: Win, WebContentsView: View, ipcMain: barIpc, nativeTheme: Object.assign(new EventEmitter(), { shouldUseDarkColors: false }),
  session: { fromPartition: () => ({ setPermissionRequestHandler() {}, setPermissionCheckHandler() {}, on() {}, webRequest: new Proxy({}, { get: () => () => {} }) }), defaultSession: {} },
  dialog: {}, Notification: class { static isSupported() { return false; } }, shell: {}, Menu: {}, clipboard: {}, net: {}, safeStorage: { isEncryptionAvailable: () => false },
};
const load = Module._load;
Module._load = function (name, ...rest) { return name === 'electron' ? electron : load.call(this, name, ...rest); };
if (process.platform === 'darwin') Object.defineProperty(process, 'platform', { ...Object.getOwnPropertyDescriptor(process, 'platform'), value: 'win32' }); // web tasks are off on a Mac
require('../netguard').initShared(userData);
const webtask = require('../webtask');
const handlers = {};
webtask.register({ handle: (n, fn) => { handlers[n] = fn; } }, { fromApp: () => true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const events = [];
const sender = { isDestroyed: () => false, send: (_ch, e) => events.push(e) };
const win = () => wins.find((w) => !w.gone);
module.exports = {
  electron, webtask, barHandlers, events, sleep, win,
  until: async (fn, what) => { for (let k = 0; k < 1200; k++) { if (fn()) return; await sleep(5); } throw new Error(`never: ${what}`); },
  call: (name, ...args) => handlers[name]({ sender }, ...args),
  views: () => win().contentView.children,
  shown: () => win().contentView.children.find((v) => v.visible),
  state: () => win().webContents.sent.filter(([ch]) => ch === 'webbar:state').pop()[1],
  act: (what, arg = {}) => barIpc.emit('webbar:act', { sender: win().webContents }, what, arg),
  go: (what) => barIpc.emit('webbar:go', { sender: win().webContents }, what),
  open: (text, newTab = false) => barIpc.emit('webbar:open', { sender: win().webContents }, text, newTab),
};

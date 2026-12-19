// The colours of the browser window, and its title bar. The window wears the theme chosen in StarkLLM: the page sends
// its colours (frontend/src/utils/browserTheme.js); until it has, the window has those of Paper or Doodle Night, as
// Windows is light or dark. Websites keep their own look and only hear "light" or "dark" (prefers-color-scheme).
// On Windows the tabs sit in the title bar, as in other browsers. Windows still draws its own minimise, maximise and
// close buttons at the end of the row; webtask-bar.html keeps their place free and makes the empty part of the row the
// handle to move the window. On other systems the window keeps its ordinary title bar.
const { nativeTheme } = require('electron');

// the colours of the tab row (--strip and --ink of webtask-bar.html; test/webtask-titlebar.test.js compares them)
const COLOURS = { light: { color: '#e6dfd2', symbolColor: '#29251f' }, dark: { color: '#0b141a', symbolColor: '#e9edef' } };
// the colours of webtask-bar.html a theme sets; all others belong to light and dark
const NAMES = ['strip', 'bg', 'tile', 'field', 'ink', 'muted', 'line', 'accent'];

let theme = null;             // { scheme, strip, bg, ... } of the theme chosen in StarkLLM
const changed = new Set();    // the open windows

/** The theme as the page sent it: every colour '#rrggbb' and a scheme, or null. */
function checked(t) {
  if (!t || typeof t !== 'object' || !['light', 'dark'].includes(t.scheme)) return null;
  if (!NAMES.every((n) => typeof t[n] === 'string' && /^#[0-9a-f]{6}$/i.test(t[n]))) return null;
  return Object.fromEntries(['scheme', ...NAMES].map((n) => [n, t[n]]));
}

function setTheme(sent) {
  const next = checked(sent);
  if (!next) return false;
  theme = next;
  nativeTheme.themeSource = next.scheme; // prefers-color-scheme of every page, the websites too
  for (const change of changed) change();
  return true;
}

const overlay = (height) => ({ ...(theme ? { color: theme.strip, symbolColor: theme.ink } : COLOURS[nativeTheme.shouldUseDarkColors ? 'dark' : 'light']), height });

// options for new BrowserWindow
function options(height, platform = process.platform) {
  return { ...(theme ? { backgroundColor: theme.bg } : {}), ...(platform === 'win32' ? { titleBarStyle: 'hidden', titleBarOverlay: overlay(height) } : {}) };
}

// the theme, or light and dark, change while the window is open: its page and its buttons change with it
function follow(win, height, platform = process.platform) {
  const buttons = () => { if (platform === 'win32' && !win.isDestroyed()) win.setTitleBarOverlay(overlay(height)); };
  const page = () => { if (theme && !win.isDestroyed()) win.webContents.send('webbar:theme', theme); };
  const change = () => { buttons(); page(); };
  nativeTheme.on('updated', buttons);
  changed.add(change);
  win.webContents.on('did-finish-load', page);
  win.once('closed', () => { nativeTheme.removeListener('updated', buttons); changed.delete(change); });
}

module.exports = { COLOURS, NAMES, checked, setTheme, options, follow };

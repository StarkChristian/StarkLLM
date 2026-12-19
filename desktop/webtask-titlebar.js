// The tabs of the browser window sit in its title bar, as in other browsers (Windows only). Windows still draws its own
// minimise, maximise and close buttons at the end of the row; webtask-bar.html keeps their place free and makes the empty
// part of the row the handle to move the window. On other systems the window keeps its ordinary title bar.
const { nativeTheme } = require('electron');

// the colours of the tab row (--strip and --ink of webtask-bar.html; test/webtask-titlebar.test.js compares them)
const COLOURS = { light: { color: '#e6dfd2', symbolColor: '#29251f' }, dark: { color: '#191714', symbolColor: '#f4efe6' } };

const overlay = (height) => ({ ...COLOURS[nativeTheme.shouldUseDarkColors ? 'dark' : 'light'], height });

// options for new BrowserWindow
function options(height, platform = process.platform) {
  return platform === 'win32' ? { titleBarStyle: 'hidden', titleBarOverlay: overlay(height) } : {};
}

// light and dark change while the window is open: its buttons change with it
function follow(win, height, platform = process.platform) {
  if (platform !== 'win32') return;
  const change = () => { if (!win.isDestroyed()) win.setTitleBarOverlay(overlay(height)); };
  nativeTheme.on('updated', change);
  win.once('closed', () => nativeTheme.removeListener('updated', change));
}

module.exports = { COLOURS, options, follow };

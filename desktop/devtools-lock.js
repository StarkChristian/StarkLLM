// Developer tools stay closed in the installed app (app.isPackaged); a run from source (npm start) keeps them.
// Three layers, so that one gap does not open them: every window and view is created with devTools off
// (devToolsAllowed), Windows and Linux get no menu (Electron's default menu holds "Toggle Developer Tools" and its
// Ctrl+Shift+I, even with the menu bar hidden), and every web page ignores the usual keys and closes them if they open.
const LETTERS = new Set(['i', 'j', 'c']);

// for webPreferences.devTools of every BrowserWindow and WebContentsView
function devToolsAllowed(app) {
  return !(app && app.isPackaged);
}

// input: what 'before-input-event' gives. F12; Ctrl+Shift+I/J/C (Windows, Linux); Cmd+Option+I/J/C and Cmd+Shift+C (macOS)
function isDevToolsKey(input, platform = process.platform) {
  if (!input || input.type !== 'keyDown') return false;
  if (input.code === 'F12' || String(input.key || '').toLowerCase() === 'f12') return true;
  // the physical key: with Option held, macOS gives another character in input.key
  const letter = /^Key[A-Z]$/.test(input.code || '') ? input.code.slice(3).toLowerCase() : String(input.key || '').toLowerCase();
  if (!LETTERS.has(letter)) return false;
  if (platform === 'darwin') return Boolean(input.meta && (input.alt || (input.shift && letter === 'c')));
  return Boolean(input.control && input.shift && !input.alt && !input.meta);
}

// call once, when the app is ready
function lockDevTools({ app, Menu, platform = process.platform }) {
  if (devToolsAllowed(app)) return false;
  if (platform !== 'darwin') Menu.setApplicationMenu(null); // macOS sets its own menu (mac-menu.js), without them
  app.on('web-contents-created', (_event, contents) => {
    contents.on('before-input-event', (event, input) => { if (isDevToolsKey(input, platform)) event.preventDefault(); });
    contents.on('devtools-opened', () => contents.closeDevTools());
  });
  return true;
}

module.exports = { devToolsAllowed, isDevToolsKey, lockDevTools };

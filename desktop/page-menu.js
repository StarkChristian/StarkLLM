// The menu of the right mouse button in the main window: spelling suggestions, cut, copy, paste, select all. Electron
// shows none by itself. In a field, or on selected text; nothing else, and no developer tools. Copying here is the
// user's own action, so it also works at the level "confidential" (docs/privacy-network.md).
// No Electron here: the menu class is passed in, for tests.
const { t } = require('./i18n');

const MOST_SUGGESTIONS = 5;

// params: what Electron says about the place that was clicked ('context-menu' of webContents)
// -> the entries, or [] for no menu
function pageMenuTemplate(params, { offline = false, replace = () => {} } = {}) {
  const can = params.editFlags || {};
  const copy = { role: 'copy', label: t('Copy'), enabled: Boolean(can.canCopy) };
  if (!params.isEditable) return String(params.selectionText || '').trim() ? [copy] : [];
  return [
    ...spelling(params, offline, replace),
    { role: 'cut', label: t('Cut'), enabled: Boolean(can.canCut) },
    copy,
    { role: 'paste', label: t('Paste'), enabled: Boolean(can.canPaste) },
    { type: 'separator' },
    { role: 'selectAll', label: t('Select all'), enabled: Boolean(can.canSelectAll) },
  ];
}

// Fully offline there is no spell check (main.js, applyOffline): no suggestions either, also not from a word that was
// marked before the switch.
function spelling({ misspelledWord, dictionarySuggestions }, offline, replace) {
  if (offline || !misspelledWord) return [];
  const words = (dictionarySuggestions || []).slice(0, MOST_SUGGESTIONS);
  return [
    // "&" marks a shortcut letter in a menu
    ...(words.length ? words.map((w) => ({ label: w.replace(/&/g, '&&'), click: () => replace(w) })) : [{ label: t('No suggestions'), enabled: false }]),
    { type: 'separator' },
  ];
}

function attachPageMenu(win, { Menu, isOffline }) {
  win.webContents.on('context-menu', (_event, params) => {
    const entries = pageMenuTemplate(params, { offline: isOffline(), replace: (w) => win.webContents.replaceMisspelling(w) });
    if (entries.length) Menu.buildFromTemplate(entries).popup({ window: win });
  });
}

module.exports = { pageMenuTemplate, attachPageMenu };

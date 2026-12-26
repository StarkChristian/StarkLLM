// The keys of a shortcut as they are named on this computer's keyboard: on a Mac the command key, elsewhere Ctrl.
// The app accepts both (App.jsx: ctrlKey or metaKey); only what is written differs.
export const isMac = (nav = globalThis.navigator) => /^mac/i.test((nav && (nav.userAgentData?.platform || nav.platform)) || '');
const COMMAND = '\u2318';

// one key of a shortcut: keyName('Ctrl')
export const keyName = (key, mac = isMac()) => (mac && key === 'Ctrl' ? COMMAND : key);

// a translated text that names a shortcut: "Global Search (Ctrl+K)", "(Strg+K)"
export const shortcutText = (text, mac = isMac()) => (mac ? text.replace(/(Ctrl|Strg)\+/g, COMMAND) : text);

// Ctrl+Shift+Space, on a Mac the command key: opens Talk mode (components/InputBar.jsx); a held key does not repeat it.
// e.code is the key's place, so it also works where the space bar types another character.
export const isTalkKey = (e) => Boolean((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && !e.repeat
  && (e.code === 'Space' || e.key === ' '));

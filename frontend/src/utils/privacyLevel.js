// The privacy switch of the top bar: three levels, each one more private than the one before. It is the "fully
// offline" switch with one more step (desktop/privacy-level.js, backend/app/core/netguard.py), not a second mechanism:
//   connected     the internet features the user turned on are allowed
//   offline       fully offline: nothing but this PC can be reached
//   confidential  offline, and StarkLLM also runs no task in a project folder and writes nothing to the clipboard
// Going to a more private level asks nothing; going to a less private one asks first.

export const LEVELS = ['connected', 'offline', 'confidential'];

export const isLevel = (level) => LEVELS.includes(level);
export const rank = (level) => Math.max(0, LEVELS.indexOf(level));
export const isLoosening = (from, to) => rank(to) < rank(from);
export const morePrivate = (a, b) => (rank(a) >= rank(b) ? a : b);

// What works at each level (true) and what is switched off (false): the table of Settings > Privacy and permissions.
// The names of the rows are in PrivacyPanel.jsx (blockLabel).
export const BLOCKS = [
  { id: 'on_this_pc', connected: true, offline: true, confidential: true },
  { id: 'web_search_import', connected: true, offline: false, confidential: false },
  { id: 'web_tasks', connected: true, offline: false, confidential: false },
  { id: 'updates_downloads', connected: true, offline: false, confidential: false },
  { id: 'online_ai', connected: true, offline: false, confidential: false },
  { id: 'mail_prices', connected: true, offline: false, confidential: false },
  { id: 'phone', connected: true, offline: false, confidential: false },
  { id: 'tool_servers', connected: true, offline: false, confidential: false },
  { id: 'folder_tasks', connected: true, offline: true, confidential: false },
  { id: 'clipboard', connected: true, offline: true, confidential: false },
];

// Confidential: the app's own copy buttons write nothing to the clipboard (the desktop app refuses the permission as
// well; this tells the user why). Returns the function that puts the clipboard back.
export function installClipboardGuard(clipboard, notify) {
  if (!clipboard || typeof clipboard.writeText !== 'function') return () => {};
  const guarded = async () => {
    notify();
    throw new Error('confidential: nothing is copied to the clipboard');
  };
  const names = ['writeText', 'write'].filter((n) => typeof clipboard[n] === 'function');
  const had = names.map((n) => Object.prototype.hasOwnProperty.call(clipboard, n) && clipboard[n]);
  names.forEach((n) => { clipboard[n] = guarded; });
  return () => names.forEach((n, i) => {
    if (clipboard[n] !== guarded) return;
    if (had[i]) clipboard[n] = had[i]; else delete clipboard[n];
  });
}

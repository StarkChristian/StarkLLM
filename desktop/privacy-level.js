// The privacy switch of the top bar: three levels, each one more private than the one before.
//
//   connected     the internet features the user turned on are allowed (web search, web tasks, updates, downloads,
//                 the phone link)
//   offline       the "fully offline" switch of netguard.js: nothing but this PC can be reached
//   confidential  offline, and also: no task in a project folder (terminal), and the app's page may not write to the
//                 clipboard (Windows can carry the clipboard to other devices)
//
// It is the same switch as "fully offline" (one state in privacy.json, one guard), not a second mechanism: offline is
// "the level is not connected". Going to a more private level asks nothing; going to a less private one asks first.
// No Electron here: dialog and translator are passed in, for tests.
const { LEVELS } = require('./netguard');

const rank = (level) => Math.max(0, LEVELS.indexOf(level));
const isLevel = (level) => LEVELS.includes(level);
const isLoosening = (from, to) => rank(to) < rank(from);
const morePrivate = (a, b) => (rank(a) >= rank(b) ? a : b);

// Permissions of the app's own page that a level takes away (window-security.js decides the rest).
function permissionBlocked(permission, level) {
  return level === 'confidential' && String(permission).startsWith('clipboard');
}

// The question before the app becomes less private from the tray menu (the page asks its own, in the page).
// -> true when the user said yes. Closing the dialog means no.
async function confirmLoosening({ dialog, parent, t = (s) => s }) {
  const { response } = await dialog.showMessageBox(parent || undefined, {
    type: 'question',
    title: 'StarkLLM',
    message: t('Make StarkLLM less private?'),
    detail: t('StarkLLM may then use the internet again for the features you turned on: web search, web tasks, updates, model downloads and the phone link.'),
    buttons: [t('Stay private'), t('Allow connections')],
    defaultId: 0,
    cancelId: 0
  });
  return response === 1;
}

module.exports = { LEVELS, rank, isLevel, isLoosening, morePrivate, permissionBlocked, confirmLoosening };

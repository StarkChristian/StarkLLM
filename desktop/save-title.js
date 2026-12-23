// The window that asks where a file is saved: a file the page makes itself (the calendar file, a backup, a list)
// reaches the main window as a download of an address like "blob:http://localhost:5173/3f9c...", and that address was
// the title of the window. It now has the normal title of the app, and the name the page gave the file in the folder
// for downloads. Only downloads of the main window (the app's own page) are touched: the windows of web tasks have
// their own rules (webtask.js) and no permission is given or taken away here.
const path = require('path');

// a file name without characters Windows does not allow
function fileName(name) {
  const base = [...String(name || '')].filter((c) => c.charCodeAt(0) >= 32).join('').replace(/[<>:"/\\|?*]/g, '').replace(/\s+/g, ' ').trim().slice(0, 120);
  return base.replace(/[. ]+$/, '') || 'StarkLLM';
}

function dialogOptions(item, { t, downloadsDir }) {
  return { title: t('Save'), defaultPath: path.join(downloadsDir(), fileName(item.getFilename())) };
}

function attach(ses, { t, downloadsDir, isAppContents }) {
  ses.on('will-download', (event, item, contents) => {
    if (isAppContents(contents)) item.setSaveDialogOptions(dialogOptions(item, { t, downloadsDir }));
  });
}

module.exports = { attach, dialogOptions, fileName };

// "Your answer is ready": a notice of Windows (or macOS) when an answer that took long is finished while the main
// window is not in front. The page says only which chat it was (utils/answerReady.js decides what took long and whether
// the user wants it); the text is made here and never contains the question, the answer or a name, because notices are
// kept in the notification centre and can stand on the lock screen. A click brings the window back and opens the chat.
// No Electron here: its parts are passed in, for tests.
const { t } = require('./i18n');

const APP_ID = 'com.starkllm.desktop'; // build.appId in package.json: the name of the Start menu entry

function createAnswerNotice({ Notification, getWindow, openWindow, log = () => {} }) {
  const shown = new Map(); // chat -> its notice; kept, or a click on it would be lost when memory is cleaned up
  const usable = (win) => Boolean(win && !win.isDestroyed());
  return {
    // -> true when a notice was shown
    ready(place) {
      const workspaceId = Number(place && place.workspaceId);
      const chatId = Number(place && place.chatId);
      if (!Number.isSafeInteger(workspaceId) || !Number.isSafeInteger(chatId) || workspaceId < 1 || chatId < 1) return false;
      const win = getWindow();
      if ((usable(win) && win.isFocused()) || !Notification.isSupported()) return false;
      try {
        if (shown.has(chatId)) shown.get(chatId).close();
        const notice = new Notification({ title: t('Your answer is ready'), body: t('Click here to open the chat.') });
        const gone = () => { if (shown.get(chatId) === notice) shown.delete(chatId); };
        notice.on('click', () => {
          gone();
          openWindow();
          const now = getWindow();
          if (usable(now)) now.webContents.send('answer:open', { workspaceId, chatId });
        });
        shown.set(chatId, notice);
        notice.show();
        return true;
      } catch (e) {
        log(`notice of an answer: ${e.message}`); // a missing notice must not matter
        return false;
      }
    },
  };
}

function register(ipcMain, { app, fromApp, platform = process.platform, ...parts }) {
  // Windows shows notices only for an app it knows from the Start menu
  if (platform === 'win32') app.setAppUserModelId(APP_ID);
  const notice = createAnswerNotice(parts);
  ipcMain.on('answer:ready', (event, place) => { if (fromApp(event)) notice.ready(place); });
}

module.exports = { APP_ID, createAnswerNotice, register };

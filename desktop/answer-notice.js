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
    // The user said yes in the app (frontend/src/utils/answerReady.js). macOS asks for permission at the first notice and
    // does not show that one: this is the notice that may be lost.
    allow() {
      if (!Notification.isSupported()) return false;
      try {
        shown.set(0, new Notification({ title: t('StarkLLM tells you here') }));
        shown.get(0).show();
        return true;
      } catch (e) {
        log(`first notice: ${e.message}`);
        return false;
      }
    },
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
    // The morning brief is ready (docs/design/safe-agent.md section 8). One fixed text with no kind, day, sender,
    // amount or count, as the owner decided for every notice that can stand on a lock screen; the page cannot pass
    // any text. A click brings the window back, where the card is.
    brief() {
      const win = getWindow();
      if ((usable(win) && win.isFocused()) || !Notification.isSupported()) return false;
      try {
        if (shown.has('brief')) shown.get('brief').close();
        const notice = new Notification({ title: t('Your morning brief is ready.') });
        notice.on('click', () => { if (shown.get('brief') === notice) shown.delete('brief'); openWindow(); });
        shown.set('brief', notice);
        notice.show();
        return true;
      } catch (e) {
        log(`notice of the morning brief: ${e.message}`);
        return false;
      }
    },
  };
}

function register(ipcMain, { app, fromApp, platform = process.platform, ...parts }) {
  // Windows shows notices only for an app it knows from the Start menu
  if (platform === 'win32') app.setAppUserModelId(APP_ID);
  const notice = createAnswerNotice(parts);
  ipcMain.on('answer:allow', (event) => { if (fromApp(event)) notice.allow(); });
  ipcMain.on('answer:ready', (event, place) => { if (fromApp(event)) notice.ready(place); });
  ipcMain.on('brief:ready', (event) => { if (fromApp(event)) notice.brief(); }); // no argument: the text is fixed
}

module.exports = { APP_ID, createAnswerNotice, register };

'use strict';
// What the page tells the desktop app about its language and calendar (Settings > Look and language), for the dialogs,
// the tray menu and the browser window.
// Only a choice is saved (chosen: the page has the user's choice in its storage); a language the page found from
// Windows changes the dialogs but is not kept, so it can never later stand in for a choice (desktop:saved-language).
// ipcMain: Electron's; i18n: ./i18n; userData(): the folder of the settings; fromAppPage(event): only the app's own
// page may tell; ownPage(event): the same for a question with an answer; changed(what): 'language' or 'calendar'.
function register({ ipcMain, i18n, userData, fromAppPage, ownPage, changed }) {
  ipcMain.on('desktop:set-language', (event, code, chosen) => {
    if (!fromAppPage(event) || !i18n.supported(code)) return;
    if (chosen === true && i18n.savedChoice(userData()) !== i18n.supported(code)) i18n.save(userData(), code);
    if (i18n.supported(code) === i18n.language()) return;
    i18n.setLanguage(code);
    changed('language');
  });
  // ... and which calendar for dates: the history of the browser window
  ipcMain.on('desktop:set-calendar', (event, calendar) => {
    if (fromAppPage(event) && i18n.setCalendar(calendar)) changed('calendar');
  });
  // the language the user chose, for the page when its own storage lost it (preload.js)
  ipcMain.on('desktop:saved-language', (event) => {
    event.returnValue = ownPage(event) ? i18n.savedChoice(userData()) : null;
  });
}

module.exports = { register };

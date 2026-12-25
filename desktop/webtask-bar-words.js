// The words of the browser window's bar and start page, in the language of the interface (webtask.js sends them along)
const { t } = require('./i18n');

function words() {
  return {
    back: t('Back'), forward: t('Forward'), reload: t('Reload'), stop: t('Stop loading'), home: t('Start page'),
    placeholder: t('Search or enter a web address'), working: t('StarkLLM is working here'), paused: t('You have taken over'),
    newTab: t('New tab'), closeTab: t('Close tab'), taskTab: t('Web task'),
    addFavourite: t('Add to favourites'), removeFavourite: t('Remove from favourites'),
    favourites: t('Favourites'), history: t('History'), downloads: t('Downloads'), menu: t('Menu'),
    external: t('Open in your browser'), zoomReset: t('Reset zoom'), zoomIn: t('Zoom in'), zoomOut: t('Zoom out'),
    find: t('Find in page'), findNext: t('Next'), findPrev: t('Previous'), findOf: t('{n} of {total}'), noMatches: t('No matches'),
    close: t('Close'), showBar: t('Show the favourites bar'), hideBar: t('Hide the favourites bar'),
    manageFavourites: t('Manage favourites'), noFavourites: t('No favourites yet. The star in the address bar adds the page you see.'),
    name: t('Name'), address: t('Address'), save: t('Save'), cancel: t('Cancel'), remove: t('Remove'), edit: t('Edit'),
    searchHistory: t('Search the history'), clearHistory: t('Clear history'), clearHistoryAsk: t('Clear the whole history of this browser window? Favourites stay.'),
    noHistory: t('No pages in the history.'), today: t('Today'), yesterday: t('Yesterday'),
    noDownloads: t('No downloads. Files are only downloaded when you start a download and choose the place.'),
    showInFolder: t('Show in folder'), clearList: t('Clear the list'), downloading: t('Downloading'), done: t('Done'),
    cancelled: t('Cancelled'), failed: t('Failed'), privateNote: t('Kept on this computer only, for your StarkLLM account, encrypted.'),
    notKept: t('Windows encryption is not available: these lists are kept until StarkLLM closes.'),
    invalidAddress: t('Only web addresses (http or https) can be saved.'),
    aiWorking: t('Lucy is working in this window'), aiWorkingHint: t('Please do not click or type here. If you want to do something yourself, choose “Take over”.'),
    aiNudge: t('Do you want to take over?'), aiNudgeHint: t('Lucy is still working. Your click or key did not reach the page.'),
    yourTurn: t('Your turn'), pausedHint: t('Lucy is waiting. Hand the window back when you are done.'), questionHint: t('Lucy needs you. What to do is written in the chat.'),
    takeOver: t('Take over'), stopTask: t('Stop'), handBack: t('Hand back to StarkLLM'), toChat: t('Go to the chat'),
    showSteps: t('Show the last steps'), hideSteps: t('Hide the last steps'), lastSteps: t('The last steps'), noSteps: t('No step yet'), runningFor: t('Time since the start'),
    openTabs: t('Open tabs'), byLucy: t('Opened by Lucy'),
    // the start page (webtask-start.js)
    morning: t('Good morning'), day: t('Good afternoon'), evening: t('Good evening'), looking: t('What are you looking for today?'),
    searchNote: t('Enter searches with DuckDuckGo. Nothing is sent while you type.'), often: t('Often used'), recent: t('Pick up where you left off'),
    startNote: t('This page is on your computer and loads nothing from the internet.'), startLists: t('Show often used sites and the last pages'),
    hideSite: t('Do not show {site} here'), forgetPage: t('Remove from the history'), offline: t('StarkLLM is fully offline: web pages are not opened.'),
  };
}

module.exports = { words };

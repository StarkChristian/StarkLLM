// First start: ask once whether StarkLLM should be fully offline (roadmap phase 3). The default is online: the first
// start needs the internet once, to download the engine and an AI model. The choice can be changed at any time with the
// privacy switch of the top bar, in Settings > Privacy and permissions and in the tray menu. Going offline here is the
// "offline" level of the switch (privacy-level.js). No Electron here: dialog and guard are passed in, for tests.
// The texts are in locales/*.json like every other text of the desktop app, so the question is in every interface
// language (i18n.js).
const { t } = require('./i18n');

const question = () => ({
  title: 'StarkLLM',
  message: t('Should StarkLLM be fully offline?'),
  detail: [
    t('Fully offline: StarkLLM refuses new connections to the internet and to other devices. No update check, no downloads, no web search, no online AI providers, no phone; only the AI engine on this computer is used. Other programs and the operating system are not controlled by this switch.'),
    t('The first start needs the internet once to download the engine and an AI model. Stay online for now and switch to fully offline afterwards, unless the engine and a model are already on this computer.'),
    t('You can change this at any time in Settings > Privacy and permissions. Everything StarkLLM connects to is listed there.')
  ].join('\n\n'),
  online: t('Stay online (recommended for the first start)'),
  offline: t('Go fully offline')
});

// The question is in the language of the interface (i18n.js: the user's choice, else the system's, else English).
// Returns true when the user was asked now, false when they had been asked before. Closing the dialog means "online".
// STARKLLM_ASK_OFFLINE=0 skips the question (administrators, tests and the smoke test of the installer, where nobody
// is there to answer): StarkLLM then stays online, as before, and asks at the next start without the variable.
async function askOfflineChoice({ dialog, guard, parent, log = () => {}, env = process.env }) {
  if (guard.hasAsked() || env.STARKLLM_ASK_OFFLINE === '0') return false;
  const q = question();
  const { response } = await dialog.showMessageBox(parent, {
    type: 'question',
    title: q.title,
    message: q.message,
    detail: q.detail,
    buttons: [q.online, q.offline],
    defaultId: 0,
    cancelId: 0
  });
  guard.setOffline(response === 1);
  guard.markAsked();
  log(`first start: the user chose ${response === 1 ? 'fully offline' : 'to stay online'}`);
  return true;
}

module.exports = { askOfflineChoice, question };

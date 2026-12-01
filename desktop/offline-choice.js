// First start: ask once whether StarkLLM should be fully offline (roadmap phase 3). The default is online: the first
// start needs the internet once, to download the engine and an AI model. The choice can be changed at any time in
// Settings > Privacy & network and in the tray menu. No Electron here: dialog and guard are passed in, for tests.
// The texts are in locales/*.json like every other text of the app, so the question is in every interface language.
const { t } = require('./i18n');

const question = () => ({
  title: 'StarkLLM',
  message: t('Should StarkLLM be fully offline?'),
  detail: [
    t('Fully offline: StarkLLM refuses new connections to the internet and to other devices. No update check, no downloads, no web search, no online AI providers, no phone; only the AI engine on this PC is used. Other programs and the operating system are not controlled by this switch.'),
    t('The first start needs the internet once to download the engine and an AI model. Stay online for now and switch to fully offline afterwards, unless the engine and a model are already on this PC.'),
    t('You can change this at any time in Settings > Privacy & network. Everything StarkLLM connects to is listed there.')
  ].join('\n\n'),
  online: t('Stay online (recommended for the first start)'),
  offline: t('Go fully offline')
});

// The question is in the language of the interface (i18n.js).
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

// Opening asks (closing never does): from the tray one wrong click must not connect again. Escape and closing the
// window keep it closed. -> true when the user wants to connect.
async function askBeforeOpening({ dialog, parent = null }) {
  const options = {
    type: 'question',
    title: 'StarkLLM',
    message: t('Connect StarkLLM again?'),
    detail: t('Update checks, downloads, web search, online AI and the phone become possible again, as far as you turned them on.'),
    buttons: [t('Keep closed'), t('Connect')],
    defaultId: 0,
    cancelId: 0
  };
  const { response } = await (parent ? dialog.showMessageBox(parent, options) : dialog.showMessageBox(options));
  return response === 1;
}

module.exports = { askOfflineChoice, askBeforeOpening, question };

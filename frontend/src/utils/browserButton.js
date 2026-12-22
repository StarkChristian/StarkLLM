// What the button "Open the browser" of the sidebar shows (components/BrowserButton.jsx):
//   'none'       no browser window here: not the desktop app, or web tasks are off on this system (macOS)
//   'offline'    StarkLLM is fully offline: the button stays and says why
//   'needs-you'  a web task waits for an answer of the user (a terminal task has no browser window)
//   'ready'
export function browserButtonState({ bridge, offline = false, task = null }) {
  if (!bridge || typeof bridge.openBrowser !== 'function') return 'none';
  if (offline) return 'offline';
  return task && task.waiting && !task.terminal ? 'needs-you' : 'ready';
}

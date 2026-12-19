// "Show the terminal in the + menu" (Settings › Privacy and permissions, chat page F, issue #575). Off by default: the
// terminal changes files on this PC, so it appears in the message box only after the user turned it on. Off also
// turns a terminal that is on in the chat off (App.jsx).
export const TERMINAL_SETTING_KEY = 'starkllm_terminal_enabled';

const store = (storage) => {
  if (storage) return storage;
  try { return globalThis.localStorage || null; } catch { return null; }
};

export function terminalEnabled(storage) {
  try { return store(storage)?.getItem(TERMINAL_SETTING_KEY) === '1'; } catch { return false; }
}

export function setTerminalEnabled(on, storage) {
  try {
    const s = store(storage);
    if (!s) return;
    if (on) s.setItem(TERMINAL_SETTING_KEY, '1'); else s.removeItem(TERMINAL_SETTING_KEY);
  } catch { /* private window: the setting lasts until the page is closed */ }
}

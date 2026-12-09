// The privacy switch and the two internet toggles above the chat box (web search, web task): in Offline and
// Confidential they are shown off, with the reason in the tooltip and in aria-description. What the user switched on is
// kept (App.jsx), so it is back when the switch returns to Connected. `t` is the translation function.
export function webToggle(level, kind, t) {
  if (level !== 'offline' && level !== 'confidential') return { disabled: false, reason: '' };
  const conf = level === 'confidential';
  const reason = kind === 'task'
    ? (conf ? t('Web tasks are off in Confidential mode. Switch to Connected to use them again.')
      : t('Web tasks are off in Offline mode. Switch to Connected to use them again.'))
    : (conf ? t('Web search is off in Confidential mode. Switch to Connected to use it again.')
      : t('Web search is off in Offline mode. Switch to Connected to use it again.'));
  return { disabled: true, reason };
}

// The terminal (project folder) chip: off in Confidential only, like the desktop app, which refuses every task there
// (desktop/webtask.js, webtask:start). Fully offline the terminal still works in its folder, without the browser.
export function terminalToggle(level, t) {
  if (level !== 'confidential') return { disabled: false, reason: '' };
  return { disabled: true, reason: t('The terminal is off in Confidential mode. Switch to Connected or Offline to use it again.') };
}

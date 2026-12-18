// The modes of the message box (chat page F, issue #575): each mode that is on shows as one coloured chip inside the
// box, above the text, with a × that turns it off (components/ModeChips.jsx). Web task blue, compare violet, terminal
// amber. The compare chip is shown while the second model is being picked, too, so the picker has a way off.
export function activeModeChips({ useWebTask = false, compareModel = '', comparePicking = false, useTerminal = false, terminalFolder = null } = {}) {
  const chips = [];
  if (useWebTask) chips.push({ id: 'webtask', tone: 'web' });
  if (compareModel) chips.push({ id: 'compare', tone: 'compare', model: compareModel });
  else if (comparePicking) chips.push({ id: 'compare', tone: 'compare', picking: true });
  if (useTerminal && terminalFolder) chips.push({ id: 'terminal', tone: 'terminal', folder: terminalFolder.name || terminalFolder.folder || '' });
  return chips;
}

// Is a mode of the "+" menu on? (its check mark and aria-checked)
export function modeIsOn(id, state = {}) {
  return activeModeChips(state).some((c) => c.id === id);
}

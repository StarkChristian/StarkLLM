// The "+" button of the message box: one button for everything that adds something to the question (a file, an
// image, a saved prompt) and for the modes (web task, compare models, terminal; chat page F, issue #575). Its menu
// opens on hover (with a short delay, so it does not flicker when the pointer only passes by), on click or tap, and
// from the keyboard (components/AddMenu.jsx).

// pointer over the button or the menu: open after this long; pointer gone: close after this long (ms)
export const ADD_MENU_OPEN_DELAY = 120;
export const ADD_MENU_CLOSE_DELAY = 280;

// a key on the "+" button: which menu item gets the focus ('first' / 'last'), or null when the key is not ours
export function menuButtonKey(key) {
  if (key === 'Enter' || key === ' ' || key === 'Spacebar' || key === 'ArrowDown') return 'first';
  if (key === 'ArrowUp') return 'last';
  return null;
}

// the items of the menu, in this order (the image item only where questions about images are possible); then, after
// the heading "Modes" ('|'), the ways of working that change what Send does: web task and terminal only with the
// desktop bridge (not on the Mac yet), the terminal only when it is turned on in Settings (utils/terminalSetting.js)
export function addMenuItems({ docs = false, image = false, templates = true, webTask = false, compare = false, terminal = false } = {}) {
  const items = ['file'];
  if (docs) items.push('docs'); // "From my documents": a letter already in the workspace (components/DocPicker.jsx)
  if (image) items.push('image');
  if (templates) items.push('template');
  const modes = [webTask && 'webtask', compare && 'compare', terminal && 'terminal'].filter(Boolean);
  return modes.length ? [...items, '|', ...modes] : items;
}

// a click (or tap) on the "+" button: a menu the pointer opened by hovering stays open (the click pins it),
// otherwise the click opens or closes it
export function clickResult(open, openedBy) {
  if (open && openedBy === 'hover') return { open: true, openedBy: 'click' };
  return open ? { open: false, openedBy: null } : { open: true, openedBy: 'click' };
}

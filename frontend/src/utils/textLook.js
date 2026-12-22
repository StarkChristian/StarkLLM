// The size and the font of the text (Settings > Look). The size is a percent of the normal 16 px; every size in the
// styles is in rem, so the whole app grows with it. Ctrl/Cmd + Plus, Minus and 0 change it like in a browser, but
// through this setting, so it stays after a restart. main.jsx applies both before the first render.
//
// The font applies to Latin letters. Persian, Arabic, Chinese and Japanese keep their own script font: every stack
// ends in var(--font-script) (index.css), and the bundled fonts cover Latin only (fonts.css, unicode-range).
export const SIZE_KEY = 'ui_font_size';
export const FONT_KEY = 'ui_font';
export const SIZES = [85, 90, 100, 110, 125, 150, 175, 200];
export const DEFAULT_SIZE = 100;
const BASE_PX = 16;
// the three sizes before 2.9 (14, 16 and 18 px)
const OLD_SIZES = { small: 90, medium: 100, large: 110 };

// id: the CSS font stack; null keeps the font of the theme: Inter (bundled, fonts.css), the mono theme its typewriter letters
export const FONTS = {
  standard: null,
  system: "system-ui, -apple-system, 'Segoe UI', var(--font-script), sans-serif",
  readable: "'Atkinson Hyperlegible Next', var(--font-script), system-ui, sans-serif",
  book: "'Literata', Georgia, 'Times New Roman', var(--font-script), serif",
  dyslexic: "'OpenDyslexic', var(--font-script), system-ui, sans-serif",
};
export const DEFAULT_FONT = 'standard';

function read(storage, key) {
  try { return storage ? storage.getItem(key) : null; } catch { return null; }
}

// the nearest of SIZES; a word of the old setting becomes its size
export function sizeOf(value) {
  if (Object.hasOwn(OLD_SIZES, value)) return OLD_SIZES[value];
  const n = Number(value);
  if (value === null || value === '' || !Number.isFinite(n)) return DEFAULT_SIZE;
  return SIZES.reduce((best, s) => (Math.abs(s - n) < Math.abs(best - n) ? s : best), DEFAULT_SIZE);
}

export function savedTextLook(storage) {
  const font = read(storage, FONT_KEY);
  return { size: sizeOf(read(storage, SIZE_KEY)), font: Object.hasOwn(FONTS, font) ? font : DEFAULT_FONT };
}

// dir 1: one step bigger, -1: one smaller, 0: back to normal
export function stepSize(size, dir) {
  if (!dir) return DEFAULT_SIZE;
  const i = SIZES.indexOf(sizeOf(size));
  return SIZES[Math.min(SIZES.length - 1, Math.max(0, i + (dir > 0 ? 1 : -1)))];
}

export function applyTextLook(root, { size, font } = {}) {
  const look = { size: sizeOf(size), font: Object.hasOwn(FONTS, font) ? font : DEFAULT_FONT };
  if (root && root.style) {
    root.style.fontSize = `${(BASE_PX * look.size) / 100}px`;
    if (FONTS[look.font]) root.style.setProperty('--font-main', FONTS[look.font]);
    else root.style.removeProperty('--font-main');
    if (root.setAttribute) root.setAttribute('data-text-size', String(look.size));
  }
  return look;
}

const listeners = new Set();
// a component that shows the setting hears when a key changed it
export function onTextLook(fn) { listeners.add(fn); return () => listeners.delete(fn); }

export function setTextLook(storage, root, change) {
  const look = applyTextLook(root, { ...savedTextLook(storage), ...change });
  try {
    storage.setItem(SIZE_KEY, String(look.size));
    storage.setItem(FONT_KEY, look.font);
  } catch { /* private mode: the choice holds until the window closes */ }
  listeners.forEach((fn) => fn(look));
  return look;
}

// the direction of a key press: Ctrl/Cmd with + (or =), - and 0, also on the number pad; null for any other key
export function sizeKey(e) {
  if (!e || !(e.ctrlKey || e.metaKey) || e.altKey) return null;
  const { key, code } = e;
  if (key === '+' || key === '=' || code === 'NumpadAdd') return 1;
  if (key === '-' || key === '_' || code === 'NumpadSubtract') return -1;
  if (key === '0' || code === 'Numpad0' || code === 'Digit0') return 0;
  return null;
}

// Ctrl/Cmd + Plus, Minus, 0 in the whole window. In the desktop app the main process catches these keys before
// Electron's own zoom can act (desktop/text-size.js) and sends the step; in a browser the page hears the keys itself.
export function installTextSizeKeys(win = globalThis.window, storage = globalThis.localStorage, root = globalThis.document?.documentElement) {
  if (!win || !win.addEventListener) return () => {};
  const step = (dir) => setTextLook(storage, root, { size: stepSize(savedTextLook(storage).size, dir) });
  const onKey = (e) => {
    const dir = sizeKey(e);
    if (dir === null) return;
    e.preventDefault();
    step(dir);
  };
  win.addEventListener('keydown', onKey);
  const desktop = win.starkllmDesktop && win.starkllmDesktop.textSize;
  const stopDesktop = desktop && desktop.onStep ? desktop.onStep((dir) => { if ([1, -1, 0].includes(dir)) step(dir); }) : null;
  return () => { win.removeEventListener('keydown', onKey); if (typeof stopDesktop === 'function') stopDesktop(); };
}

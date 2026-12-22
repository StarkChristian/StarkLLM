// The browser window of the desktop app (desktop/webtask-titlebar.js) wears the theme chosen here: its few colours go
// to the app at the start and whenever the theme changes. Websites keep their own look; they only hear "light" or "dark".

/** name in the window: the colour of the theme, and the one that lies under it where it is see-through */
export const WINDOW_COLOURS = {
  bg: ['--bg-card', '--bg-primary'], tile: ['--bg-tertiary', '--bg-primary'], field: ['--bg-primary', '--bg-primary'],
  ink: ['--text-primary', '--bg-card'], muted: ['--text-secondary', '--bg-card'], line: ['--border-color', '--bg-card'], accent: ['--text-accent', '--bg-card'],
};

const hex = (rgb) => `#${[...rgb].slice(0, 3).map((n) => n.toString(16).padStart(2, '0')).join('')}`;

/** The colours as the eye sees them, '#rrggbb'. */
export function readColours(root = document.documentElement) {
  const probe = document.createElement('i');
  probe.hidden = true;
  document.body.append(probe);
  const pen = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const computed = (name) => { probe.style.color = `var(${name})`; return getComputedStyle(probe).color; };
  const out = { scheme: root.getAttribute('data-scheme') === 'light' ? 'light' : 'dark' };
  for (const [key, [over, under]] of Object.entries(WINDOW_COLOURS)) {
    for (const name of ['--bg-primary', under, over]) { pen.fillStyle = computed(name); pen.fillRect(0, 0, 1, 1); }
    out[key] = hex(pen.getImageData(0, 0, 1, 1).data);
  }
  probe.remove();
  // the row of the tabs stands back behind the open tab
  out.strip = out.scheme === 'light' ? out.tile : out.field;
  return out;
}

/** Called once at the start (main.jsx). bridge: desktop/preload.js, only in the desktop app. */
export function followTheme(bridge = window.starkllmDesktop && window.starkllmDesktop.webTask) {
  if (!bridge || !bridge.available || !bridge.theme) return;
  const tell = () => Promise.resolve(bridge.theme(readColours())).catch(() => {});
  tell();
  new MutationObserver(tell).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
}

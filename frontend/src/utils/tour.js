// The guided tour (2.8.1): eight short steps right after the first-start system check (OnboardingWizard.jsx).
// No network, no cookies: only the browser's local storage, wrapped so a blocked storage never breaks a page.
//
//   pending  set when the first-start check completes; the tour opens at the next start of the main window until
//            it is finished or "Don't show again" is chosen. "Skip" closes it for now (it comes back next start).
//   off      "Don't show again": it never opens by itself again. Help > "Start the tour again" always works.
//
// A step points at an element with data-tour="<target>". When that element is not on the page (another page is
// open, a narrow window, the browser without the desktop app), the step is shown in the middle without a spotlight.
export const PENDING_KEY = 'starkllm_tour_pending';
export const OFF_KEY = 'starkllm_tour_off';
// "Skip" in this run of the app: a reload of the page (a new language, a new calendar) is not a new start, and neither
// is closing the window and opening it again from the Dock or the tray (on a Mac the app keeps running). So a skipped
// tour stays closed until StarkLLM is quit and opened again (runStorage)
export const SKIPPED_KEY = 'starkllm_tour_skipped';

export const TOUR_STEPS = [
  { id: 'chat', target: 'chat', help: 'chat' },
  { id: 'documents', target: 'add-documents', help: 'documents#add' },
  { id: 'workspaces', target: 'workspaces', help: 'workspaces' },
  { id: 'privacy', target: 'privacy-switch', help: 'privacy#levels' },
  { id: 'inbox', target: 'inbox', help: 'inbox-deadlines' },
  { id: 'web-tasks', target: 'web-tasks', help: 'web-tasks' },
  { id: 'phone', target: 'settings', help: 'phone' },
  { id: 'settings', target: 'theme', help: 'appearance#themes' },
];

const storageOf = () => {
  try { return globalThis.localStorage; } catch { return null; }
};
const sessionOf = () => {
  try { return globalThis.sessionStorage; } catch { return null; }
};
// the id of this run of the desktop app (desktop/preload.js): the same in every window until StarkLLM is quit
const runOf = () => {
  try { return String(globalThis.starkllmDesktop?.runId || ''); } catch { return ''; }
};
/**
 * Where "Skip" is kept. In the desktop app: the local storage, holding the id of this run, so a new window (a new
 * session storage) of the same run still knows it and the next run does not. In a browser: the tab's session storage.
 */
export function runStorage(run = runOf(), local = storageOf()) {
  if (!run || !local) return sessionOf();
  return {
    getItem: (key) => { try { return local.getItem(key) === run ? '1' : null; } catch { return null; } },
    setItem: (key) => local.setItem(key, run),
    removeItem: (key) => local.removeItem(key),
  };
}
const read = (key, storage = storageOf()) => {
  try { return storage?.getItem(key) === '1'; } catch { return false; }
};
const write = (key, value, storage = storageOf()) => {
  try { if (value) storage?.setItem(key, '1'); else storage?.removeItem(key); } catch { /* blocked storage */ }
};

/** The first-start check is done: the tour is due. */
export const markTourPending = (storage) => write(PENDING_KEY, true, storage);
/** Whether the tour opens by itself now. */
export const tourDue = (storage, session = runStorage()) => read(PENDING_KEY, storage) && !read(OFF_KEY, storage) && !read(SKIPPED_KEY, session);
/** "Skip": closed for this run of the app, back at the next start. */
export const tourSkipped = (session = runStorage()) => write(SKIPPED_KEY, true, session);
/** Finished (the last step) or "Don't show again": it does not open by itself again. */
export function tourDone({ never = false } = {}, storage) {
  write(PENDING_KEY, false, storage);
  if (never) write(OFF_KEY, true, storage);
}

/** The next step index: forward (+1) or back (-1), kept within the steps. */
export const tourStep = (index, total, direction) => Math.min(total - 1, Math.max(0, index + direction));

/**
 * Where the card of a step goes, in viewport pixels: below the spotlit element when there is room, else above it,
 * else beside it; always inside the window. rect: the element's box or null (then the card is centred).
 */
export function cardPosition(rect, card, view, gap = 14) {
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const margin = 8;
  if (!rect) return { left: Math.max(margin, (view.width - card.width) / 2), top: Math.max(margin, (view.height - card.height) / 2), placement: 'center' };
  const left = clamp(rect.left + rect.width / 2 - card.width / 2, margin, view.width - card.width - margin);
  if (rect.bottom + gap + card.height <= view.height - margin) return { left, top: rect.bottom + gap, placement: 'below' };
  if (rect.top - gap - card.height >= margin) return { left, top: rect.top - gap - card.height, placement: 'above' };
  const top = clamp(rect.top + rect.height / 2 - card.height / 2, margin, view.height - card.height - margin);
  if (rect.right + gap + card.width <= view.width - margin) return { left: rect.right + gap, top, placement: 'side' };
  if (rect.left - gap - card.width >= margin) return { left: rect.left - gap - card.width, top, placement: 'side' };
  return { left: Math.max(margin, (view.width - card.width) / 2), top: Math.max(margin, (view.height - card.height) / 2), placement: 'center' };
}

// Lucy, the StarkLLM robot: what is remembered about her (hidden once, first-start guide done) and the steps of the
// guide. No network, no cookies: only the browser's local storage, wrapped so a blocked storage never breaks a page.
export const HIDDEN_KEY = 'starkllm_lucy_hidden';
export const GUIDE_KEY = 'starkllm_lucy_guide_done';
export const CHANGE_EVENT = 'starkllm-lucy';

const storageOf = () => {
  try { return globalThis.localStorage; } catch (_) { return null; }
};

function read(key, storage = storageOf()) {
  try { return storage?.getItem(key) === '1'; } catch (_) { return false; }
}

function write(key, value, storage = storageOf()) {
  try { storage?.setItem(key, value ? '1' : '0'); } catch (_) { /* storage may be blocked: she shows again next time */ }
}

export const isHidden = (storage) => read(HIDDEN_KEY, storage);
export const guideDone = (storage) => read(GUIDE_KEY, storage);

export function setHidden(hidden, storage) {
  write(HIDDEN_KEY, hidden, storage);
  try { globalThis.dispatchEvent?.(new Event(CHANGE_EVENT)); } catch (_) { /* not in a browser */ }
}

export function setGuideDone(done, storage) {
  write(GUIDE_KEY, done, storage);
  try { globalThis.dispatchEvent?.(new Event(CHANGE_EVENT)); } catch (_) { /* not in a browser */ }
}

/** The pose of a guide step, in order: she waves, points, then explains. */
export const GUIDE_POSES = ['wave', 'point', 'talk'];

/** Next or previous step, never outside 0..total-1. */
export function stepAfter(index, total, direction) {
  return Math.max(0, Math.min(total - 1, index + direction));
}

// Her welcome after the guided tour (2.8.1, owner's decision of 8 Dec 2026): on the first start the three-step guide is
// no longer shown next to the tour. When the tour ends for the first time (Done, Skip or "Don't show again"), Lucy
// says once that she is there and that "how do I ...?" is answered in the help (? or F1); dismissed, it never returns.
// An existing user who finished or hid her guide, or hid her, never gets it.
//   (none)      an existing user: nothing happens
//   after-tour  the first-start check passed: waiting for the end of the tour
//   ready       the tour ended: the welcome is shown on the Dashboard
//   done        dismissed: never again
export const WELCOME_KEY = 'starkllm_lucy_welcome';

function readText(key, storage = storageOf()) {
  try { return storage?.getItem(key) || ''; } catch (_) { return ''; }
}
function writeText(key, value, storage = storageOf()) {
  try { storage?.setItem(key, value); } catch (_) { /* blocked storage: no welcome rather than a broken page */ }
  try { globalThis.dispatchEvent?.(new Event(CHANGE_EVENT)); } catch (_) { /* not in a browser */ }
}

export const welcomeState = (storage) => readText(WELCOME_KEY, storage);

/** The first-start check passed: the old guide is skipped and the welcome waits for the end of the tour. */
export function startWelcome(storage) {
  if (guideDone(storage) || isHidden(storage) || welcomeState(storage)) return;
  setGuideDone(true, storage);
  writeText(WELCOME_KEY, 'after-tour', storage);
}

/** The tour was closed (any button): the welcome is due, once. */
export function tourEndedForLucy(storage) {
  if (welcomeState(storage) === 'after-tour') writeText(WELCOME_KEY, 'ready', storage);
}

/** Whether the welcome is shown now. */
export const welcomeDue = (storage) => welcomeState(storage) === 'ready' && !isHidden(storage);

/** Dismissed: never shown again. */
export const dismissWelcome = (storage) => writeText(WELCOME_KEY, 'done', storage);

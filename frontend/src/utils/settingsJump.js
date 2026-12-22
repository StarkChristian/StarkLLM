// Goes to one setting on an open settings page: finds its row, opens a closed part it stands in, scrolls to it, marks
// it for a moment and puts the keyboard there, so that a screen reader reads it as well.
import { fold } from './settingsSearch.js';

// Texts that name a setting, the more telling ones first.
const NAMES = ['h2, h3, h4, h5, legend, label, summary', 'button, strong, span, div, p'];

/** The element of a setting in a page: one marked with data-setting, else the one whose whole text is its name. */
export function findSetting(root, id, label) {
  const marked = root.querySelector(`[data-setting~="${id}"]`);
  if (marked) return marked;
  const want = fold(label);
  for (const selector of NAMES) {
    const hit = [...root.querySelectorAll(selector)].find((el) => fold(el.textContent) === want && ![...el.children].some((c) => fold(c.textContent) === want));
    if (hit) return hit;
  }
  return null;
}

function show(el) {
  for (const old of document.querySelectorAll('[data-found]')) old.removeAttribute('data-found');
  for (let d = el.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) d.open = true;
  const calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  el.scrollIntoView({ block: 'center', behavior: calm ? 'auto' : 'smooth' });
  const control = el.matches('button, summary') ? el : el.querySelector('button, input, select, textarea, summary');
  const target = control && !control.disabled ? control : el;
  if (target === el && !el.matches('button, summary') && !el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
  target.focus({ preventScroll: true });
  el.setAttribute('data-found', '');
  return setTimeout(() => el.removeAttribute('data-found'), 2600);
}

/** Shows a setting as soon as its page has it (some pages ask the engine first, so this waits up to wait ms).
 *  Returns a function that stops the waiting. */
export function jumpToSetting(getRoot, id, label, wait = 4000) {
  const until = Date.now() + wait;
  let timer = null;
  const tryIt = () => {
    const root = getRoot();
    const el = root && findSetting(root, id, label);
    if (el) show(el);
    else if (Date.now() < until) timer = setTimeout(tryIt, 80);
  };
  timer = setTimeout(tryIt, 0);
  return () => clearTimeout(timer);
}

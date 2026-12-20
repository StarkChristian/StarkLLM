// Scrolling the conversation, in one place: staying at the end while an answer grows, standing still while the user
// reads further up, and going to one message (find in the chat, the dots at its side).
// No imports: the tests run this file in Node with a made-up scroll box.

// so near the end counts as "at the end": the last line is on the screen
export const AT_END_PX = 40;

export const distanceToEnd = (box) => Math.max(0, box.scrollHeight - box.clientHeight - box.scrollTop);

// "Show animations" off in Windows, or reduced motion in the browser: jumps instead of gliding
export const lessMotion = (win = globalThis.window) => Boolean(win && win.matchMedia && win.matchMedia('(prefers-reduced-motion: reduce)').matches);

// Does the chat still follow the answer? lastTop: where the box stood when it was looked at before.
// Only the reader scrolls up (new text never does), so every step up stops the following at once, also the first few
// pixels of a slow wheel; when text went away and the end came up to the reader, the box is at its end and follows on.
export function followsAfterScroll(following, lastTop, box) {
  const rest = distanceToEnd(box);
  if (box.scrollTop < lastTop - 0.5) return rest <= 2;
  if (box.scrollTop > lastTop + 0.5) return following || rest <= AT_END_PX;
  return following;
}

export function scrollToEnd(box, { smooth = false } = {}) {
  box.scrollTo({ top: box.scrollHeight, behavior: smooth && !lessMotion() ? 'smooth' : 'instant' });
}

// The element of a message in the box, by its key (utils/chatTurn.js, messageKey), or null.
export function messageElement(box, key) {
  const anchor = [...box.querySelectorAll('[data-message-key]')].find((el) => el.getAttribute('data-message-key') === String(key));
  return anchor ? anchor.firstElementChild || anchor : null;
}

// Where the box has to stand so that this element is in view: its start a little below the top edge, or (center) in the
// middle. The browser keeps the value inside the box.
export function topFor(box, el, { center = false, margin = 16 } = {}) {
  const outer = box.getBoundingClientRect();
  const inner = el.getBoundingClientRect();
  const top = box.scrollTop + inner.top - outer.top;
  return Math.max(0, Math.round(center ? top - (box.clientHeight - inner.height) / 2 : top - margin));
}

// gliding through a whole long chat takes most of a second and shows nothing: further than this many views it jumps
const GLIDE_VIEWS = 3;

export function scrollToElement(box, el, { smooth = true, center = false } = {}) {
  const top = topFor(box, el, { center });
  const near = Math.abs(top - box.scrollTop) <= GLIDE_VIEWS * box.clientHeight;
  box.scrollTo({ top, behavior: smooth && near && !lessMotion() ? 'smooth' : 'instant' });
}

// Goes to one message; false when it is not in the box. In the chat use goTo() of hooks/useChatFollow.js, which also
// stops following the answer.
export function scrollToMessage(box, key, options) {
  const el = box && messageElement(box, key);
  if (!el) return false;
  scrollToElement(box, el, options);
  return true;
}

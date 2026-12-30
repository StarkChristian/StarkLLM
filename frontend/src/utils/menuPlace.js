// Where a small menu under a message opens ("Go back or start a new chat from here", "Save this answer"): upwards, as
// before, unless there is too little room between its button and the top of the box that scrolls the chat; then it
// opens downwards. Upwards at the first answer of a chat, it was cut off at the top of the chat and its items lay
// under the bar above it, where no click reached them.
const CLIPS = /auto|scroll|hidden|clip/;

/** True when a menu of `needed` pixels does not fit above `button` inside the nearest box that cuts off its content. */
export function opensDown(button, needed, styleOf = (e) => getComputedStyle(e)) {
  if (!button || typeof button.getBoundingClientRect !== 'function') return false;
  let top = 0;   // no such box: the window
  for (let up = button.parentElement; up; up = up.parentElement) {
    if (CLIPS.test(String(styleOf(up).overflowY || ''))) { top = up.getBoundingClientRect().top; break; }
  }
  return button.getBoundingClientRect().top - top < needed;
}

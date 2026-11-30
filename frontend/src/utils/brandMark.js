/** The light on the StarkLLM mark (BrandMark.jsx): when it comes, and when it stays off. */
const FROM_MS = 9000;
const TO_MS = 14000;

/** Milliseconds until the next light: now and then, not like a clock. */
export function nextShine(random = Math.random) {
  return Math.round(FROM_MS + random() * (TO_MS - FROM_MS));
}

/** False while the window is hidden or the user asked Windows for less motion. */
export function mayShine(doc, win) {
  if (doc.hidden) return false;
  return !win.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
}

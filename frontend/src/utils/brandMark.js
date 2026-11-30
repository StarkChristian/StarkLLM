/** The light on the StarkLLM mark (BrandMark.jsx): how often, and when it stays off. */
export const SHINE_EVERY_MS = 10000;

/** False while the window is hidden or the user asked Windows for less motion. */
export function mayShine(doc, win) {
  if (doc.hidden) return false;
  return !win.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
}

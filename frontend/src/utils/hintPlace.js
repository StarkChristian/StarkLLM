// Where the hint of a button stands (components/HoverHint.jsx), in pixels of the window: at the side with more room, or
// above the button (below when there is no room above); always whole inside the window. arrow: where its small arrow
// points, from the top or from the left of the hint.
const GAP = 9;
const EDGE = 8;
const between = (v, min, max) => Math.max(min, Math.min(v, max));

export function hintPlace(button, hint, view, beside) {
  const x = button.left + button.width / 2;
  const y = button.top + button.height / 2;
  const left = button.left - GAP - EDGE;
  const right = view.width - button.right - GAP - EDGE;
  if (beside && Math.max(left, right) >= hint.width) {
    const top = between(y - hint.height / 2, EDGE, view.height - hint.height - EDGE);
    const side = right > left ? 'right' : 'left';
    return { side, top, left: side === 'right' ? button.right + GAP : button.left - GAP - hint.width, arrow: between(y - top, 14, hint.height - 14) };
  }
  const at = between(x - hint.width / 2, EDGE, view.width - hint.width - EDGE);
  const above = button.top - GAP - hint.height >= EDGE;
  return { side: above ? 'top' : 'bottom', top: above ? button.top - GAP - hint.height : button.bottom + GAP, left: at, arrow: between(x - at, 14, hint.width - 14) };
}

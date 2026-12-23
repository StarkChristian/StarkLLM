// "Lucy is working in this window": what the browser window shows while a web task works in the tab the user sees.
// Pure decisions, no Electron (tested in test/webtask-frame.test.js); webtask.js lays the views out and webtask-bar.html
// paints the frame and the strip in the space beside the page. Nothing of it is put into the web page.

const EDGE = 8;    // the frame around the page, px
const STRIP = 48;  // the strip above the page ("Lucy is working in this window"), px
const STEPS = 134; // her last steps below it, when the user opens them, px (five lines)
const OFF = Object.freeze({ space: false, mode: 'off', why: '', shield: false });

// task: { scheduled, tabId, signal: { paused, stopped } } or null; tabId: the tab asked about; waiting: the task waits for
// an answer of the user; crashed: the page of the tab is gone.
//   mode   'off' | 'working' (the AI acts) | 'user' (the AI waits, the user's turn; why: 'question' | 'paused')
//   space  the frame keeps its space for the whole task, also while it waits, so the page does not jump
//   shield the user's clicks and keys do not reach the page
function frameOf({ task = null, tabId = null, waiting = false, crashed = false } = {}) {
  if (!task || task.scheduled || tabId == null || task.tabId !== tabId || task.signal.stopped || crashed) return OFF;
  if (waiting) return { space: true, mode: 'user', why: 'question', shield: false };
  if (task.signal.paused) return { space: true, mode: 'user', why: 'paused', shield: false };
  return { space: true, mode: 'working', why: '', shield: true };
}

// does the task wait for an answer of the user? (questions are named "<task id>-q<n>")
function waitsForUser(taskId, questionIds) {
  for (const q of questionIds) if (String(q).startsWith(`${taskId}-q`)) return true;
  return false;
}

// where the page is: below the bar, with the frame's space when a task works in it; side: the width of the panel beside
// it (right of the page; left of it in a right-to-left interface); steps: the list of steps is open. While the AI works
// (working) the list moves the page down and leaves its size alone, its end is then below the window: a page that gets
// another size may move what the AI is about to click.
function pageBounds({ width, height, top, space, side = 0, rtl = false, steps = false, working = false }) {
  const list = space && steps ? STEPS : 0;
  const y = top + (space ? STRIP + EDGE : 0) + list;
  const x = space ? EDGE : 0;
  return { x: x + (rtl ? side : 0), y, width: Math.max(0, width - 2 * x - side), height: Math.max(0, height - y - x + (working ? list : 0)) };
}

// History, downloads and favourites open beside the page; in a narrow window in its place (0)
function panelWidth(width) { return width >= 900 ? 384 : 0; }

// A key the user presses in the page while the AI works (the shortcuts of the window are handled before):
//   'take-over' Esc · 'strip' Tab or F6: to the buttons of the strip · 'pass' a modifier alone · 'block' anything else
function keyRule(input) {
  const key = String((input && input.key) || '');
  if (['Shift', 'Control', 'Alt', 'AltGraph', 'Meta', 'CapsLock', 'NumLock', 'ScrollLock'].includes(key)) return 'pass';
  if (!input || input.type !== 'keyDown') return 'block';
  if (key === 'Escape') return 'take-over';
  if (key === 'Tab' || key === 'F6') return 'strip';
  return 'block';
}

// The AI's pointer glides to the place of the next click: how long, in ms (0: it jumps, reduced motion). 400-800 ms by
// the distance, slow enough to follow (owner, MSI demo film 17 Dec, V3)
function glideMs(from, to, reduced = false) {
  return reduced ? 0 : Math.round(Math.min(800, 400 + Math.hypot(to.x - from.x, to.y - from.y) / 3));
}

// Typing the user can follow (owner, MSI demo film 17 Dec, V4): the text in parts, 40-70 ms after each; at most 50
// parts, so a long text takes about 3 s at most. The parts together are exactly the text (no character is changed).
function typingPlan(text, rand = Math.random) {
  const chars = Array.from(String(text));
  const size = Math.max(1, Math.ceil(chars.length / 50));
  const parts = [];
  for (let k = 0; k < chars.length; k += size) parts.push({ text: chars.slice(k, k + size).join(''), ms: 40 + Math.round(rand() * 30) });
  return parts;
}
// insert: puts a part into the field (the real typing of the browser); stop: the user took over; wait: a pause
async function typeInParts(text, { insert, stop = () => false, wait, rand }) {
  for (const p of typingPlan(text, rand)) {
    if (stop()) return false;
    await insert(p.text);
    await wait(p.ms);
  }
  return true;
}

// is the point on the page the user sees? Outside it there is no pointer (no invented place).
const inView = (p, size) => Boolean(p) && p.x >= 0 && p.y >= 0 && p.x < size.width && p.y < size.height;

// Is a picture of the (empty) shield see-through? A bitmap has four bytes per pixel, the fourth is the opacity.
function seeThrough(bitmap) {
  if (!bitmap || bitmap.length < 4) return null; // no picture: not known
  for (let k = 3; k < bitmap.length; k += 4) if (bitmap[k] !== 0) return false;
  return true;
}

module.exports = { panelWidth, STEPS, EDGE, STRIP, OFF, frameOf, waitsForUser, pageBounds, keyRule, seeThrough, glideMs, inView, typingPlan, typeInParts };

// The words of an answer reach the page at most every PACE_MS (#741). Ollama sends one piece per word, and every piece
// drew the whole page again (chat list, input bar, every message of the chat): a fast model on a long chat drew 50 to
// 100 times a second. The first piece is shown at once, then the newest text every PACE_MS; flush() shows what is left
// at the end, cancel() drops it (a stopped or failed answer is shown by its own code).
export const PACE_MS = 50;

export function streamPace(apply, { ms = PACE_MS, now = () => Date.now(), later = setTimeout, stopLater = clearTimeout } = {}) {
  let pending = null;
  let has = false;
  let timer = null;
  let last = -Infinity;
  const run = () => {
    timer = null;
    if (!has) return;
    const value = pending;
    pending = null;
    has = false;
    last = now();
    apply(value);
  };
  return {
    push(value) {
      pending = value;
      has = true;
      if (timer !== null) return;
      const wait = last + ms - now();
      if (wait <= 0) run();
      else timer = later(run, wait);
    },
    flush() {
      if (timer !== null) stopLater(timer);
      run();
    },
    cancel() {
      if (timer !== null) stopLater(timer);
      timer = null;
      pending = null;
      has = false;
    },
  };
}

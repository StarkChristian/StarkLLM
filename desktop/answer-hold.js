// 2.11: while StarkLLM writes an answer for a phone, the computer does not suspend (Electron's powerSaveBlocker
// 'prevent-app-suspension'; the screen may still turn off). One hold for all answers at once; each answer lets go when
// its reply to the phone ends: done, broken off by the engine, an error, or the phone going away (its response
// 'finish' or 'close'). A safety timer lets go of an answer that never ends. Also on battery: an answer is short.
// It holds nothing between answers; "Keep this computer awake while phones may connect from away" is keep-awake.js.
// No Electron here: the blocker is passed in, so the tests run without the app (test/answer-hold.test.js).
const SAFETY_MS = 15 * 60 * 1000;

function createAnswerHold({ blocker, safetyMs = SAFETY_MS, log = () => {} }) {
  let open = 0;
  let id = null;
  const start = () => {
    if (id !== null) return;
    try { id = blocker.start('prevent-app-suspension'); log('answer hold: an answer for a phone is being written'); } catch { id = null; }
  };
  const stop = () => {
    if (id === null) return;
    try { if (blocker.isStarted(id)) blocker.stop(id); } catch { /* already gone */ }
    id = null;
    log('answer hold: released');
  };
  /** res: the HTTP response to the phone for one question */
  function hold(res) {
    let done = false;
    const end = () => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      open -= 1;
      if (open === 0) stop();
    };
    const timer = setTimeout(end, safetyMs);
    if (timer.unref) timer.unref();
    open += 1;
    start();
    res.once('finish', end);
    res.once('close', end);
    return end;
  }
  return { hold, open: () => open, holding: () => id !== null };
}

module.exports = { createAnswerHold, SAFETY_MS };

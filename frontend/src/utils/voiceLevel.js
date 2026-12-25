// Interrupting the answer by speaking (docs/design/live-voice.md, section 3.2). While the voice plays, the microphone is
// open with echo cancellation and only its loudness is measured, every 20 ms; nothing is recorded. The first 500 ms of
// each answer tell how loud the room is with the voice playing (what the speaker leaks into the microphone); speech is
// assumed when the level stays clearly above that for 300 ms. A single quiet frame inside a word does not count.
// After an interruption by speaking, the turn ends by itself after 1.2 s of quiet (there is no button to let go).

/** The loudness of a block of samples (-1..1): the root of their mean square. */
export function rmsOf(samples) {
  if (!samples || !samples.length) return 0;
  let sum = 0;
  for (let i = 0; i < samples.length; i += 1) sum += samples[i] * samples[i];
  return Math.sqrt(sum / samples.length);
}

export const DETECTOR = { calibrateMs: 500, holdMs: 300, margin: 3, floor: 0.02, gapFrames: 1 };

/** feed(level, ms since the voice started) -> true once speech over the voice was heard. */
export function createDetector(options = {}) {
  const o = { ...DETECTOR, ...options };
  const calibration = [];
  let threshold = null;
  let since = null;       // when the level went above the threshold
  let gaps = 0;
  return {
    feed(level, at) {
      if (at < o.calibrateMs) { calibration.push(level); return false; }
      if (threshold === null) {
        const room = calibration.length ? calibration.reduce((a, b) => a + b, 0) / calibration.length : 0;
        threshold = Math.max(o.floor, room * o.margin);
      }
      if (level > threshold) {
        if (since === null) since = at;
        gaps = 0;
        return at - since >= o.holdMs;
      }
      if (since !== null && gaps < o.gapFrames) { gaps += 1; return false; }
      since = null;
      gaps = 0;
      return false;
    },
    get threshold() { return threshold; },
  };
}

export const QUIET_MS = 1200;

/** feed(level, ms) -> true once the speaker was quiet for QUIET_MS; start: when the speech began. */
export function createSilence(threshold, quietMs = QUIET_MS, start = 0) {
  let lastLoud = start;
  return {
    feed(level, at) {
      if (level > threshold) { lastLoud = at; return false; }
      return at - lastLoud >= quietMs;
    },
  };
}

/** Whether interrupting by speaking is on: the user's choice, else on where the browser can cancel the echo. */
export function speakingInterrupts(settings, nav = globalThis.navigator) {
  if (settings && typeof settings.speak === 'boolean') return settings.speak;
  return echoCancels(nav);
}

export function echoCancels(nav = globalThis.navigator) {
  try {
    return Boolean(nav && nav.mediaDevices && nav.mediaDevices.getSupportedConstraints().echoCancellation);
  } catch {
    return false;
  }
}

// Interrupting the answer by speaking (docs/design/live-voice.md, section 3.2). While the voice plays, the microphone is
// open with echo cancellation and its loudness is measured every 20 ms; no recorder runs (only the last seconds stay in
// memory for the first words of an interrupting turn: utils/preRoll.js). The first 500 ms of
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

// The system's own voice (speechSynthesis) does not play in the page, and echo cancellation "true" may leave it in the
// microphone. "all" takes out every sound of the computer; it is asked for where the browser offers it and read back.
/** The echo cancellation now in effect on a microphone track: 'all', 'page' (only the page's own sound) or 'none'. */
export function echoInEffect(track) {
  try {
    const now = track.getSettings().echoCancellation;
    if (now === 'all') return 'all';
    return now === true || now === 'remote-only' ? 'page' : 'none';
  } catch {
    return 'none';
  }
}

/** Asks an open microphone track for echo cancellation of all sound where it is offered; returns what is in effect. */
export async function cancelAllEcho(track) {
  try {
    const offered = track.getCapabilities ? track.getCapabilities().echoCancellation : undefined;
    if (Array.isArray(offered) && offered.includes('all')) {
      await track.applyConstraints({ echoCancellation: 'all', noiseSuppression: true, autoGainControl: true, channelCount: 1 });
    }
  } catch {
    // stays as it was
  }
  return echoInEffect(track);
}

/**
 * Whether speaking interrupts the voice that plays now. StarkLLM's own voice plays in the page; the system voice is
 * heard back unless the echo of all sound is cancelled, so by default speaking does not interrupt it then. The user's
 * own choice of "Interrupt by speaking" always counts.
 */
export function interruptsVoice(settings, echo, systemVoice, nav = globalThis.navigator) {
  if (settings && typeof settings.speak === 'boolean') return settings.speak;
  if (!speakingInterrupts(settings, nav)) return false;
  return !systemVoice || echo === 'all';
}

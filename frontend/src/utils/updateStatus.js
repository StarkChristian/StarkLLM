// The update line of Settings > About as one state, from what the desktop app reports while it works
// (preload onUpdateStatus, desktop/updates.js) and from what the check returns at the end.
// 8 Dec 2026, a 2.8.0-rc4 test build: the self-update failed, but the page stayed on "Checking..." and then on
// "Downloading update: 0 %" for good. Now every failure ends in { phase: 'error', stage } (stage: 'check', 'download'
// or 'install'), and a step that hears nothing for too long ends as an error too (timedOut), with "Try again".
//   idle | checking | available (an update window waits for the answer) | downloading | busy | current | note | error

// "Checking..." without any answer; the desktop app's own limits are shorter (10 s for GitHub's answer)
export const CHECK_LIMIT_MS = 90 * 1000;
// "Downloading" without any progress; the desktop app ends a download after 3 minutes without data itself
export const DOWNLOAD_LIMIT_MS = 5 * 60 * 1000;

export const IDLE = Object.freeze({ phase: 'idle' });

export function startCheck(now = Date.now()) {
  return { phase: 'checking', since: now };
}

/** A status sent by the desktop app while it works. */
export function withStatus(state, st, now = Date.now()) {
  if (!st || typeof st !== 'object') return state;
  switch (st.phase) {
    case 'available':
      return { phase: 'available', version: String(st.version || ''), since: now };
    case 'downloading': {
      const percent = Math.max(0, Math.min(100, Math.round(Number(st.percent) || 0)));
      // the time counts from the last change: a download that moves never times out
      const same = state.phase === 'downloading' && state.percent === percent;
      return { phase: 'downloading', percent, since: same ? state.since : now };
    }
    case 'error':
      return { phase: 'error', stage: stageOf(st.stage, 'download'), error: String(st.error || '') };
    case 'done':
      // the download ended well (or the offer was answered): the next step is a window of the desktop app
      return state.phase === 'error' ? state : IDLE;
    default:
      return state;
  }
}

/** The answer of desktop.checkForUpdates() (desktop/main.js, 'updates:check'), or the error it threw. */
export function withResult(state, r) {
  if (r instanceof Error) return { phase: 'error', stage: 'check', error: r.message };
  if (!r) return IDLE;
  if (r.busy) return { phase: 'busy' };
  if (r.error) return { phase: 'error', stage: stageOf(r.stage, 'check'), error: String(r.error) };
  if (r.note) return { phase: 'note', text: String(r.note) };
  if (r.upToDate) return { phase: 'current' };
  return state.phase === 'error' ? state : IDLE;
}

/** The state after time passed: "Checking..." or a download that does not move ends as an error. */
export function withTime(state, now = Date.now()) {
  if (state.phase === 'checking' && now - state.since > CHECK_LIMIT_MS) return { phase: 'error', stage: 'check', error: '', timedOut: true };
  if (state.phase === 'downloading' && now - state.since > DOWNLOAD_LIMIT_MS) return { phase: 'error', stage: 'download', error: '', timedOut: true };
  return state;
}

/** true while the button must wait (the step runs or an update window waits for an answer). */
export function isWorking(state) {
  return state.phase === 'checking' || state.phase === 'downloading' || state.phase === 'available';
}

function stageOf(stage, fallback) {
  return stage === 'check' || stage === 'download' || stage === 'install' ? stage : fallback;
}

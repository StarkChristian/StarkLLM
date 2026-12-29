// "You are talking to an AI" in Talk mode (EU AI Act Art. 50(1); docs/design/live-voice.md §10.1, wording from
// docs/design/ai-notices-wording.json): the sentence is said when a Talk session starts, and again when the user talks
// after a pause of about ten minutes, after the window was in the background, or after half an hour of unbroken talk
// (a reminder in long sessions). Pure, so the rule can be tested.

export const NOTICE_PAUSE_MS = 10 * 60 * 1000;
export const NOTICE_REPEAT_MS = 30 * 60 * 1000;

// said: when the sentence was last said (null: not yet in this session); active: the last talk (press, answer heard
// or spoken); away: the window went to the background since then.
export function noticeDue({ said, active, away }, now) {
  if (said == null || away) return true;
  return now - active >= NOTICE_PAUSE_MS || now - said >= NOTICE_REPEAT_MS;
}

export const freshNotice = (now) => ({ said: null, active: now, away: false });

export const noticeSaid = (state, now) => ({ ...state, said: now, active: now, away: false });

export const talked = (state, now) => ({ ...state, active: now });

export const wentAway = (state) => ({ ...state, away: true });

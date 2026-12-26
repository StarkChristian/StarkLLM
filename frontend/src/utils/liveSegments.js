// Live text while dictating (docs/design/live-voice.md §9; the engine side is backend/app/api/voice_live.py). Pure, so
// the tests run it without a browser. Committed pieces never change once shown; the partial tail after them is replaced
// by every new partial. What is shown is a preview: when the speaker stops, the whole recording is written down once
// more with the user's speech model (hooks/useDictation.js), and that text goes into the message box.

export const LIVE_TEXT_KEY = 'starkllm_live_text';
// languages written without spaces between words
const NO_SPACES = new Set(['zh', 'ja']);
const RTL = new Set(['ar', 'fa', 'he', 'ur']);

const store = (storage) => {
  if (storage) return storage;
  try { return globalThis.localStorage || null; } catch { return null; }
};

/** "Show the words while I speak" (Settings › Language, dictation). Off unless the user turned it on. */
export function liveTextEnabled(storage) {
  try { return store(storage)?.getItem(LIVE_TEXT_KEY) === '1'; } catch { return false; }
}

export function setLiveTextEnabled(on, storage) {
  try {
    const s = store(storage);
    if (!s) return;
    if (on) s.setItem(LIVE_TEXT_KEY, '1'); else s.removeItem(LIVE_TEXT_KEY);
  } catch { /* private window: the setting lasts until the page is closed */ }
}

export function emptyLive() {
  return { committed: [], partial: '', language: null, lagging: false, error: null, done: false };
}

/** The state after one message of the engine. Unknown messages and a piece that came twice change nothing. */
export function applyLive(state, event) {
  const s = state || emptyLive();
  switch (event && event.type) {
    case 'language':
      return { ...s, language: event.language || null };
    case 'partial':
      return { ...s, partial: String(event.text || '').trim(), lagging: false };
    case 'commit': {
      const text = String(event.text || '').trim();
      if (!text || s.committed.some(piece => piece.seg === event.seg)) return s;
      return { ...s, committed: [...s.committed, { seg: event.seg, text, space: event.space !== false }], partial: '',
        language: s.language || event.lang || null };
    }
    case 'lagging':
      return { ...s, lagging: true };
    case 'error':
      return { ...s, error: String(event.code || 'failed') };
    case 'done':
      return { ...s, done: true, partial: '' };
    default:
      return s;
  }
}

const join = (a, b, spaced) => (!a ? b : !b ? a : spaced ? `${a} ${b}` : a + b);

/** The committed text and the partial tail, each joined as the language writes it. */
export function liveParts(state) {
  const s = state || emptyLive();
  const spaced = !NO_SPACES.has(s.language);
  const committed = s.committed.reduce((text, piece) => join(text, piece.text, spaced && piece.space), '');
  return { committed, partial: s.partial, gap: Boolean(committed && s.partial && spaced) };
}

export function liveDirection(state) {
  return state && RTL.has(state.language) ? 'rtl' : 'auto';
}

/** The address of the live session on the same engine that serves the page. The ticket is never part of it. */
export function liveAddress(location, session) {
  const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${scheme}//${location.host}/api/v1/voice/live/${encodeURIComponent(session)}`;
}

/** Talk mode (hooks/useTalkMode.js): the live words are shown while the button is held and while that recording is
 *  written down; once the written-down text is there it replaces them. */
export const TALK_LIVE_STEPS = ['starting', 'listening', 'hearing'];
export function talkShowsLive(step, heard) {
  return !heard && TALK_LIVE_STEPS.includes(step);
}

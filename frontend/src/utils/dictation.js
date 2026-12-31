// Dictation in the message box (InputBar.jsx): the steps of the record button, the file that is sent, what went
// wrong in plain words, and the dictated text in the message. The language itself is chosen by the engine among the
// user's languages (backend/app/services/dictation.py); nothing here stores sound or text.

// a dictation is a few sentences; after this the recording ends by itself (the engine takes 25 MB at most)
export const MAX_RECORDING_SECONDS = 300;

// The record button: idle -> starting (the microphone is being opened) -> recording -> writing (the engine writes
// the text) -> idle. Returns [next step, what to do]. A second click while the microphone opens or while the text is
// written does nothing: it used to open a second recording whose microphone stayed on.
export function nextStep(step, event) {
  switch (`${step}:${event}`) {
    case 'idle:click': return ['starting', 'start'];
    case 'starting:ready': return ['recording', null];
    case 'starting:failed': return ['idle', null];
    case 'starting:cancel': return ['idle', 'discard'];
    case 'recording:click': return ['writing', 'stop'];
    case 'recording:limit': return ['writing', 'stop'];
    case 'recording:cancel': return ['idle', 'discard'];
    case 'writing:done': return ['idle', null];
    case 'writing:cancel': return ['idle', 'abort'];
    default: return [step, null];
  }
}

// The type the recorder really produced and a file name that fits it. Everything used to be called "audio/webm".
export function recordingFile(mime) {
  const type = String(mime || '').split(';')[0].trim().toLowerCase();
  const ext = { 'audio/webm': 'webm', 'video/webm': 'webm', 'audio/ogg': 'ogg', 'audio/mp4': 'm4a', 'audio/aac': 'aac',
    'audio/wav': 'wav', 'audio/x-wav': 'wav', 'audio/mpeg': 'mp3' }[type];
  return ext ? { type, name: `recording.${ext}` } : { type: type || 'application/octet-stream', name: 'recording' };
}

// Why the microphone did not start: 'none' (no microphone), 'denied', 'busy' (in use, or it failed to start),
// 'unsupported' (no recording in this window)
export function microphoneProblem(error) {
  const name = (error && error.name) || '';
  if (/NotFound|DevicesNotFound|Overconstrained/.test(name)) return 'none';
  if (/NotAllowed|PermissionDenied|Security/.test(name)) return 'denied';
  if (/NotReadable|TrackStart|Abort/.test(name)) return 'busy';
  return 'unsupported';
}

// What the engine answered -> 'ok', or why there is no text: 'no_speech', 'unclear', 'too_large', 'unreadable',
// 'no_model', 'gone', 'failed'
export function outcome(status, body) {
  if (status >= 200 && status < 300) {
    if (body && typeof body.text === 'string' && body.text.trim()) return 'ok';
    return body && body.reason === 'unclear' ? 'unclear' : 'no_speech';
  }
  const detail = body && typeof body.detail === 'string' ? body.detail : '';
  if (['too_large', 'unreadable', 'no_model', 'gone'].includes(detail)) return detail;
  if (status === 413) return 'too_large';
  return 'failed';
}

// The name of a language in the language of the app ("fa" -> "Persisch"); the code when the system has no name
export function languageLabel(code, uiLanguage) {
  try {
    const name = new Intl.DisplayNames([uiLanguage || 'en'], { type: 'language' }).of(code);
    if (name && name !== code) return name;
  } catch { /* unknown code */ }
  return String(code || '').toUpperCase();
}

export function addDictated(text, dictated) {
  const said = String(dictated || '').trim();
  if (!said) return text;
  return text ? `${text}${/\s$/.test(text) ? '' : ' '}${said}` : said;
}

// The same recording written down again: the new text takes the place of the old one (its last occurrence). When
// the user has changed the old text meanwhile, nothing they typed is lost: the new text is added.
export function replaceDictated(text, before, after) {
  const old = String(before || '').trim();
  const at = old ? text.lastIndexOf(old) : -1;
  if (at < 0) return addDictated(text, after);
  return text.slice(0, at) + String(after || '').trim() + text.slice(at + old.length);
}

// Whether the dictated text is still (mostly) in the message that is sent: only then the language counts as used.
// Small corrections do not matter; a text that was deleted or rewritten does.
export function keptIn(message, dictated) {
  const words = (s) => String(s || '').toLowerCase().split(/[\s\p{P}]+/u).filter(Boolean);
  const said = words(dictated);
  if (!said.length) return false;
  const sent = new Set(words(message));
  return said.filter((w) => sent.has(w)).length / said.length >= 0.6;
}

// Whether "Change to ..." is shown above the message box: always when there is another language it could have been, until
// the user closes it, the text is sent or the engine has dropped the recording (`settled`)
export function offersOtherLanguage(result) {
  return Boolean(result && result.id && result.language && !result.settled
    && Array.isArray(result.alternatives) && result.alternatives.length);
}

// What the box says while the engine works: the first time it fetches its speech model, then it loads it, then it
// writes, with the seconds that are done in a longer recording. Returns [English text, values].
export function workingText(progress) {
  const download = progress && progress.download;
  if (download && download.state === 'running') {
    return ['The speech model is being fetched once: {done} of {size} MB', { done: download.received_mb, size: download.size_mb }];
  }
  const now = progress && progress.dictation;
  if (now && now.stage === 'loading') return ['The speech model is starting…', {}];
  if (now && now.seconds >= 20 && now.done > 0) return ['Writing down: {done} of {seconds} seconds', { done: Math.round(now.done), seconds: Math.round(now.seconds) }];
  return ['Writing down what you said…', {}];
}

// The offer of a larger speech model is made until the user says no, once per model
const DECLINED = 'starkllm-speech-model-declined';
export function offerDeclined(model, store = globalThis.localStorage) {
  try { return (store.getItem(DECLINED) || '').split(',').includes(model); } catch { return false; }
}
export function declineOffer(model, store = globalThis.localStorage) {
  try { store.setItem(DECLINED, [...new Set([...(store.getItem(DECLINED) || '').split(',').filter(Boolean), model])].join(',')); } catch { /* private window */ }
}

// What to say before a dictation, from the engine's `models` ({ using, poor, offers, choices }), or null. When the model
// in use writes the user's language with many mistakes and a better one can be fetched: that, once per model and
// language (`before`). Else, when the standard model is not on this PC yet: its size.
export const poorKey = (before) => `poor-${before.using}-${before.language}`;
export function beforeDictation(models, store = globalThis.localStorage) {
  if (!models) return null;
  const better = (models.offers || []).find((o) => !offerDeclined(o.model, store));
  const before = models.poor ? { using: models.using, language: models.poor } : null;
  if (before && better && !offerDeclined(poorKey(before), store)) return { ...better, before };
  const base = models.using === 'base' ? (models.choices || []).find((c) => c.model === 'base') : null;
  return base && !base.here && !offerDeclined('base', store) ? { model: 'base', size_mb: base.size_mb } : null;
}

// What Talk says when its panel opens (hooks/useSpeechModelOffer.js): only that the model in use makes many mistakes
// in a language of the user, with the better model to fetch; the same "no" as before a dictation. Talk does not offer
// the first download of the standard model: it is fetched when the microphone is first used, as for a dictation.
export function beforeTalk(models, store = globalThis.localStorage) {
  const found = beforeDictation(models, store);
  return found && found.before && !offerDeclined(poorKey(found.before), store) ? found : null;
}

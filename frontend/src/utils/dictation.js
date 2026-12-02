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
  } catch (_) { /* unknown code */ }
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

// Whether the small chip under the message box is shown: the engine was not sure between two of the user's
// languages, or it heard a language the user did not name
export function offersOtherLanguage(result) {
  return Boolean(result && result.id && result.language && (result.uncertain || result.outside)
    && Array.isArray(result.alternatives) && result.alternatives.length);
}

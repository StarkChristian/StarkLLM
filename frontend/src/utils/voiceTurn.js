// Talk mode (docs/design/live-voice.md): one conversation by voice. The steps are the same whatever hears and speaks
// (today the chain speech to text, chat model, text to speech; later one speech-to-speech model):
//   idle -> starting (the microphone opens) -> listening -> hearing (the speech is written down) -> checking (the text
//   is shown a moment, or until confirmed, and can be cancelled) -> thinking (the answer is being written, nothing is
//   spoken yet) -> speaking -> idle
// nextTurn(step, event, tap) -> [next step, what to do]. tap: "Tap to start and stop" instead of holding the button.
// Pressing while the answer is spoken (or written) interrupts it and listens at once.

import { isolate } from './bidi.js';

export const STEPS = ['idle', 'starting', 'listening', 'hearing', 'checking', 'thinking', 'speaking'];

export function nextTurn(step, event, tap = false) {
  switch (`${step}:${event}`) {
    case 'idle:press': return ['starting', 'open'];
    case 'thinking:press':
    case 'speaking:press': return ['starting', 'interrupt'];
    // the user spoke over the voice (utils/voiceLevel.js): the same, and the turn ends after a pause
    case 'speaking:voice': return ['listening', 'interrupt-voice'];
    case 'starting:ready': return ['listening', null];
    case 'starting:failed':
    case 'listening:failed': return ['idle', null];     // the recorder could not start on the microphone already open
    // let go before the microphone was open: nothing was said
    case 'starting:release': return tap ? ['starting', null] : ['idle', 'discard'];
    // the window or the button was left while held (another window, Tab): the letting go never arrives, so nothing
    // is sent; in tap mode the second tap still ends it
    case 'starting:left':
    case 'listening:left': return tap ? [step, null] : ['idle', 'discard'];
    case 'listening:release': return tap ? ['listening', null] : ['hearing', 'stop'];
    case 'listening:press': return tap ? ['hearing', 'stop'] : ['listening', null];
    case 'listening:limit':
    case 'listening:silence': return ['hearing', 'stop'];
    case 'hearing:heard': return ['checking', 'check'];
    case 'checking:send': return ['thinking', 'send'];
    case 'checking:empty': return ['idle', null];
    case 'checking:press': return ['starting', 'open'];      // speaking again instead: the text is not sent
    case 'hearing:empty':
    case 'hearing:failed': return ['idle', null];
    case 'thinking:speaks': return ['speaking', null];
    case 'idle:rest': return ['thinking', null];          // "Read the rest" of a long answer
    case 'thinking:finished':
    case 'speaking:finished': return ['idle', null];
    default:
      if (event === 'cancel') {
        if (step === 'idle') return ['idle', null];
        if (step === 'thinking' || step === 'speaking') return ['idle', 'interrupt'];
        return ['idle', 'discard'];
      }
      return [step, null];
  }
}

// The chat may not take a spoken question (an answer is still being written, a button to open a site comes first):
// then no answer comes. Once nothing is being written and no answer is there for this long, Talk stops waiting.
export const NO_ANSWER_MS = 8000;

/** When the quiet began (null while an answer is there or being written); busy: answer there or being written. */
export const quietSince = (since, busy, now) => (busy ? null : (since ?? now));
export const noAnswerYet = (since, now) => since != null && now - since >= NO_ANSWER_MS;

/** Where the question just sent stands in the chat shown, or -1. It is put from `base` on, or up to two places
 * earlier: a dropped greeting, or an unsent question and its note given way to the same question asked again
 * (utils/sendProblem.js withoutUnsent). `before`: the messages from before the send (a Set), never the new question,
 * so an earlier question with the same words is not taken for it. When another chat is shown instead, its answers are
 * not the one being waited for. */
export function questionAt(messages, base, question, before = null) {
  const list = Array.isArray(messages) ? messages : [];
  const wanted = String(question || '').trim();
  for (let i = list.length - 1; i >= Math.max(0, base - 2); i -= 1) {
    const m = list[i];
    if (m && m.role === 'user' && String(m.content || '').trim() === wanted && !(before && before.has(m))) return i;
  }
  return -1;
}

export const askedHere = (messages, base, question, before = null) => questionAt(messages, base, question, before) >= 0;

/** A new chat gets its id with the first answer: that is the same conversation, and the answer being waited for
 * is still read aloud (speakAnswer checks with askedHere that it is). Any other change of chat ends what goes on. */
export const sameConversation = (before, after, waiting) => before == null && after != null && Boolean(waiting);

// how long the written-down text is shown before it is sent (Esc or "Cancel" stops it); "Always confirm before
// sending" waits for "Send" instead
export const CHECK_MS = 1500;

// a press shorter than this did not mean to speak (hold mode)
export const SHORTEST_MS = 300;
export const LONGEST_SECONDS = 120;       // the time the engine keeps a recording (dictation.HOLD_SECONDS)

// The microphone may never open (a locked screen, a stuck device): after this long Talk stops waiting and says so.
// A question of the system about the microphone ends a hold anyway (the window loses the focus).
export const MIC_START_MS = 10000;
// let go before the microphone was open (hold mode): after a press this long the microphone was too slow, a shorter
// one did not mean to speak
export const MIC_SLOW_MS = 1000;

/** What the panel says when the button is let go before the microphone was open: 'microphone' or 'hold'. */
export const earlyRelease = (heldMs) => (heldMs >= MIC_SLOW_MS ? 'microphone' : 'hold');

/** The text the panel shows for a step. t: the translation function. */
export function stepText(step, t, tap = false) {
  switch (step) {
    case 'starting':
    case 'listening': return tap ? t('Listening… Tap again when you are done.') : t('Listening… Let go when you are done.');
    case 'hearing': return t('Writing down what you said…');
    case 'thinking': return t('Thinking…');
    case 'speaking': return t('Speaking… Press to interrupt.');
    default: return tap ? t('Tap the button and speak.') : t('Hold the button (or the space bar) and speak.');
  }
}

/** The answer to the message sent when the list had `base` messages: the first answer after it, or null. */
export function answerAfter(messages, base) {
  const list = Array.isArray(messages) ? messages : [];
  for (let i = Math.max(0, base); i < list.length; i += 1) {
    if (list[i] && list[i].role === 'assistant') return { index: i, content: String(list[i].content || '') };
  }
  return null;
}

/**
 * The text whose language picks the voice. While the answer is still written, its first lines can be a list of names,
 * numbers and labels ("Invoice Number: INV-…, Date: …") with hardly a common word, and its language is not clear yet:
 * then wait for more of the answer (every `step` ms) until the language is clear or the answer is finished.
 * read(): the spoken text of the answer so far; language(text): its language or `unknown`; writing(): still written.
 */
export async function textForLanguage({ read, language, writing, unknown, signal, step = 250, sleep = (ms) => new Promise((r) => setTimeout(r, ms)) }) {
  let text = read();
  while (language(text) === unknown && writing() && !(signal && signal.aborted)) {
    await sleep(step);
    text = read();
  }
  return text;
}

const KEY = 'starkllm-talk';
export const DEFAULT_SETTINGS = { tap: false, voice: true };     // speak: unset = on where the echo is cancelled

/** Talk mode's own settings: tap instead of hold, answers read aloud or as text only. */
export function talkSettings(store = globalThis.localStorage) {
  try {
    const saved = JSON.parse(store.getItem(KEY) || '{}');
    const out = { tap: saved.tap === true, voice: saved.voice !== false };
    if (saved.confirm === true) out.confirm = true;
    if (typeof saved.speak === 'boolean') out.speak = saved.speak;
    if (saved.ends === true) out.ends = true;
    return out;
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

export function saveTalkSettings(settings, store = globalThis.localStorage) {
  const out = { tap: Boolean(settings.tap), voice: settings.voice !== false };
  if (typeof settings.speak === 'boolean') out.speak = settings.speak;
  if (settings.ends === true) out.ends = true;
  if (settings.confirm === true) out.confirm = true;
  try { store.setItem(KEY, JSON.stringify(out)); } catch { /* private window */ }
  // the other place that shows them (the Talk strip's popover, Settings) reads them again (TALK_SETTINGS_EVENT)
  if (typeof globalThis.dispatchEvent === 'function' && typeof globalThis.Event === 'function') globalThis.dispatchEvent(new Event(TALK_SETTINGS_EVENT));
}

export const TALK_SETTINGS_EVENT = 'starkllm-talk-settings';

/** "Send when I stop speaking": with "Tap to start and stop", the turn ends when the engine hears that the speaker
 *  is done (backend services/turn_detection.py) instead of a second tap. Holding the button always ends with letting go. */
/** engine: the engine said it sends those events (GET /voice/live answered {"turns": true}); without that the turn
 *  ends with a tap, and the option is not offered. */
export const endsOnPause = (settings, engine) => Boolean(engine && settings && settings.tap && settings.ends);
export const turnsOffered = (answer) => Boolean(answer && answer.turns === true);
/** The turn waits for the end of speech only while the engine's live session runs: when it could not start or ended
 * (no microphone stream for it, no speech model, refused), the second tap ends the turn and the panel says so. */
export const waitsForPause = (settings, engine, lost) => endsOnPause(settings, engine) && !lost;

/** What GET /voice/engines says about a language, as a note for the panel, or ''. */
export function engineNote(engines, code, t, languageName = (c) => c) {
  const entry = (engines && engines.languages || []).find((l) => l.language === code);
  if (!entry) return '';
  if (entry.tts && entry.tts.engine === 'system' && entry.tts.offer) {
    return t('There is no voice for {language} on this computer yet.', { language: languageName(code) });
  }
  if (entry.stt && entry.stt.poor) return t('The speech model in use makes many mistakes in this language.');
  return '';
}

/** The panel's line while the written-down text waits (step 'checking'): the text itself, so a screen reader says it
 *  once, isolated (its direction may differ from the page's). confirm: "Always confirm before sending" is on. */
export const checkText = (heard, confirm, t) => {
  const text = isolate(String(heard || ''));
  return confirm ? t('Is this right? {text}', { text }) : t('Sending in a moment: {text}', { text });
};

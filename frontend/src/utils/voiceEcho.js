// Interrupting the answer by speaking, measured against the voice itself (utils/voiceLevel.js has the simple form).
// StarkLLM's own voice comes as a WAV file, so how loud it is at every moment is known before it plays: wavEnvelope
// gives that loudness for every 20 ms. While it plays, what the speaker leaks into the microphone is learnt as a share
// of that loudness, from its loudest moments (so rather too high) and from the first moments of sound only, not from
// the time before the first sound, which is quiet while the first sentence is still being made. Speech is assumed
// when the microphone stays above twice "leak x voice" and three times the room for 300 ms; in a pause of the voice
// only the room counts, so a softer "stop" there is heard too. Only loudness decides; the sound itself is not kept here
// (the first words of the turn: utils/preRoll.js).

export const FRAME_MS = 20;
export const UNKNOWN_LEVEL = 0.1;   // a sound whose loudness cannot be read counts as this loud all through

/** The loudness (root mean square, 0..1) of every frameMs of a PCM WAV file; null when it is no such file. */
export function wavEnvelope(buffer, frameMs = FRAME_MS) {
  if (!buffer || buffer.byteLength < 44) return null;
  const view = new DataView(buffer);
  const tag = (at) => String.fromCharCode(view.getUint8(at), view.getUint8(at + 1), view.getUint8(at + 2), view.getUint8(at + 3));
  if (tag(0) !== 'RIFF' || tag(8) !== 'WAVE') return null;
  let format = null;
  let data = null;
  for (let at = 12; at + 8 <= view.byteLength;) {
    const size = view.getUint32(at + 4, true);
    if (tag(at) === 'fmt ' && size >= 16) {
      format = { kind: view.getUint16(at + 8, true), channels: view.getUint16(at + 10, true),
        rate: view.getUint32(at + 12, true), bits: view.getUint16(at + 22, true) };
    } else if (tag(at) === 'data') {
      data = { start: at + 8, size: Math.min(size, view.byteLength - at - 8) };
      break;
    }
    at += 8 + size + (size % 2);
  }
  if (!format || !data || !format.channels || !format.rate) return null;
  const pcm16 = format.kind === 1 && format.bits === 16;
  const float32 = format.kind === 3 && format.bits === 32;
  if (!pcm16 && !float32) return null;
  const step = format.bits / 8;
  const count = Math.floor(data.size / step / format.channels);
  const per = Math.max(1, Math.round((format.rate * frameMs) / 1000));
  const levels = new Float32Array(Math.ceil(count / per));
  for (let f = 0; f < levels.length; f += 1) {
    let sum = 0;
    let n = 0;
    for (let i = f * per; i < Math.min(count, (f + 1) * per); i += 1) {
      for (let c = 0; c < format.channels; c += 1) {
        const at = data.start + (i * format.channels + c) * step;
        const v = pcm16 ? view.getInt16(at, true) / 32768 : view.getFloat32(at, true);
        sum += v * v;
        n += 1;
      }
    }
    levels[f] = n ? Math.sqrt(sum / n) : 0;
  }
  return levels;
}

/** The loudness of the voice heard now: the loudest of the last lagMs of what plays (the speaker and the room delay
 *  it a little), its last lagMs just after it ended, 0 when nothing plays. */
export function createReference({ lagMs = 240, frameMs = FRAME_MS } = {}) {
  let part = null;          // { levels, clock() -> ms played }
  let ended = null;         // { levels, at }
  const loudest = (levels, from, to) => {
    if (!levels) return UNKNOWN_LEVEL;
    let top = 0;
    for (let f = Math.max(0, Math.floor(from / frameMs)); f <= Math.min(levels.length - 1, Math.floor(to / frameMs)); f += 1) {
      if (levels[f] > top) top = levels[f];
    }
    return top;
  };
  return {
    play(levels, clock) { part = { levels, clock }; ended = null; },
    end(now) { if (part) ended = { levels: part.levels, at: now }; part = null; },
    levelAt(now) {
      if (part) { const played = part.clock(); return loudest(part.levels, played - lagMs, played); }
      if (ended && now - ended.at < lagMs) {
        const length = ended.levels ? ended.levels.length * frameMs : 0;
        return loudest(ended.levels, length - lagMs, length);
      }
      return 0;
    },
  };
}

export const ECHO = { learnMs: 400, holdMs: 300, margin: 3, echoMargin: 2, floor: 0.02, gapFrames: 5, share: 0.6, voiced: 0.01, adapt: 0.02 };

/** feed(microphone level, voice level, ms) -> true once speech over the voice was heard. */
export function createEchoDetector(options = {}) {
  const o = { ...ECHO, ...options };
  let room = null;          // the microphone while the voice is silent
  let leak = null;          // microphone / voice while it speaks
  const learning = [];      // [mic, voice] of the first learnMs of sound
  let since = null;         // when the microphone first went above the threshold
  let gaps = 0;             // quiet frames in a row since then
  let loud = 0;             // frames above the threshold since then
  let frames = 0;
  let after = 0;            // frames still to skip after a possible word, whose softer end is no echo
  let current = o.floor;
  const roomLevel = () => Math.max(o.floor, (room ?? 0) * o.margin);
  // speech: holdMs long, most of its frames loud; the dips between syllables (up to 100 ms) are forgiven
  const heard = (loudNow, at) => {
    if (since === null) { if (!loudNow) return false; since = at; loud = 0; frames = 0; gaps = 0; }
    frames += 1;
    if (loudNow) { loud += 1; gaps = 0; } else if ((gaps += 1) > o.gapFrames) { since = null; after = 10; return false; }
    return loudNow && at - since >= o.holdMs && loud / frames >= o.share;
  };
  return {
    feed(mic, voice, at) {
      const voiced = voice > o.voiced;
      if (voiced && leak === null) {         // still learning the leak: no interruption over the voice yet
        learning.push([mic, voice]);
        if (learning.length * FRAME_MS >= o.learnMs) {
          // the loudest leak against the loudest voice: rather too high than too low
          const top = learning.reduce((s, [m, v]) => [Math.max(s[0], m), Math.max(s[1], v)], [0, 0]);
          leak = top[1] > 0 ? top[0] / top[1] : 0;
        }
        since = null;
        return false;
      }
      current = Math.max(roomLevel(), voiced ? leak * voice * o.echoMargin : 0);
      if (mic > current || since !== null) return heard(mic > current, at);   // nothing is learnt from a possible word
      learn(mic, voice, voiced);
      return false;
    },
    get threshold() { return current; },
    get quiet() { return roomLevel(); },      // for the pause that ends the turn: the voice is stopped by then
    get leak() { return leak; },
  };
  function learn(mic, voice, voiced) {
    if (after > 0) { after -= 1; return; }
    // a quiet frame tells how loud the room or the leak is now. Both are followed slowly up, so that soft speech just
    // under the threshold does not lift it out of reach; the room quickly down, the leak very slowly, as the voice is
    // quieter than its loudest moment most of the time
    const follow = (value, to, up, down) => value + (to > value ? up : down) * (to - value);
    if (voiced) leak = follow(leak, mic / voice, o.adapt / 4, o.adapt / 10);
    else room = room === null ? mic : follow(room, mic, o.adapt / 2, o.adapt * 5);
  }
}

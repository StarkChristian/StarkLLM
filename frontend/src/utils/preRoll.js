// The first words of a turn that interrupts the voice (hooks/useTalkMode.js). While the answer is read aloud and
// "Interrupt by speaking" is on, the microphone is only watched; the turn's recording starts once speech over the
// voice is recognised, about two seconds in, so the words before that were lost. A pre-roll keeps the last few
// seconds of the microphone as 16 kHz PCM16 in memory, in a ring that overwrites itself. At the handover they are
// taken once and put in front of the turn's recording; otherwise they are cleared (the voice ends, Talk stops, the
// turn ends). It is kept in memory only, never written anywhere, and its samples are zeroed when it is cleared.

import { Pcm16, RATE } from '../audio/pcm-worklet.js';

export const PRE_ROLL_SECONDS = 3;

/** A ring of the last `seconds` of 16 kHz PCM16 sound. */
export function createPreRoll(seconds = PRE_ROLL_SECONDS, rate = RATE) {
  const ring = new Int16Array(Math.max(1, Math.round(seconds * rate)));
  let next = 0;        // where the next sample goes
  let filled = 0;      // how many samples are kept (up to ring.length)
  return {
    /** Adds samples (an Int16Array, or the ArrayBuffer of one, as the worklet posts its frames). */
    push(frame) {
      const samples = frame instanceof Int16Array ? frame : new Int16Array(frame);
      const from = Math.max(0, samples.length - ring.length);   // more than the ring holds: only its end counts
      for (let i = from; i < samples.length; i += 1) {
        ring[next] = samples[i];
        next = (next + 1) % ring.length;
      }
      filled = Math.min(ring.length, filled + samples.length - from);
    },
    /** The samples kept, oldest first; the ring is cleared. */
    take() {
      const out = new Int16Array(filled);
      const start = (next - filled + ring.length) % ring.length;
      for (let i = 0; i < filled; i += 1) out[i] = ring[(start + i) % ring.length];
      this.clear();
      return out;
    },
    clear() {
      ring.fill(0);
      next = 0;
      filled = 0;
    },
    get length() { return filled; },
    get capacity() { return ring.length; },
  };
}

/** Float samples (-1..1) at any rate as 16 kHz PCM16, the end that does not fill a whole frame included. */
export function toPcm16(samples, rate) {
  const pcm = new Pcm16(rate);
  const frames = pcm.push(samples);
  const out = new Int16Array(frames.length * pcm.frame + pcm.used);
  frames.forEach((frame, i) => out.set(new Int16Array(frame), i * pcm.frame));
  out.set(pcm.out.subarray(0, pcm.used), frames.length * pcm.frame);
  return out;
}

/** One PCM16 recording after the other. */
export function joinPcm(first, second) {
  const out = new Int16Array(first.length + second.length);
  out.set(first, 0);
  out.set(second, first.length);
  return out;
}

/** A mono 16-bit PCM WAV file of the samples. */
export function wavOf(samples, rate = RATE) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const text = (at, s) => { for (let i = 0; i < s.length; i += 1) view.setUint8(at + i, s.charCodeAt(i)); };
  text(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, 'WAVE');
  text(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);            // PCM
  view.setUint16(22, 1, true);            // mono
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  new Int16Array(buffer, 44).set(samples);
  return buffer;
}

/** The recorder's sound (webm, ogg, mp4 ...) as float samples, decoded and turned to 16 kHz by the browser. */
export async function decodeRecording(buffer, Offline = globalThis.OfflineAudioContext) {
  const decoded = await new Offline(1, 1, RATE).decodeAudioData(buffer);
  return { samples: decoded.getChannelData(0), rate: decoded.sampleRate };
}

/** The turn's recording with the pre-roll in front, as a WAV blob; the recording as it is when it cannot be read
 *  (decode: ArrayBuffer -> {samples: Float32Array, rate}, as an AudioContext gives it). */
export async function withPreRoll(lead, blob, decode) {
  if (!lead || !lead.length) return blob;
  try {
    const { samples, rate } = await decode(await blob.arrayBuffer());
    return new Blob([wavOf(joinPcm(lead, toPcm16(samples, rate)))], { type: 'audio/wav' });
  } catch {
    return blob;
  } finally {
    lead.fill(0);
  }
}

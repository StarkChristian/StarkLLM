// The sound for live text (hooks/useLiveDictation.js): the microphone at the rate the sound card uses becomes 16 kHz
// mono PCM16 in frames of 100 ms, what the speech engine reads (backend/app/api/voice_live.py). It runs in the audio
// thread and keeps no more than one frame; nothing is written anywhere. Self-contained (no imports), so it is loaded as
// it is; Pcm16 is exported for the tests.

export const RATE = 16000;
export const FRAME = 1600; // 100 ms at 16 kHz

export class Pcm16 {
  constructor(inputRate, frame = FRAME) {
    this.rate = Math.max(RATE, Math.round(inputRate));
    this.frame = frame;
    this.out = new Int16Array(frame);
    this.used = 0;
    this.sum = 0;
    this.count = 0;
    // counted in whole samples, so no rounding error adds up over a long recording
    this.seen = 0;
    this.made = 0;
  }

  /** Takes float samples (-1..1); gives back the frames that are full. Each output sample is the mean of the input
   * samples it covers, which keeps the high sounds that 16 kHz cannot hold from folding back as noise. */
  push(samples) {
    const frames = [];
    for (let i = 0; i < samples.length; i += 1) {
      this.sum += samples[i];
      this.count += 1;
      this.seen += 1;
      if (this.seen * RATE < (this.made + 1) * this.rate) continue;
      this.made += 1;
      // one second made: exactly one second was read, and both counts start again (they stay small)
      if (this.made === RATE) { this.made = 0; this.seen = 0; }
      const value = Math.max(-1, Math.min(1, this.sum / this.count));
      this.sum = 0;
      this.count = 0;
      this.out[this.used] = Math.round(value * 32767);
      this.used += 1;
      if (this.used === this.frame) {
        frames.push(this.out.buffer);
        this.out = new Int16Array(this.frame);
        this.used = 0;
      }
    }
    return frames;
  }
}

if (typeof AudioWorkletProcessor !== 'undefined' && typeof registerProcessor === 'function') {
  class Pcm16Processor extends AudioWorkletProcessor {
    constructor() {
      super();
      this.pcm = new Pcm16(sampleRate); // eslint-disable-line no-undef -- a global of the audio thread
    }

    process(inputs) {
      const channel = inputs[0] && inputs[0][0];
      if (channel) for (const frame of this.pcm.push(channel)) this.port.postMessage(frame, [frame]);
      return true;
    }
  }
  registerProcessor('starkllm-pcm16', Pcm16Processor);
}

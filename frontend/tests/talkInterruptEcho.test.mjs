// Interrupting the answer by speaking, measured against the voice itself (utils/voiceEcho.js), tried on made-up sound:
// a voice-like signal (a low tone in syllables, with pauses) is turned into a WAV file as the engine sends it, played
// with a delay into a "microphone" with room noise, and sometimes a second, higher voice (the user) talks over it.
// Every 20 ms the microphone's loudness and the voice's loudness go to the detector, as in hooks/useTalkMode.js.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { wavEnvelope, createReference, createEchoDetector, UNKNOWN_LEVEL, FRAME_MS } from '../src/utils/voiceEcho.js';
import { createDetector, rmsOf } from '../src/utils/voiceLevel.js';

const RATE = 16000;
const PER = (RATE * FRAME_MS) / 1000;

function noise(seed) {           // the same "random" room every run
  let s = seed >>> 0;
  return () => { s = (1664525 * s + 1013904223) >>> 0; return s / 2 ** 32 - 0.5; };
}

/** A voice-like sound: a tone with three overtones, in syllables of 250 ms, sentences of `sentence` ms with `pause`
 *  ms between them; `loud(ms)` scales it over time. */
function voiceLike({ ms, f0, level, sentence = 1600, pause = 500, start = 0, loud = () => 1 }) {
  const out = new Float32Array(Math.round((ms * RATE) / 1000));
  for (let i = 0; i < out.length; i += 1) {
    const t = i / RATE;
    const at = t * 1000 - start;
    if (at < 0 || at % (sentence + pause) >= sentence) continue;
    const syllable = 0.35 + 0.65 * Math.sin(Math.PI * ((at % 250) / 250)) ** 2;   // vowels and consonants, no silence
    const tone = Math.sin(2 * Math.PI * f0 * t) + 0.5 * Math.sin(4 * Math.PI * f0 * t) + 0.3 * Math.sin(6 * Math.PI * f0 * t);
    out[i] = (level / 0.6) * syllable * tone * loud(at);
  }
  return out;
}

function wavBytes(samples, { channels = 1, float = false } = {}) {
  const step = float ? 4 : 2;
  const size = samples.length * channels * step;
  const view = new DataView(new ArrayBuffer(44 + size));
  const put = (at, text) => [...text].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  put(0, 'RIFF'); view.setUint32(4, 36 + size, true); put(8, 'WAVE');
  put(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, float ? 3 : 1, true); view.setUint16(22, channels, true);
  view.setUint32(24, RATE, true); view.setUint32(28, RATE * channels * step, true);
  view.setUint16(32, channels * step, true); view.setUint16(34, step * 8, true);
  put(36, 'data'); view.setUint32(40, size, true);
  samples.forEach((v, i) => {
    for (let c = 0; c < channels; c += 1) {
      const at = 44 + (i * channels + c) * step;
      if (float) view.setFloat32(at, v, true);
      else view.setInt16(at, Math.max(-32768, Math.min(32767, Math.round(v * 32767))), true);
    }
  });
  return view.buffer;
}

/** The answer starts to sound `first` ms after listening began (the first sentence is being made meanwhile); the
 *  speaker leaks `leak` x the voice into the microphone `delay` ms later. Returns when each detector fired (ms), or null. */
function run({ ms = 7000, first = 700, leak = 0.3, delay = 60, room = 0.004, user = null, voice = {}, endAt = null }) {
  const sound = voiceLike({ ms: ms - first, f0: 120, level: 0.2, ...voice });
  const levels = wavEnvelope(wavBytes(sound));
  const mic = new Float32Array(Math.round((ms * RATE) / 1000));
  const hiss = noise(7);
  const lag = Math.round(((first + delay) * RATE) / 1000);
  const played = endAt === null ? sound.length : Math.round(((endAt - first) * RATE) / 1000);
  for (let i = 0; i < mic.length; i += 1) {
    const j = i - lag;
    mic[i] = (j >= 0 && j < played ? leak * sound[j] : 0) + room * 3.4 * hiss();
  }
  if (user) {
    const talk = voiceLike({ ms, f0: 210, level: user.level, sentence: user.length ?? 2000, pause: 100000, start: user.at });
    for (let i = 0; i < mic.length; i += 1) mic[i] += talk[i];
  }
  const reference = createReference();
  const echo = createEchoDetector();
  const plain = createDetector();
  const fired = { echo: null, plain: null };
  let now = 0;
  for (let f = 0; f * PER < mic.length; f += 1) {
    const at = f * FRAME_MS;
    now = at;
    if (at === first) reference.play(levels, () => now - first);      // the voice's clock: ms played so far
    if (endAt !== null && at === endAt) reference.end(at);
    const level = rmsOf(mic.subarray(f * PER, (f + 1) * PER));
    if (fired.echo === null && echo.feed(level, reference.levelAt(at), at)) fired.echo = at;
    if (fired.plain === null && plain.feed(level, at)) fired.plain = at;
  }
  return fired;
}

test('the loudness of a WAV file every 20 ms: 16-bit and 32-bit float, one or two channels', () => {
  const tone = new Float32Array(RATE).map((_, i) => 0.5 * Math.sin((2 * Math.PI * 440 * i) / RATE));
  for (const shape of [{}, { channels: 2 }, { float: true }]) {
    const levels = wavEnvelope(wavBytes(tone, shape));
    assert.equal(levels.length, 50, JSON.stringify(shape));
    for (const level of levels) assert.ok(Math.abs(level - 0.5 / Math.SQRT2) < 0.01, `${JSON.stringify(shape)} ${level}`);
  }
  const silent = wavEnvelope(wavBytes(new Float32Array(1600)));
  assert.deepEqual([...silent], [0, 0, 0, 0, 0]);
});

test('what is no PCM WAV file gives no loudness (it then counts as one steady level)', () => {
  assert.equal(wavEnvelope(null), null);
  assert.equal(wavEnvelope(new ArrayBuffer(10)), null);
  assert.equal(wavEnvelope(new TextEncoder().encode('ID3'.padEnd(100, '\0')).buffer), null);   // an MP3
  const reference = createReference();
  reference.play(null, () => 500);
  assert.equal(reference.levelAt(0), UNKNOWN_LEVEL);
});

test('the voice heard now: the loudest of what just played, a short tail after it ends, then nothing', () => {
  const levels = new Float32Array(100);
  levels[10] = 0.5;                   // 200..220 ms
  const reference = createReference({ lagMs: 240 });
  assert.equal(reference.levelAt(0), 0);
  let played = 100;
  reference.play(levels, () => played);
  assert.equal(reference.levelAt(0), 0);
  played = 300;
  assert.equal(reference.levelAt(0), 0.5);
  played = 450;
  assert.equal(reference.levelAt(0), 0.5);
  played = 461;
  assert.equal(reference.levelAt(0), 0);
  levels[99] = 0.25;
  reference.end(5000);
  assert.equal(reference.levelAt(5100), 0.25);
  assert.equal(reference.levelAt(5300), 0);
});

test('the voice alone never interrupts itself: late first sound, louder later, slow speakers (wireless: 180 ms)', () => {
  const louder = { loud: (at) => (at > 2500 ? 2.5 : 1) };
  for (const leak of [0.05, 0.3, 1]) {
    for (const first of [0, 700, 1500]) {
      for (const delay of [20, 60, 180]) {
        const fired = run({ leak, first, delay, voice: louder });
        assert.equal(fired.echo, null, `leak ${leak}, first sound after ${first} ms, delay ${delay} ms`);
      }
    }
  }
});

test('the simple detector is fooled by a late first sound: what this replaces', () => {
  // it learns the room during the first 500 ms, which are silent while the first sentence is made
  assert.notEqual(run({ leak: 0.3, first: 700 }).plain, null);
});

test('the user talking over the voice interrupts it within 400 ms', () => {
  for (const leak of [0.05, 0.3]) {
    for (const at of [2000, 3100, 5200]) {
      const fired = run({ leak, user: { at, level: 0.2 } });
      assert.ok(fired.echo !== null, `leak ${leak}, user at ${at}`);
      assert.ok(fired.echo >= at && fired.echo - at <= 400, `leak ${leak}, user at ${at}: heard after ${fired.echo - at} ms`);
    }
  }
});

test('while the voice is silent (the next sentence is not ready yet) a softer word is heard too', () => {
  // the voice ends at 3000 ms; the user says something quiet at 3400 ms, softer than the voice would hide
  const fired = run({ leak: 0.3, endAt: 3000, user: { at: 3400, level: 0.04, length: 600 } });
  assert.ok(fired.echo !== null && fired.echo - 3400 <= 400, `heard after ${fired.echo === null ? 'never' : fired.echo - 3400} ms`);
  // the same soft word over the playing voice is under it and does not interrupt
  assert.equal(run({ leak: 0.3, user: { at: 3200, level: 0.04, length: 600 } }).echo, null);
});

test('a cough (100 ms) over the voice does not interrupt', () => {
  assert.equal(run({ leak: 0.3, user: { at: 3200, level: 0.4, length: 100 } }).echo, null);
});

test('the hook measures against StarkLLM\'s voice when it reads, and the voice stops in the same moment', () => {
  const hook = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
  // the loudness of every part is read from its WAV before it plays, and the clock is the sound's own
  assert.match(hook, /wavEnvelope\(await blob\.arrayBuffer\(\)/);
  assert.match(hook, /reference\.current\?\.play\(levels, \(\) => sound\.currentTime \* 1000\)/);
  assert.match(hook, /reference\.current = voice \? createReference\(\) : null;\s*go\('speaks'\);/);
  // the computer's own voice gives no sound to measure: the simple detector stays for it
  assert.match(hook, /ref \? m\.echo\.feed\(level, ref\.levelAt\(performance\.now\(\)\), at\) : m\.detector\.feed\(level, at\)/);
  // heard over the voice -> the turn's "interrupt-voice" -> silence(): the sound is paused at once, in the same tick
  const silence = hook.slice(hook.indexOf('const silence = () =>'), hook.indexOf('const discard'));
  assert.match(silence, /audio\.current\.pause\(\)/);
  assert.match(hook, /action === 'interrupt-voice'\) \{\s*interrupt\(\);/);
  assert.doesNotMatch(hook.slice(hook.indexOf('const startMonitor'), hook.indexOf('const closeMicrophone')), /MediaRecorder/);
});

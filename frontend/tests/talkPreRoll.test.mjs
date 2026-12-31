// The first words of a turn that interrupts the voice (utils/preRoll.js, hooks/useTalkMode.js): while the answer is
// read aloud, the last seconds of the microphone stay in memory, are put in front of the turn's recording when speech
// over the voice is heard, and are cleared otherwise. Measured on a Mac on 31 Dec: "Stop. Wait a moment, I have another
// question." was sent as "Another question." because the recording only started once the speech was recognised.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createPreRoll, decodeRecording, joinPcm, toPcm16, wavOf, withPreRoll, PRE_ROLL_SECONDS } from '../src/utils/preRoll.js';
import { wavEnvelope } from '../src/utils/voiceEcho.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const PRE_ROLL = fs.readFileSync(new URL('../src/utils/preRoll.js', import.meta.url), 'utf8');
const between = (from, to) => HOOK.slice(HOOK.indexOf(from), HOOK.indexOf(to, HOOK.indexOf(from)));
const counting = (from, n) => Int16Array.from({ length: n }, (_, i) => from + i);

test('the pre-roll keeps only the last seconds, oldest first, across the end of its ring', () => {
  const ring = createPreRoll(1, 10);       // ten samples
  ring.push(counting(0, 4));
  ring.push(counting(4, 4).buffer);         // as the worklet posts its frames
  assert.equal(ring.length, 8);
  ring.push(counting(8, 5));
  assert.equal(ring.length, 10);
  assert.deepEqual([...ring.take()], [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  ring.push(counting(100, 25));             // more than it holds at once: only the end
  assert.deepEqual([...ring.take()], [115, 116, 117, 118, 119, 120, 121, 122, 123, 124]);
  assert.equal(createPreRoll().capacity, PRE_ROLL_SECONDS * 16000);
});

test('taking or clearing the pre-roll leaves nothing of the sound in it', () => {
  const ring = createPreRoll(1, 10);
  ring.push(counting(1, 7));
  ring.take();
  assert.equal(ring.length, 0);
  assert.deepEqual([...ring.take()], [], 'taken once only');
  ring.push(counting(1, 7));
  ring.clear();
  assert.equal(ring.length, 0);
  assert.deepEqual([...ring.take()], []);
  // the samples themselves are zeroed, not only forgotten: a fresh push sees no old sound
  ring.push(counting(50, 2));
  assert.deepEqual([...ring.take()], [50, 51]);
});

test('the pre-roll is kept in memory only: nothing is stored or sent from it', () => {
  assert.doesNotMatch(PRE_ROLL, /localStorage|sessionStorage|indexedDB|caches\.|fetch\(|WebSocket|navigator\.|document\./);
});

test('the recording with the pre-roll in front is one 16 kHz WAV file, the lead first', async () => {
  const lead = counting(1, 1600);
  const blob = new Blob(['webm bytes'], { type: 'audio/webm' });
  const decoded = new Float32Array(48000 * 0.5).fill(0.5);       // half a second at 48 kHz
  const sound = await withPreRoll(lead, blob, async () => ({ samples: decoded, rate: 48000 }));
  assert.equal(sound.type, 'audio/wav');
  const bytes = await sound.arrayBuffer();
  const view = new DataView(bytes);
  assert.equal(view.getUint32(24, true), 16000);
  const samples = new Int16Array(bytes, 44);
  assert.equal(samples.length, 1600 + 8000);
  assert.deepEqual([...samples.slice(0, 3)], [1, 2, 3]);
  assert.equal(samples[1600], Math.round(0.5 * 32767));
  assert.ok(wavEnvelope(bytes), 'a WAV file the app itself can read');
  assert.ok(lead.every((v) => v === 0), 'the lead is zeroed once it is in the file');
});

test('a recording that cannot be read is sent as it is, and the lead is still cleared', async () => {
  const lead = counting(1, 10);
  const blob = new Blob(['x'], { type: 'audio/webm' });
  assert.equal(await withPreRoll(lead, blob, async () => { throw new Error('no decoder'); }), blob);
  assert.ok(lead.every((v) => v === 0));
  assert.equal(await withPreRoll(null, blob, async () => { throw new Error('not called'); }), blob);
  assert.equal(await withPreRoll(new Int16Array(0), blob, async () => { throw new Error('not called'); }), blob);
});

test('PCM helpers: any rate becomes 16 kHz with its last part, and two recordings join in order', async () => {
  assert.equal(toPcm16(new Float32Array(48000 + 30), 48000).length, 16000 + 10);
  assert.equal(toPcm16(new Float32Array(1000), 16000).length, 1000);
  assert.deepEqual([...joinPcm(Int16Array.from([1, 2]), Int16Array.from([3]))], [1, 2, 3]);
  const wav = wavOf(Int16Array.from([0, 1000, -1000]));
  assert.equal(wav.byteLength, 44 + 6);
  class Offline {
    constructor(channels, length, rate) { this.rate = rate; }
    async decodeAudioData() { return { sampleRate: this.rate, getChannelData: () => new Float32Array(4) }; }
  }
  assert.deepEqual(await decodeRecording(new ArrayBuffer(4), Offline), { samples: new Float32Array(4), rate: 16000 });
});

test('Talk fills the pre-roll while the voice plays, takes it at the handover and clears it otherwise', () => {
  const monitor = between('const startMonitor', 'const closeMicrophone');
  assert.match(monitor, /preRoll: createPreRoll\(\)/);
  assert.match(monitor, /keepPreRoll\(m, source\)/);
  assert.match(monitor, /new AudioWorkletNode\(m\.context, 'starkllm-pcm16'/);
  assert.match(monitor, /if \(monitor\.current === m && !m\.handedOver\) m\.preRoll\.push\(frame\.data\)/);
  assert.doesNotMatch(monitor, /MediaRecorder/, 'still no recorder while listening');
  // the voice ends, Talk closes or the turn ends: the monitor stops and its seconds are cleared
  assert.match(between('const stopMonitor', 'const startMonitor'), /m\.preRoll\.clear\(\)/);
  // speech over the voice: taken once, then the same microphone records
  assert.match(HOOK, /m\.handedOver = true; lead\.current = m\.preRoll\.take\(\); openMicrophone\(m\.stream\);/);
  // the recording ends: the lead goes in front of it, and is gone from the hook
  const stop = between('r.onstop = () => {', 'recorder.current = r;');
  assert.match(stop, /const first = lead\.current;[^\n]*\n\s*lead\.current = null;/);
  assert.match(stop, /withPreRoll\(first, blob, decodeRecording\)/);
  assert.match(stop, /if \(dropped\.current === turn\) writeDown\(sound\)/, 'a turn cancelled meanwhile is not sent');
  // a turn that is thrown away clears its lead too
  assert.match(between('const discard', 'const interrupt'), /dropped\.current \+= 1;\s*lead\.current\?\.fill\(0\);\s*lead\.current = null;/);
});

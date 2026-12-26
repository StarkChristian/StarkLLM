// Live text while dictating: committed words never change, the partial tail is replaced, languages without spaces stay
// without them, the setting is off until turned on, the ticket never goes into the address, and the microphone sound
// becomes 16 kHz PCM16 in frames of 100 ms.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { emptyLive, applyLive, liveParts, liveDirection, liveAddress, liveTextEnabled, setLiveTextEnabled,
  LIVE_TEXT_KEY } from '../src/utils/liveSegments.js';
import { Pcm16, FRAME } from '../src/audio/pcm-worklet.js';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const run = (events) => events.reduce(applyLive, emptyLive());

test('committed pieces stay as they were shown, and each partial replaces the one before', () => {
  let s = run([{ type: 'partial', seg: 0, text: 'Dear Mrs' }, { type: 'partial', seg: 0, text: 'Dear Mrs Becker,' }]);
  assert.deepEqual(liveParts(s), { committed: '', partial: 'Dear Mrs Becker,', gap: false });
  s = applyLive(s, { type: 'commit', seg: 0, text: 'Dear Mrs Becker,', space: true, lang: 'en' });
  s = applyLive(s, { type: 'partial', seg: 1, text: 'thank you' });
  assert.deepEqual(liveParts(s), { committed: 'Dear Mrs Becker,', partial: 'thank you', gap: true });
  s = applyLive(s, { type: 'commit', seg: 0, text: 'something else', space: true });
  assert.equal(liveParts(s).committed, 'Dear Mrs Becker,', 'a piece that came twice changes nothing');
  s = applyLive(s, { type: 'commit', seg: 1, text: 'thank you for your letter.', space: true });
  assert.deepEqual(liveParts(s), { committed: 'Dear Mrs Becker, thank you for your letter.', partial: '', gap: false });
  assert.equal(s.language, 'en');
});

test('Chinese and Japanese are joined without spaces, and a piece that starts inside a word joins it', () => {
  const zh = run([{ type: 'language', language: 'zh' }, { type: 'commit', seg: 0, text: '\u4f60\u597d', space: false },
    { type: 'commit', seg: 1, text: '\u4e16\u754c', space: true }, { type: 'partial', seg: 2, text: '\u3002' }]);
  assert.deepEqual(liveParts(zh), { committed: '\u4f60\u597d\u4e16\u754c', partial: '\u3002', gap: false });
  const de = run([{ type: 'commit', seg: 0, text: 'Bahn', space: true }, { type: 'commit', seg: 1, text: 'hof', space: false }]);
  assert.equal(liveParts(de).committed, 'Bahnhof');
});

test('lagging, errors and the end are kept for the page; unknown messages change nothing', () => {
  let s = run([{ type: 'partial', seg: 0, text: 'eins' }, { type: 'lagging' }]);
  assert.equal(s.lagging, true);
  s = applyLive(s, { type: 'partial', seg: 0, text: 'eins zwei' });
  assert.equal(s.lagging, false, 'a new partial shows the engine has caught up');
  assert.equal(applyLive(s, { type: 'error', code: 'no_model' }).error, 'no_model');
  assert.equal(applyLive(s, { type: 'error' }).error, 'failed');
  const done = applyLive(s, { type: 'done' });
  assert.equal(done.done, true);
  assert.equal(done.partial, '');
  assert.equal(applyLive(s, { type: 'something new' }), s);
  assert.equal(applyLive(s, null), s);
});

test('Persian and Arabic are shown right to left; other languages follow their own text', () => {
  assert.equal(liveDirection(run([{ type: 'language', language: 'fa' }])), 'rtl');
  assert.equal(liveDirection(run([{ type: 'commit', seg: 0, text: 'x', lang: 'ar' }])), 'rtl');
  assert.equal(liveDirection(run([{ type: 'language', language: 'de' }])), 'auto');
  assert.equal(liveDirection(emptyLive()), 'auto');
});

test('the live session goes to the engine that serves the page, and the ticket is never in the address', () => {
  assert.equal(liveAddress({ protocol: 'http:', host: 'localhost:5173' }, 'abc'), 'ws://localhost:5173/api/v1/voice/live/abc');
  assert.equal(liveAddress({ protocol: 'https:', host: 'example.test' }, 'a/b'), 'wss://example.test/api/v1/voice/live/a%2Fb');
  const hook = read('../src/hooks/useLiveDictation.js');
  assert.match(hook, /send\(JSON\.stringify\(\{ ticket/, 'the ticket is the first message');
  assert.doesNotMatch(hook, /liveAddress\([^)]*ticket/);
  assert.doesNotMatch(hook, /\?ticket=|ticket=\$\{/);
});

test('"Show the words while I speak" is off until the user turns it on', () => {
  const box = new Map();
  const storage = { getItem: (k) => (box.has(k) ? box.get(k) : null), setItem: (k, v) => box.set(k, v), removeItem: (k) => box.delete(k) };
  assert.equal(liveTextEnabled(storage), false);
  setLiveTextEnabled(true, storage);
  assert.equal(box.get(LIVE_TEXT_KEY), '1');
  assert.equal(liveTextEnabled(storage), true);
  setLiveTextEnabled(false, storage);
  assert.equal(liveTextEnabled(storage), false);
  const broken = { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); } };
  assert.equal(liveTextEnabled(broken), false);
  assert.doesNotThrow(() => setLiveTextEnabled(true, broken));
});

test('the microphone at 48 kHz becomes 16 kHz PCM16 in frames of 100 ms, each sample the mean of three', () => {
  const pcm = new Pcm16(48000);
  const second = Float32Array.from({ length: 48000 }, (_, i) => (i % 3 === 0 ? 0.3 : 0.6));
  const frames = pcm.push(second);
  assert.equal(frames.length, 10);
  const first = new Int16Array(frames[0]);
  assert.equal(first.length, FRAME);
  assert.equal(first[0], Math.round(0.5 * 32767));
  assert.equal(pcm.push(new Float32Array(3)).length, 0, 'an unfinished frame waits for more sound');
});

test('loud sound is clipped, 16 kHz passes as it is, and 44.1 kHz gives the right number of samples', () => {
  const loud = new Int16Array(new Pcm16(16000, 4).push(Float32Array.from([2, -2, 0.5, -0.5]))[0]);
  assert.deepEqual([...loud], [32767, -32767, Math.round(0.5 * 32767), Math.round(-0.5 * 32767)]);
  const cd = new Pcm16(44100);
  const frames = cd.push(new Float32Array(44100 * 2));
  assert.equal(frames.length, 20);
});

test('the worklet keeps no sound and registers only in the audio thread', () => {
  const worklet = read('../src/audio/pcm-worklet.js');
  assert.match(worklet, /typeof AudioWorkletProcessor !== 'undefined'/);
  assert.match(worklet, /registerProcessor\('starkllm-pcm16'/);
  assert.doesNotMatch(worklet, /^import /m, 'loaded as it is: no imports');
  assert.doesNotMatch(worklet, /indexedDB|localStorage|fetch\(/);
  assert.match(read('../src/hooks/useLiveDictation.js'), /pcm-worklet\.js\?url&no-inline'/, 'a file of its own, not a data: address');
});

test('the Docker web app hands the live text WebSocket on to the engine (nginx.conf)', () => {
  const conf = fs.readFileSync(new URL('../nginx.conf', import.meta.url), 'utf8');
  const block = conf.slice(conf.indexOf('location /api/v1/voice/live/ {'), conf.indexOf('}', conf.indexOf('location /api/v1/voice/live/ {')));
  assert.ok(block.length > 0, 'a location for the live text path');
  assert.match(block, /proxy_pass\s+http:\/\/backend:8000;/);
  assert.match(block, /proxy_http_version 1\.1;/);
  assert.match(block, /proxy_set_header\s+Upgrade\s+\$http_upgrade;/);
  assert.match(block, /proxy_set_header\s+Connection\s+"upgrade";/);
  assert.match(block, /proxy_set_header\s+Host\s+\$http_host;/, 'the engine accepts only this computer\'s own pages');
  const live = fs.readFileSync(new URL('../src/hooks/useLiveDictation.js', import.meta.url), 'utf8');
  assert.match(live, /\/api\/v1\/voice\/live\//, 'the page connects under that path');
});

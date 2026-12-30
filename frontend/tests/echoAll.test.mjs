// Interrupting by speaking over the system voice (docs/design/live-voice.md section 3.2): echo cancellation "all" is
// asked for where the microphone offers it and read back; without it, speaking does not interrupt the system voice by
// default (StarkLLM's own voice plays in the page and is not affected).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { cancelAllEcho, echoInEffect, interruptsVoice } from '../src/utils/voiceLevel.js';

const HOOK = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
const PANEL = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
const NAV = { mediaDevices: { getSupportedConstraints: () => ({ echoCancellation: true }) } };

// a microphone track as the browser gives it: what it offers, and what is in effect after asking
function track(offered, start) {
  const asked = [];
  let now = start;
  return {
    asked,
    getCapabilities: () => (offered === undefined ? {} : { echoCancellation: offered }),
    applyConstraints: async (c) => { asked.push(c); if (offered && offered.includes(c.echoCancellation)) now = c.echoCancellation; },
    getSettings: () => (now === undefined ? {} : { echoCancellation: now }),
  };
}

test('"all" offered: it is asked for and read back', async () => {
  const mic = track([true, false, 'all', 'remote-only'], true);
  assert.equal(await cancelAllEcho(mic), 'all');
  assert.equal(mic.asked.length, 1);
  assert.equal(mic.asked[0].echoCancellation, 'all');
  assert.equal(interruptsVoice({}, 'all', true, NAV), true, 'speaking interrupts the system voice');
  assert.equal(interruptsVoice({}, 'all', false, NAV), true);
});

test('only "true" offered: nothing more is asked, and speaking does not interrupt the system voice by default', async () => {
  const mic = track([true, false], true);
  assert.equal(await cancelAllEcho(mic), 'page');
  assert.equal(mic.asked.length, 0);
  assert.equal(interruptsVoice({}, 'page', true, NAV), false, 'the system voice would interrupt itself');
  assert.equal(interruptsVoice({}, 'page', false, NAV), true, "StarkLLM's own voice is not affected");
  assert.equal(interruptsVoice({ speak: true }, 'page', true, NAV), true, 'the user turned it on: that counts');
  assert.equal(echoInEffect(track([true], 'remote-only')), 'page');
});

test('no echo cancellation: "none", and the same rule; a track that cannot tell counts as none', async () => {
  const mic = track(undefined, undefined);
  assert.equal(await cancelAllEcho(mic), 'none');
  assert.equal(mic.asked.length, 0);
  assert.equal(interruptsVoice({}, 'none', true, NAV), false);
  assert.equal(interruptsVoice({ speak: false }, 'all', false, NAV), false, 'turned off by the user');
  const refusing = { ...track(['all'], false), applyConstraints: async () => { throw new Error('OverconstrainedError'); } };
  assert.equal(await cancelAllEcho(refusing), 'none');
  assert.equal(echoInEffect({}), 'none');
  assert.equal(interruptsVoice({}, 'all', true, { mediaDevices: { getSupportedConstraints: () => ({}) } }), false, 'no echo cancellation at all');
});

test('the monitor asks for "all", remembers the result and does not open the microphone when it would hear the system voice', () => {
  assert.match(HOOK, /echoMode\.current = track \? await cancelAllEcho\(track\) : 'none';/);
  assert.match(HOOK, /if \(echoMode\.current && !over\(echoMode\.current\)\) \{ setNotOver\(true\); return; \}/);
  assert.match(HOOK, /systemVoice\.current = !voice;\s*(?:reference\.current = voice \? createReference\(\) : null;\s*)?go\('speaks'\);/);
  assert.match(HOOK, /interruptsNow: speakingInterrupts\(settings\) && !notOver/);
  assert.match(PANEL, /step === 'speaking' && interruptsNow \? t\('Speaking… Speak or press to interrupt\.'\)/, 'the panel does not offer it then');
});

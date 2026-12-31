// 2.11, TinyASR speech packs: after a dictation the owner is offered the pack that writes the language better, once,
// with its size and the credits of the pack and its training data; nothing is fetched by itself.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { packKey, packOfferFrom, packDownload } from '../src/utils/speechPacks.js';
import { declineOffer } from '../src/utils/dictation.js';

const store = () => { const m = new Map(); return { getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) }; };
const CREDITS = [{ name: 'TinyASR', licence: 'Apache-2.0', link: 'https://x' },
  { name: 'YODAS v3', licence: 'CC BY 3.0', licence_link: 'https://creativecommons.org/licenses/by/3.0/', link: 'https://y' }];
const state = (pack = {}) => ({ can_manage: true, library: true, credits: CREDITS,
  packs: [{ pack: 'de', size: 35_400_000, here: false, download: { state: 'idle', error: '' }, ...pack }] });

test('the offer has the size in MB and the credits, for the owner only', () => {
  const offer = packOfferFrom({ pack: 'de', size: 1 }, state(), 'de', store());
  assert.deepEqual(offer, { pack: 'de', language: 'de', size_mb: 35, credits: CREDITS });
  assert.equal(packOfferFrom({ pack: 'de' }, { ...state(), can_manage: false }, 'de', store()), null);
  assert.equal(packOfferFrom({ pack: 'de' }, { ...state(), library: false }, 'de', store()), null);
});

test('no offer for a pack that is here, coming in, unknown or declined before', () => {
  assert.equal(packOfferFrom({ pack: 'de' }, state({ here: true }), 'de', store()), null);
  assert.equal(packOfferFrom({ pack: 'de' }, state({ download: { state: 'downloading' } }), 'de', store()), null);
  assert.equal(packOfferFrom({ pack: 'fa' }, state(), 'fa', store()), null);
  assert.equal(packOfferFrom(null, state(), 'de', store()), null);
  const s = store();
  declineOffer(packKey('de'), s);
  assert.equal(packOfferFrom({ pack: 'de' }, state(), 'de', s), null);
  assert.equal(packKey('de'), 'pack:de');   // not the same "no" as a speech model's
});

test('the download is followed until the pack is here or failed', () => {
  assert.equal(packDownload(state({ download: { state: 'downloading' } }), 'de'), 'running');
  assert.equal(packDownload(state({ here: true }), 'de'), 'done');
  assert.equal(packDownload(state({ download: { state: 'failed', error: 'checksum' } }), 'de'), 'failed');
  assert.equal(packDownload(state(), 'fa'), null);
});

test('dictation asks for the pack only when no speech model is offered, and the chip names the credits', () => {
  const hook = fs.readFileSync(new URL('../src/hooks/useDictation.js', import.meta.url), 'utf8');
  assert.match(hook, /if \(!modelOffer && body\.pack_offer\) considerPack\(body\.pack_offer, body\.language\)/);
  const pack = fs.readFileSync(new URL('../src/hooks/useSpeechPackOffer.js', import.meta.url), 'utf8');
  assert.match(pack, /\/api\/v1\/voice\/speech-packs\/\$\{encodeURIComponent\(shown\.pack\)\}\/install/);
  assert.match(pack, /if \(!accept\) \{ declineOffer\(packKey\(shown\.pack\)\); return; \}/);
  const text = fs.readFileSync(new URL('../src/components/PackOfferText.jsx', import.meta.url), 'utf8');
  assert.match(text, /<PackCredits credits=\{offer\.credits\} \/>/);
  const credits = fs.readFileSync(new URL('../src/components/PackCredits.jsx', import.meta.url), 'utf8');
  assert.match(credits, /c\.licence_link/);
  assert.match(credits, /href=\{c\.link\}/);
  const notes = fs.readFileSync(new URL('../src/components/DictationNotes.jsx', import.meta.url), 'utf8');
  assert.match(notes, /packOffer && !offer && !question/);
});

test('Talk offers the pack too, after a turn, when no speech model is offered', () => {
  const talk = fs.readFileSync(new URL('../src/hooks/useTalkMode.js', import.meta.url), 'utf8');
  assert.match(talk, /if \(body\.pack_offer && !modelOffer\.offer\) packOffer\.consider\(body\.pack_offer, body\.language\)/);
  const panel = fs.readFileSync(new URL('../src/components/TalkPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /packOffer\?\.packOffer && !modelOffer\?\.offer && step === 'idle'/);
  assert.match(panel, /<PackOfferText offer=\{packOffer\.packOffer\} \/>/);
});

test('Settings lists the packs with their credits, only where this StarkLLM can use them', () => {
  const list = fs.readFileSync(new URL('../src/components/SpeechPacks.jsx', import.meta.url), 'utf8');
  assert.match(list, /if \(!state\?\.library \|\| !state\.packs\?\.length\) return null;/);
  assert.match(list, /<PackCredits credits=\{state\.credits\} \/>/);
  assert.match(list, /state\.can_manage && \(/);
  const hook = fs.readFileSync(new URL('../src/hooks/useSpeechPacks.js', import.meta.url), 'utf8');
  assert.match(hook, /\/api\/v1\/voice\/speech-packs\/\$\{path\}/);
  const panel = fs.readFileSync(new URL('../src/components/DictationLanguages.jsx', import.meta.url), 'utf8');
  assert.match(panel, /<SpeechPacks token=\{token\} \/>/);
});

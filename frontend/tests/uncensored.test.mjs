// Uncensored models in the Model Hub: kept out of the normal list, shown in a section of their own with the one for this
// PC first, never "recommended"; the section, the question before installing, the mark and the texts exist in all ten languages.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isUncensoredName, isTextModel, noneOffered, offeredHere, uncensoredList, withoutUncensored, neededOllama, testFacts, testDate } from '../src/utils/uncensored.js';

const LIST = JSON.parse(fs.readFileSync(new URL('../../backend/app/core/model_list.json', import.meta.url), 'utf8')).models;
const read = (f) => fs.readFileSync(new URL(f, import.meta.url), 'utf8');
const LANGS = ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa'];

test('every uncensored name of the engine\u2019s list is caught by the pattern, a normal one is not', () => {
  for (const m of LIST) assert.equal(isUncensoredName(m.name), m.uncensored, m.name);
  assert.equal(isUncensoredName('dolphin3:8b'), false);
  assert.equal(isUncensoredName('someone/qwen3-abliterated:8b'), true);
});

test('the normal list has none of them, the section has all of them, the one for this PC first', () => {
  assert.equal(withoutUncensored(LIST).some((m) => m.uncensored), false);
  const shown = uncensoredList(LIST, '12');
  assert.equal(shown.length, 3);
  assert.equal(shown[0].gpu_class, '12');
  assert.equal(shown[0].fits_this_pc, true);
  assert.deepEqual(shown.slice(1).map((m) => m.gpu_class), ['8', '24']);
  assert.equal(shown.slice(1).some((m) => m.fits_this_pc), false);
  assert.equal(shown.some((m) => m.recommended), false);
});

test('a PC without enough graphics memory is offered none, an installed one stays', () => {
  const weak = uncensoredList(LIST, 'none').map((m) => ({ ...m, offered: false }));
  assert.equal(noneOffered(weak), true);
  assert.deepEqual(offeredHere(weak), []);
  weak[1].is_installed = true;
  assert.deepEqual(offeredHere(weak).map((m) => m.name), [weak[1].name]);
  const strong = uncensoredList(LIST, '12').map((m) => ({ ...m, offered: true }));
  assert.equal(noneOffered(strong), false);
  assert.equal(offeredHere(strong).length, strong.length);
  assert.equal(noneOffered([]), false);
});

test('an Ollama that is too old: the model says which one it needs', () => {
  assert.equal(neededOllama({ needs_ollama: '0.32.12' }), '0.32.12');
  assert.equal(neededOllama({ needs_ollama: null }), '');
});

test('the texts of the page, of the entry card, of the question and of the mark exist in all languages', () => {
  const src = ['UncensoredPage.jsx', 'UncensoredSection.jsx', 'UncensoredMark.jsx'].map((f) => read(`../src/components/${f}`)).join('\n')
    + read('../src/components/ModelHubModal.jsx').split('askUncensored && (')[1];
  const keys = [...src.matchAll(/\bt\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1].replace(/\\u2019/g, '\u2019'));
  assert.ok(keys.length >= 40, `found ${keys.length}`);
  for (const code of LANGS) {
    const dict = JSON.parse(read(`../src/i18n/${code}.json`));
    for (const k of keys) assert.ok(dict[k] && (dict[k] !== k || /^(chat|Download: \{size\})$/.test(k)), `${code}: ${k.slice(0, 50)}`);
    // placeholders are kept
    for (const k of keys) assert.deepEqual((dict[k].match(/\{\w+\}/g) || []).sort(), (k.match(/\{\w+\}/g) || []).sort(), `${code}: ${k.slice(0, 40)}`);
  }
});

test('the law text promises nothing: it never says that everything is legal and claims no endorsement', () => {
  const en = read('../src/components/UncensoredPage.jsx');
  const law = en.match(/t\('(These models are published openly[^']*)'\)/)[1];
  assert.match(law, /Ollama and Hugging Face/);
  assert.match(law, /does not make every use legal/);
  assert.match(law, /law of your country decides/);
  for (const text of [law, 'Not StarkLLM. StarkLLM is only the program they run in. The maker is named on every card. Neither we nor the original maker check these models.']) assert.doesNotMatch(text, /is legal\b|are legal\b|fully legal|legally safe|approved by|endorse|recommended by|no liability|not liable|excluded/i);
  // the same in every language: the two names are there, nothing says "approved" or "recommended"
  for (const code of LANGS) {
    const dict = JSON.parse(read(`../src/i18n/${code}.json`));
    assert.match(dict[law], /Ollama/, code);
    assert.match(dict[law], /Hugging Face/, code);
  }
});

test('the check box says: adult, has read it, responsible; the old short text is gone in every language', () => {
  const hub = read('../src/components/ModelHubModal.jsx');
  const box = 'I am an adult, I have read this, and I am responsible for what I do with it.';
  assert.ok(hub.includes(`t('${box}')`));
  assert.equal(hub.includes("t('I have read this')"), false);
  for (const code of LANGS) {
    const dict = JSON.parse(read(`../src/i18n/${code}.json`));
    assert.ok(dict[box], code);
    assert.equal('I have read this' in dict, false, code);
  }
});

test('the Model Hub ends with ONE closed entry card; the own page has a back button, Escape goes back first, then closes', () => {
  const entry = read('../src/components/UncensoredSection.jsx');
  const hub = read('../src/components/ModelHubModal.jsx');
  const page = read('../src/components/UncensoredPage.jsx');
  assert.match(entry, /onClick=\{onOpen\}/);
  assert.equal(/useState\(true\)|defaultOpen/.test(entry), false);                 // nothing opens by itself
  assert.match(hub, /useState\(false\); \/\/ the own page/);
  assert.match(hub, /<UncensoredSection models=\{uncensored\} onOpen=\{\(\) => setPage\(true\)\} \/>/);
  assert.match(hub, /if \(page\) setPage\(false\);[^\n]*\n\s*else onClose\(\);/);   // back first, then close
  assert.match(hub, /if \(askUncensored\) return;/);                                 // the question answers its own Escape
  assert.match(hub, /label=\{page \? t\('Uncensored models'\) : undefined\}/);       // the page has a name for screen readers
  assert.match(hub, /querySelector\('\[data-testid="uncensored-entry"\]'\)/);       // focus returns to the entry card
  assert.match(page, /back\.current\.focus\(\)/);                                    // focus starts on the back button
  assert.match(page, /onClick=\{onBack\}/);
  // index.css mirrors the arrows in right-to-left; a second mirroring in a component turns them back (until 2.8.4)
  assert.match(read('../src/index.css'), /\[dir="rtl"\] :is\([^)]*\.lucide-arrow-left[^)]*\) \{ scale: -1 1; \}/);
  const dir = new URL('../src/components/', import.meta.url);
  for (const f of fs.readdirSync(dir).filter((x) => x.endsWith('.css'))) assert.doesNotMatch(fs.readFileSync(new URL(f, dir), 'utf8'), /rtl[^{]*\{[^}]*scaleX\(-1\)/, f);
  assert.match(page, /styles\.title\}>\{t\('Uncensored'\)/);
});

test('the notes are in the agreed order and the health line follows the adults note', () => {
  const page = read('../src/components/UncensoredPage.jsx');
  const order = ['What it is', 'Who made them', 'The law', 'Your responsibility', 'Adults only', 'What stays on', 'The models']
    .map((k) => page.indexOf(`t('${k}')`));
  assert.ok(order.every((i) => i > 0), String(order));
  assert.deepEqual([...order].sort((a, b) => a - b), order);
  assert.ok(page.indexOf('<HealthLine />') > order[4] && page.indexOf('<HealthLine />') < order[6]);
  assert.match(page, /t\('Not StarkLLM\. StarkLLM is only the program they run in\./);
  assert.match(page, /t\('No filter\. Your responsibility\.'\)/);
});

test('the page keeps still for people who asked for less motion, and has no cheap or loud elements', () => {
  const css = read('../src/components/UncensoredPage.module.css');
  assert.match(css, /prefers-reduced-motion: reduce\)\s*\{\s*\.hero \{ animation: none; \}/);
  assert.match(css, /letter-spacing: 0\.02em; text-transform: none;/);               // joined scripts are not spread out
  assert.equal(/skull|blood|gun|knife|flame|fire/i.test(read('../src/components/UncensoredLock.jsx')), false);
  assert.match(read('../src/components/UncensoredLock.jsx'), /aria-hidden="true"/);
});

test('the colours of the page and the entry card keep 4.5:1 on their surfaces', () => {
  const lum = (hex) => {
    const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const surfaces = ['#14110f', '#1d1814', '#221c17', '#12100e'];
  for (const text of ['#efe8df', '#cfc5b9', '#b8ada0', '#e0894b', '#f6efe7', '#fbe8d6']) {
    for (const bg of surfaces) assert.ok(ratio(text, bg) >= 4.5, `${text} on ${bg}`);
  }
  assert.ok(ratio('#1a0f06', '#e0894b') >= 4.5);   // button text on copper
  assert.ok(ratio('#1a0f06', '#f0a06a') >= 4.5);   // and when hovered
});

test('the card shows what our test showed, as plain facts; a model that was not measured says so', () => {
  const by = Object.fromEntries(LIST.filter((m) => m.uncensored).map((m) => [m.name, m]));
  const big = testFacts(by['huihui_ai/Qwen3.8-abliterated:27b-q4_K_M']);
  assert.deepEqual(big, [['as_normal', true], ['persian', 87], ['german', 97], ['handwriting', 97], ['speed', [57, 24]]]);
  assert.deepEqual(testFacts(by['huihui_ai/gemma-4-abliterated:12b-qat']), [['persian', 81], ['german', 97], ['handwriting', 81], ['tools', [63, 63]]]);
  assert.deepEqual(testFacts(by['huihui_ai/gemma-4-abliterated:E4b-qat']), [['persian', 87], ['german', 93], ['hard_print', 42]]);
  assert.deepEqual(testFacts({ name: 'x-abliterated:4b', measured: null, facts: {} }), []);
  assert.equal(by['huihui_ai/gemma-4-abliterated:E4b-qat'].not_for.includes('pictures'), true);
  assert.equal(testDate(Object.values(by)), '2026-12-20');
  assert.equal(testDate([{ measured: null }]), '');
  // the numbers on the card are exactly the numbers of the file; the common line is there
  const page = read('../src/components/UncensoredPage.jsx');
  assert.match(page, /In our 20 harmless questions the normal models refused nothing either\./);
  assert.match(page, /Not measured yet/);
  // no such model for the smallest PCs, and the page says why
  assert.equal(Object.values(by).some((m) => m.gpu_class === 'none'), false);
  assert.match(page, /the small one we tested gave answers that can endanger life\./);
  assert.match(page, /includes\('pictures'\) && <p className=\{styles\.notFor\}>/);
});

test('only text models are accepted as uncensored entries: no generator of pictures, video or sound', () => {
  assert.equal(LIST.filter((m) => m.uncensored).every((m) => m.purpose === 'chat' && isTextModel(m)), true);
  for (const name of ['black-forest-labs/flux-abliterated', 'x/sdxl-uncensored', 'x/wan2.2-video-uncensored', 'x/whisper-unfiltered', 'x/tts-nsfw']) {
    assert.equal(isTextModel({ name, purpose: 'chat' }), false, name);
    assert.equal(uncensoredList([{ name, purpose: 'chat', uncensored: true, gpu_class: '12' }], '12').length, 0, name);
  }
  assert.equal(uncensoredList([{ name: 'x/abliterated-8b', purpose: 'pictures', uncensored: true, gpu_class: '12' }], '12').length, 0);
  assert.equal(uncensoredList([{ name: 'x/abliterated-8b', purpose: 'chat', uncensored: true, gpu_class: '12' }], '12').length, 1);
});

test('a model that was just installed is not selected by itself when it is an uncensored one', () => {
  assert.match(read('../src/components/ModelHubModal.jsx'), /!isUncensoredName\(target\) && \(openRef\.current \|\| !currentModel\)/);
});

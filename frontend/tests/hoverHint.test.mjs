// The hint of a button (components/HoverHint.jsx): where it stands, and that the icon buttons of the chat use it
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { hintPlace } from '../src/utils/hintPlace.js';

const read = (p) => fs.readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const view = { width: 1200, height: 800 };
const hint = { width: 260, height: 90 };
const button = (left, top, size = 36) => ({ left, top, right: left + size, bottom: top + size, width: size, height: size });

test('at the edge of the page the hint opens towards the page', () => {
  const right = hintPlace(button(1140, 100), hint, view, true);
  assert.equal(right.side, 'left');
  assert.ok(right.left + hint.width < 1140);
  const left = hintPlace(button(24, 100), hint, view, true); // Persian and Arabic
  assert.equal(left.side, 'right');
  assert.ok(left.left > 60);
});

test('the hint is always whole inside the window and its arrow points at the button', () => {
  for (const beside of [true, false]) for (const w of [320, 700, 1200]) for (const h of [220, 800]) for (let x = 0; x <= w - 36; x += 28) for (let y = 0; y <= h - 36; y += 23) {
    const b = button(x, y); const p = hintPlace(b, { width: Math.min(260, w - 16), height: 90 }, { width: w, height: h }, beside);
    assert.ok(p.left >= 8 && p.left + Math.min(260, w - 16) <= w - 8 + 0.01, `${beside} ${w} ${x}`);
    if (p.side !== 'bottom' || h > 300) assert.ok(p.top >= 0 && p.top + 90 <= h, `${beside} ${h} ${y} ${p.side}`);
    assert.ok(p.arrow >= 14);
  }
  assert.equal(hintPlace(button(500, 400), hint, view, false).side, 'top');
  assert.equal(hintPlace(button(500, 10), hint, view, false).side, 'bottom');
});

test('the icon buttons of the chat and of the sidebar footer explain themselves, without a second text of the browser', () => {
  const area = read('components/ChatArea.jsx');
  for (const [from, to, n] of [['<div className={styles.exportFloating}', '<h1 className="sr-only">', 4], ['<div className={styles.messageActions}>', '<div className={styles.metaRow}', 9]]) {
    const part = area.slice(area.indexOf(from), area.indexOf(to, area.indexOf(from)));
    assert.equal(part.split('<HintButton').length - 1, n);
    assert.doesNotMatch(part, /\btitle=/);
    assert.doesNotMatch(part, /<button (?!role="menuitem")/);
    if (n === 4) assert.equal((part.match(/ text=\{t\('/g) || []).length, 4, 'each of the round buttons has its sentence');
  }
  const footer = read('components/Sidebar.jsx').split('<div className={styles.footerActions}')[1];
  assert.equal(footer.split('<HintButton').length - 1, 4);
  assert.doesNotMatch(footer, /\btitle=/);
  assert.match(read('components/ChatMemory.jsx'), /<HintButton beside className=\{`\$\{styles\.meter\}/);
  assert.match(read('components/ChatDots.jsx'), /<HintButton beside data-question-list/);
  const self = read('components/HoverHint.jsx');
  // a button that had its own onPointerEnter or onFocus keeps it (the record button looks for the speech model)
  assert.match(self, /if \(onPointerEnter\) onPointerEnter\(e\);/);
  assert.match(self, /if \(onFocus\) onFocus\(e\);/);
  assert.match(self, /role="tooltip"/);
  // the sentence is the description while it is shown; a description the caller gives stays next to it
  assert.match(self, /aria-describedby=\{\[rest\['aria-describedby'\], anchor && text \? id : null\]\.filter\(Boolean\)\.join\(' '\) \|\| undefined\}/);
  assert.doesNotMatch(self, /title=/);
});

test('the buttons of the message box explain themselves: the two switches, the gear, talk, record, stop and send', () => {
  const bar = read('components/InputBar.jsx');
  const row = bar.slice(bar.indexOf('<div className={styles.boxRow}>'), bar.indexOf('what a mode or a source that is on does'));
  assert.equal(row.split('<HintButton').length - 1, 8);
  assert.doesNotMatch(row, /<button\b/);
  // one text of the browser is left: a switched-off button gets no pointer events, so it says why it is off
  assert.deepEqual(row.match(/\btitle=\{[^}]*\}/g), ['title={offline ? webOff.reason : undefined}']);
  const sentences = [...row.matchAll(/ text=\{(?:isRecording \? undefined : )?t\('([^']+)'\)\}/g)].map((m) => m[1]);
  assert.equal(sentences.length, 6, 'both switches, talk, record, stop and send say in one sentence what they do');
  assert.match(row, /name=\{t\('Configure Workspace Knowledge Base filters'\)\}\s+text=\{kbScope\.text\}/);
  assert.match(row, /onPointerEnter=\{lookForModel\} onFocus=\{lookForModel\} onClick=\{toggleRecording\}/);
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const cat = JSON.parse(read(`i18n/${lang}.json`));
    for (const k of sentences) assert.ok(cat[k] && cat[k] !== k, `${lang}: ${k}`);
    // the sentence about web search says that the question leaves the PC, in every language
    assert.ok(cat[sentences.find((k) => k.includes('search service'))].split(/[.。]/).filter((x) => x.trim()).length >= 2, lang);
  }
});

test('the "+" of the message box and the × of the mode chips explain themselves, and the menu takes the place of the hint', () => {
  const plus = read('components/AddMenu.jsx');
  const chips = read('components/ModeChips.jsx');
  const sentences = [...plus.matchAll(/ text=\{t\('([^']+)'\)\}/g), ...chips.matchAll(/\{off\(t\('[^']+'\), [^\n]*?, t\('([^']+)'\)\)\}/g)].map((m) => m[1]);
  assert.equal(sentences.length, 4, 'the "+", and the × of web task, compare and terminal');
  assert.doesNotMatch(chips, /<button\b/);
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const cat = JSON.parse(read(`i18n/${lang}.json`));
    for (const k of sentences) assert.ok(cat[k] && cat[k] !== k, `${lang}: ${k}`);
  }
  const self = read('components/HoverHint.jsx');
  assert.match(self, /const expanded = rest\['aria-expanded'\] === true;\n  useEffect\(\(\) => \{ if \(expanded\) close\(\); \}, \[expanded, close\]\);/);
});

// Whether a terminal command runs walled off: the mark on its cards and the wall's own output lines
// (components/WallMark.jsx; desktop/terminal-box.js, desktop/terminal-core.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const LANGS = ['ar', 'de', 'es', 'fa', 'fr', 'hi', 'id', 'it', 'ja', 'pt', 'ru', 'tr', 'zh'];

test('four marks, each with its hint; no mark while the wall is switched off (walled absent)', () => {
  const w = src('components/WallMark.jsx');
  assert.match(w, /if \(!x \|\| typeof x\.walled !== 'boolean'\) return null;/);
  const texts = [...w.matchAll(/\bt\('([^']+)'\)/g)].map((m) => m[1]);
  assert.equal(texts.length, 11, 'four marks, four hints, the Windows settings line, two output lines');
  // the Windows wall with the internet adds one line
  assert.match(w, /also: x\.settings === true \? t\('With the internet, this command can also read Windows settings and your environment variables\.'\) : '' \}/);
  // a command this computer could wall off but that cannot run in the wall (Windows: not one plain program call)
  assert.match(w, /if \(!x\.walled && x\.outside === true\) return \{ mark: t\('Not walled off: runs with your full rights'\), hint: t\('This command runs with your full rights, outside the closed box\.'\) \};/);
  assert.deepEqual(texts.slice(2, 4), ['Not walled off on this computer',
    'This computer cannot wall off commands. The command can reach your other files and the internet, like a program you start yourself.']);
  assert.match(w, /return x\.network\r?\n\s+\? \{ mark: t\('Runs walled off: only this folder, with internet'\)/);
  // the words: walled off, never a promise of safety
  for (const s of texts) assert.doesNotMatch(s, /\b(safe|secure|protected)\b/i, s);
});

test('the wall\'s own output lines are keys: the timeout and the wall that could not be set up', () => {
  const w = src('components/WallMark.jsx');
  assert.match(w, /if \(note === 'timeout'\) return <p className=\{styles\.warn\}>\{t\('The command was stopped: it ran too long\.'\)\}<\/p>;/);
  assert.match(w, /if \(note === 'box'\) return <p className=\{styles\.warn\}>\{t\('The command did not start: the wall around it could not be set up\. Nothing was run\.'\)\}<\/p>;/);
});

test('the question card and the step of a command show the mark; the step shows the wall\'s line', () => {
  const card = src('components/WebTaskCard.jsx');
  // the mark follows the command and its parts, before the warnings
  assert.match(card, /<pre className=\{styles\.command\}>\{x\.shown \|\| ask\.text\}<\/pre>[\s\S]{0,700}?<\/ol>\r?\n\s+<\/>\r?\n\s+\)\}\r?\n\s+<WallMark extra=\{x\} \/>\r?\n\s+\{x\.network && <p className=\{styles\.warn\}>/);
  assert.match(card, /<WallMark extra=\{x\} \/>\r?\n\s+\{x\.output \? <pre>\{x\.output\}<\/pre> : null\}\r?\n\s+<WallNote note=\{x\.note\} \/>/);
});

test('every text is translated, and Persian uses the plain word for computer', () => {
  const texts = [...src('components/WallMark.jsx').matchAll(/\bt\('([^']+)'\)/g)].map((m) => m[1]);
  for (const code of LANGS) {
    const d = JSON.parse(src(`i18n/${code}.json`));
    for (const s of texts) assert.ok(d[s] && d[s] !== s, `${code}: ${s}`);
  }
  const fa = JSON.parse(src('i18n/fa.json'));
  const word = '\u0631\u0627\u06cc\u0627\u0646\u0647';
  assert.ok(fa['Not walled off on this computer'].includes(word));
  for (const s of texts) assert.ok(!fa[s].includes(`${word}\u0654`) && !fa[s].includes(`${word}\u200c\u06cc`), s);
});

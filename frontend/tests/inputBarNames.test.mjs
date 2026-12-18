// Narrator test: every button of the chat input bar has an accessible name (aria-label or visible text, from i18n in
// all ten languages) and the on/off switches say their state (role="switch", aria-checked; chat page F, issue #575).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const FILES = ['../src/components/InputBar.jsx', '../src/components/AddMenu.jsx', '../src/components/ModeChips.jsx'];

function buttons(src) {
  const out = [];
  const re = /<button\b([\s\S]*?)>([\s\S]*?)<\/button>/g;
  let m;
  while ((m = re.exec(src))) out.push({ attrs: m[1], body: m[2] });
  return out;
}

test('every button has an aria-label or visible translated text', () => {
  for (const f of FILES) {
    const list = buttons(read(f));
    assert.ok(list.length >= 1, f);
    for (const b of list.filter((x) => !/role="menuitem"/.test(x.attrs))) { // menu items are named by their text (ITEMS)
      const named = /aria-label=\{/.test(b.attrs) || /aria-labelledby=\{/.test(b.attrs) || /\{[^}]*\bt\(/.test(b.body) || /\bt\(/.test(b.body);
      assert.ok(named, `${f}: a button without a name: ${b.attrs.replace(/\s+/g, ' ').slice(0, 120)}`);
    }
  }
});

test('send, microphone, attach and stop buttons carry a translated aria-label', () => {
  const bar = read(FILES[0]);
  for (const k of ['Send message', 'Stop generating', 'Record voice message']) assert.ok(bar.includes(`aria-label={t('${k}')}`) || bar.includes(`aria-label={isRecording ? t('Stop recording') : t('${k}')}`), k);
  assert.ok(read(FILES[1]).includes("aria-label={buttonName}"));
  // the × of each mode chip says what it turns off
  const chips = read(FILES[2]);
  for (const k of ['Turn off web task', 'Turn comparing off', 'Stop comparing', 'Stop using this folder']) assert.ok(chips.includes(`off(t('${k}')`), k);
});

test('the two source switches say on or off with role="switch" and aria-checked; their words never change', () => {
  const bar = read(FILES[0]);
  const toggles = buttons(bar).filter((b) => /onClick=\{(onToggleKb|onToggleWebSearch)\}/.test(b.attrs));
  assert.equal(toggles.length, 2); // knowledge base, web search
  for (const b of toggles) {
    assert.match(b.attrs, /role="switch"/);
    assert.match(b.attrs, /aria-checked=\{Boolean\((useKb|useWebSearch)\)\}/);
    assert.doesNotMatch(b.body, /\? t\(/, 'the label is the same on and off');
  }
  assert.doesNotMatch(bar, /aria-pressed/);
});

test('every aria-label text is translated in all nine other languages', () => {
  const keys = new Set();
  for (const f of FILES) for (const m of read(f).matchAll(/aria-label=\{[^}]*?\}/g)) for (const k of m[0].matchAll(/t\('([^']+)'\)/g)) keys.add(k[1]);
  for (const m of read(FILES[2]).matchAll(/off\(t\('([^']+)'\)/g)) keys.add(m[1]); // the × of the mode chips
  for (const m of read(FILES[1]).matchAll(/buttonName = [^;]*/g)) for (const k of m[0].matchAll(/t\('([^']+)'\)/g)) keys.add(k[1]);
  assert.ok(keys.size >= 8);
  for (const lang of ['ar', 'de', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']) {
    const cat = JSON.parse(read(`../src/i18n/${lang}.json`));
    for (const k of keys) assert.ok(cat[k] && cat[k].length > 0, `${lang}: ${k}`);
  }
});

// Every on/off switch of the app is mirrored in right-to-left languages in the same way: the knob rests at the inline
// start when off (the right in Arabic and Persian) and moves to the inline end when on, as the switches of Windows,
// Android and iOS do in these languages. One switch placed with left/right, or moved with translateX without a rule for
// right-to-left, would show "off" on the other side than its neighbours (measured in Chromium for the message box: off
// 3 px from the left in English, 15 px in Arabic, for both switches).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'components');
const KNOB = /(knob|thumb)\b|\.switch(On)?\s+span\b/i;

/** The rules of a style sheet whose selector names the knob of a switch: [{ selector, body }]. */
function knobRules(css) {
  const out = [];
  const plain = css.replace(/\/\*[\s\S]*?\*\//g, '');
  for (const m of plain.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const selector = m[1].trim();
    if (KNOB.test(selector) && !selector.includes('::-webkit') && !selector.includes('scrollbar')) out.push({ selector, body: m[2] });
  }
  return out;
}

const files = fs.readdirSync(DIR).filter((f) => f.endsWith('.css'));
const found = files.flatMap((f) => knobRules(fs.readFileSync(path.join(DIR, f), 'utf8')).map((r) => ({ file: f, ...r })));

test('the switches of the app are found', () => {
  for (const f of ['InputBar.module.css', 'Settings.module.css', 'SettingsParts.module.css', 'PrivacyPanel.module.css', 'OtherAppsPanel.module.css']) {
    assert.ok(found.some((r) => r.file === f), `${f}: no knob rule found`);
  }
});

test('no knob is placed with left or right', () => {
  for (const r of found) {
    assert.doesNotMatch(r.body, /(^|[;\s])(left|right|margin-left|margin-right)\s*:/, `${r.file}: ${r.selector}`);
  }
});

test('a knob that rests somewhere rests at the inline start', () => {
  const placed = found.filter((r) => /position\s*:\s*absolute/.test(r.body));
  assert.ok(placed.length >= 5);
  for (const r of placed) assert.match(r.body, /inset-inline-start\s*:/, `${r.file}: ${r.selector}`);
});

test('a knob moved with translateX moves the other way in right-to-left', () => {
  for (const r of found.filter((x) => /translateX\(/.test(x.body) && !/dir="rtl"/.test(x.selector))) {
    const px = Number(r.body.match(/translateX\((-?[\d.]+)px\)/)?.[1]);
    const mirror = found.find((x) => x.file === r.file && /dir="rtl"/.test(x.selector) && x.selector.endsWith(r.selector));
    assert.ok(mirror, `${r.file}: ${r.selector} has no [dir="rtl"] rule`);
    assert.equal(Number(mirror.body.match(/translateX\((-?[\d.]+)px\)/)?.[1]), -px, `${r.file}: ${r.selector}`);
  }
});

test('the two switches of the message box are one component style: same track, same knob', () => {
  const jsx = fs.readFileSync(path.join(DIR, 'InputBar.jsx'), 'utf8');
  const switches = jsx.match(/role="switch"[\s\S]*?<\/HintButton>/g) || [];
  assert.equal(switches.length, 2);
  for (const s of switches) {
    assert.match(s, /className=\{styles\.switch\}/);
    assert.match(s, /<span className=\{styles\.track\} aria-hidden="true"><span className=\{styles\.knob\} \/><\/span>/);
    assert.doesNotMatch(s, /\bdir=/);
  }
});

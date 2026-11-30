// 2.7.0 rc7, layout 55: (1) the start page ran over the switches above the message box and took their clicks;
// (2) with Web task, Terminal and the Compare picker on, the picker and its × left the window and the hints were
// squeezed into narrow columns. The rules that keep both fixed (checked in a browser with
// scenario-test/work/layout55/shots.mjs at 1424x881, 1280x800 and 1024x768, en/fa/ar).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const comp = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'components');
const rule = (file, cls) => {
  const css = fs.readFileSync(path.join(comp, file), 'utf8');
  const m = css.match(new RegExp(`(^|\\n)\\.${cls}\\s*\\{([^}]*)\\}`));
  assert.ok(m, `.${cls} in ${file}`);
  return Object.fromEntries(m[2].split(';').map((d) => d.replace(/\/\*[\s\S]*?\*\//g, '').trim()).filter(Boolean).map((d) => {
    const i = d.indexOf(':');
    return [d.slice(0, i).trim(), d.slice(i + 1).trim()];
  }));
};

test('the start page scrolls in its own area and never grows over the message box', () => {
  const w = rule('ChatArea.module.css', 'welcomeContainer');
  assert.equal(w['min-height'], '0');
  assert.equal(w['overflow-y'], 'auto');
  assert.equal(w['justify-content'], 'safe center', 'centred only while it fits, so its top is never cut off');
  assert.equal(w.margin, undefined, 'margin: auto made it grow to its content');
});

test('the switches above the message box wrap and lie above anything that scrolls', () => {
  const t = rule('InputBar.module.css', 'toolbar');
  assert.equal(t['flex-wrap'], 'wrap');
  assert.equal(t['min-width'], '0');
  assert.equal(t.position, 'relative');
  assert.ok(Number(t['z-index']) >= 1);
  const chip = rule('InputBar.module.css', 'kbToggle');
  assert.equal(chip['max-width'], '100%');
});

test('the hints go below the switches at full width', () => {
  const n = rule('InputBar.module.css', 'onlineNote');
  assert.equal(n.order, '1');
  assert.match(n.flex, /100%$/);
});

test('the Compare picker is one unit that stays inside the row', () => {
  const p = rule('InputBar.module.css', 'comparePicker');
  assert.equal(p['max-width'], '100%');
  const jsx = fs.readFileSync(path.join(comp, 'InputBar.jsx'), 'utf8');
  assert.match(jsx, /className=\{styles\.comparePicker\}/);
  assert.match(jsx, /<span className=\{styles\.chipText\}>\{t\('Terminal ON: \{folder\}'/);
});

// Settings > Phone: the pairing QR code is drawn large enough for a phone camera (at least 8 pixels per square), keeps
// its quiet zone and sits on a white surround, also in the dark theme. On 31 Dec 2026 a tablet needed minutes to read
// the old fixed 320-pixel code (about 5 pixels per square with away mode on).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { qrLayout, QR_MODULE_PX, QR_QUIET, QR_SURROUND_PX } from '../src/utils/qrLayout.js';

const read = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test('every pairing code gets at least 8 whole pixels per square and a 4-square quiet zone', () => {
  for (const n of [41, 45, 53, 57]) {   // without the relay id, with it, and room to grow
    const l = qrLayout(n);
    assert.equal(l.side, n + 2 * QR_QUIET);
    assert.ok(Number.isInteger(l.modulePx) && l.modulePx >= 8, `${n}: ${l.modulePx} px per square`);
    assert.equal(l.px, l.side * l.modulePx, 'whole pixels per square');
    assert.ok(l.quiet >= 4);
    assert.ok(l.surround >= 16, 'white around the quiet zone');
  }
  assert.equal(qrLayout(53).px, 61 * QR_MODULE_PX);
  assert.ok(QR_SURROUND_PX >= 16);
});

test('a missing or odd size draws nothing larger than the quiet zone', () => {
  for (const bad of [undefined, null, -3, 2.5, '53']) assert.equal(qrLayout(bad).side, 2 * QR_QUIET, String(bad));
});

test('Settings > Phone draws the code with this layout, on white, and lets a narrow window scale it down', () => {
  const src = read('components/PhoneSettings.jsx');
  const fn = src.slice(src.indexOf('function QrSquares'), src.indexOf('export default function PhoneSettings'));
  assert.match(fn, /qrLayout\(n\)/);
  assert.doesNotMatch(fn, /width=\{320\}|height=\{320\}/, 'no fixed small size');
  assert.match(fn, /width=\{px\} height=\{px\}/);
  assert.match(fn, /background: '#fff', padding: surround/, 'white surround');
  assert.match(fn, /maxWidth: '100%'/);
  assert.match(fn, /x=\{x \+ quiet\} y=\{y \+ quiet\}/);
  assert.match(fn, /shapeRendering="crispEdges"/);
});

// SHA256SUMS of a release gets the line of the Mac disk image (build/join-sums.js, docs/mac-release-page.md).
const test = require('node:test');
const assert = require('node:assert');
const { joinSums } = require('../build/join-sums');

const A = 'a'.repeat(64);
const B = 'b'.repeat(64);
const C = 'c'.repeat(64);
const D = 'd'.repeat(64);
const WIN = `${A}  StarkLLM-v2.9.0-Setup.exe\n${B}  StarkLLM-v2.9.0-Setup.exe.blockmap\n${C}  latest.yml\n`;
const MAC = `${D}  StarkLLM-v2.9.0-mac-arm64.dmg\n${'e'.repeat(64)}  StarkLLM-v2.9.0-mac-arm64.zip\n`;

test('the dmg line is added, the zip line is not', () => {
  const out = joinSums(WIN, MAC);
  assert.strictEqual(out, `${WIN}${D}  StarkLLM-v2.9.0-mac-arm64.dmg\n`);
  assert.ok(!out.includes('.zip'));
});

test('joining twice changes nothing', () => {
  const once = joinSums(WIN, MAC);
  assert.strictEqual(joinSums(once, MAC), once);
});

test('upper-case hex, binary marker and CRLF from shasum are read', () => {
  const out = joinSums(WIN.replace(/\n/g, '\r\n'), `${D.toUpperCase()} *StarkLLM-v2.9.0-mac-arm64.dmg\r\n`);
  assert.ok(out.endsWith(`${D}  StarkLLM-v2.9.0-mac-arm64.dmg\n`));
});

test('no dmg line, a broken line or another value for the dmg stops it', () => {
  assert.throws(() => joinSums(WIN, `${'e'.repeat(64)}  StarkLLM-v2.9.0-mac-arm64.zip\n`), /no line for a \.dmg/);
  assert.throws(() => joinSums(WIN, 'not a sum  x.dmg\n'), /not a checksum line/);
  assert.throws(() => joinSums(`${WIN}${A}  StarkLLM-v2.9.0-mac-arm64.dmg\n`, MAC), /another value/);
});

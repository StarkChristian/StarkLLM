import test from 'node:test';
import assert from 'node:assert/strict';
import { isMac, keyName, shortcutText } from '../src/utils/shortcuts.js';

const CMD = String.fromCodePoint(0x2318);

test('a Mac is told from the other computers, also without userAgentData', () => {
  assert.equal(isMac({ platform: 'MacIntel' }), true);
  assert.equal(isMac({ platform: 'Win32', userAgentData: { platform: 'Windows' } }), false);
  assert.equal(isMac({ platform: 'MacIntel', userAgentData: { platform: 'macOS' } }), true);
  for (const platform of ['Win32', 'Linux x86_64', 'iPhone', '']) assert.equal(isMac({ platform }), false, platform);
  assert.equal(isMac(null), false);
});

test('shortcuts are written with the key of the keyboard', () => {
  assert.equal(keyName('Ctrl', true), CMD);
  assert.equal(keyName('Ctrl', false), 'Ctrl');
  assert.equal(keyName('Shift', true), 'Shift');
  assert.equal(shortcutText('Global Search (Ctrl+K)', true), `Global Search (${CMD}K)`);
  assert.equal(shortcutText('(Strg+K)', true), `(${CMD}K)`);
  assert.equal(shortcutText('(Strg+K)', false), '(Strg+K)');
});

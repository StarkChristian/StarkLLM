// Settings > Phone on a Public network: one button opens the Windows network settings, and nothing else
// (network-settings.js). The address is fixed in the desktop app; what the page sends is ignored.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { networkSettingsAddress, openNetworkSettings, register } = require('../network-settings');

test('on Windows the Network & internet page of the Settings app is opened', async () => {
  const opened = [];
  assert.deepEqual(await openNetworkSettings({ platform: 'win32', openExternal: async (u) => opened.push(u) }), { ok: true });
  assert.deepEqual(opened, ['ms-settings:network-status']);
});

test('other systems have no such setting: nothing is opened', async () => {
  for (const platform of ['darwin', 'linux']) {
    const opened = [];
    assert.equal(networkSettingsAddress(platform), null);
    assert.deepEqual(await openNetworkSettings({ platform, openExternal: async (u) => opened.push(u) }), { error: 'not-available' });
    assert.deepEqual(opened, []);
  }
});

test('the handler goes through the page check and ignores what the page sends', async () => {
  const handlers = {};
  const opened = [];
  const checked = [];
  const allowed = (fn) => async (event, ...args) => { checked.push(event); return fn(...args); };
  register({ ipcMain: { handle: (name, fn) => { handlers[name] = fn; } }, allowed, platform: 'win32', openExternal: async (u) => opened.push(u) });
  assert.deepEqual(Object.keys(handlers), ['phone:open-network-settings']);
  await handlers['phone:open-network-settings']({ sender: 'page' }, 'https://example.invalid/', 'file:///C:/x.exe');
  assert.deepEqual(opened, ['ms-settings:network-status']);
  assert.equal(checked.length, 1);
});

test('the desktop app registers it, and the page bridge offers it without arguments', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  assert.match(main, /require\('\.\/network-settings'\)\.register\(\{ ipcMain, allowed, openExternal: \(u\) => shell\.openExternal\(u\) \}\)/);
  assert.match(preload, /openNetworkSettings: \(\) => ipcRenderer\.invoke\('phone:open-network-settings'\)/);
});

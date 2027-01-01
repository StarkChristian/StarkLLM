'use strict';

// Settings > Phone: when Windows marks the home network as Public, the phone link does not listen there
// (home-listen.js, net-profile.js), and the page offers to open the Windows network settings, where the user can set
// the network to Private. This only opens that page of Windows: it changes nothing. The address is fixed here; the
// page cannot pass one. Other systems have no such setting, so nothing is opened there.

const ADDRESS = { win32: 'ms-settings:network-status' };   // Settings > Network & internet

function networkSettingsAddress(platform = process.platform) {
  return ADDRESS[platform] || null;
}

async function openNetworkSettings({ platform = process.platform, openExternal }) {
  const address = networkSettingsAddress(platform);
  if (!address) return { error: 'not-available' };
  await openExternal(address);
  return { ok: true };
}

// the IPC handler of the page (preload.js phoneLink.openNetworkSettings); arguments from the page are ignored
function register({ ipcMain, allowed, openExternal, platform = process.platform }) {
  ipcMain.handle('phone:open-network-settings', allowed(() => openNetworkSettings({ platform, openExternal })));
}

module.exports = { networkSettingsAddress, openNetworkSettings, register };

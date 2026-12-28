'use strict';

// Windows tells for each network whether it is Private (home, work) or Public (a café, a station). The phone link
// does not listen on adapters of a Public network (home-listen.js). Other systems have no such setting: null.
// Reads only; changes nothing and sends nothing over the network.

const { execFile } = require('child_process');
const { system32 } = require('./programs');

const COMMAND = 'Get-NetConnectionProfile | Select-Object InterfaceAlias,NetworkCategory | ConvertTo-Json -Compress';

// The names of the adapters on a Public network (as os.networkInterfaces() names them), or null when unknown
function parseProfiles(text) {
  let list;
  try {
    list = JSON.parse(String(text || '').trim() || '[]');
  } catch {
    return null;
  }
  if (!Array.isArray(list)) list = [list];
  const out = new Set();
  for (const p of list) {
    if (!p || typeof p.InterfaceAlias !== 'string') continue;
    // NetworkCategory: 0 or "Public", 1 or "Private", 2 or "DomainAuthenticated"
    if (p.NetworkCategory === 0 || p.NetworkCategory === 'Public') out.add(p.InterfaceAlias);
  }
  return out;
}

function publicInterfaces({ platform = process.platform, run = execFile } = {}) {
  if (platform !== 'win32') return Promise.resolve(null);
  return new Promise((resolve) => {
    run(system32('powershell'), ['-NoProfile', '-NonInteractive', '-Command', COMMAND], { windowsHide: true, timeout: 15000 }, (error, stdout) => {
      resolve(error ? null : parseProfiles(stdout));
    });
  });
}

module.exports = { publicInterfaces, parseProfiles };

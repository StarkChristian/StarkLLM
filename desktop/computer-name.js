// The name this computer has for its user: the phones show it, and the pairing question names it (phonelink.js).
// macOS: the name from System Settings > General > Sharing ("Anna's MacBook"). The host name is no help there: when the
// Mac has none of its own it is what the network gave, often "localhost".
// Windows and Linux: the host name, as before. "localhost" is never shown, on any system.
const os = require('os');
const { execFileSync } = require('child_process');

const MAX = 60; // like the phones, which cut a longer one

const clean = (s) => Array.from(String(s || '').replace(/[\u0000-\u001f\u007f-\u009f]/g, ' ').replace(/\s+/g, ' ').trim()).slice(0, MAX).join('').trim();
const useless = (s) => !s || /^localhost(\.|$)/i.test(s);

const scutil = () => execFileSync('/usr/sbin/scutil', ['--get', 'ComputerName'], { encoding: 'utf8', timeout: 2000, stdio: ['ignore', 'pipe', 'ignore'] });

function computerName({ platform = process.platform, hostname = os.hostname, macName = scutil } = {}) {
  const mac = platform === 'darwin';
  if (mac) {
    try {
      const name = clean(macName());
      if (!useless(name)) return name;
    } catch { /* not set, or no answer: the host name */ }
  }
  let host = '';
  try { host = clean(hostname()); } catch { /* no name */ }
  if (mac) host = host.replace(/\.local$/i, '');
  return useless(host) ? (mac ? 'Mac' : 'PC') : host;
}

module.exports = { computerName };

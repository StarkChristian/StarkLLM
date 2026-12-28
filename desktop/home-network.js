'use strict';

// The computer's addresses on the home network, as the pairing QR code and the phone link use them (phonelink.js).

const os = require('os');
const { classify } = require('./netguard');

// Adapters of virtual machines, containers and VPNs: a phone on the home network cannot reach them
const VIRTUAL = /^(docker|br-|veth|virbr|vmnet|vboxnet|lxc|lxd|cni|flannel|podman|tailscale|zt|wg|tun|tap|utun)|vEthernet|VirtualBox|VMware|Hyper-V|WSL|Loopback|Bluetooth|Teredo|isatap/i;
const MAX_ADDRESSES = 4;

// The PC's addresses on the home network (at most 4, without virtual adapters), the usual home ranges first.
// skip: names of adapters to leave out (those of a network Windows marks as Public, net-profile.js)
function homeAddresses(interfaces = os.networkInterfaces(), skip = null) {
  const out = [];
  for (const [name, list] of Object.entries(interfaces || {})) {
    if (VIRTUAL.test(name) || (skip && skip.has(name))) continue;
    for (const a of list || []) {
      const v4 = a.family === 'IPv4' || a.family === 4;
      if (!v4 || a.internal || a.address.startsWith('169.254.') || classify(a.address) !== 'lan') continue;
      if (!out.includes(a.address)) out.push(a.address);
    }
  }
  const rank = (ip) => (ip.startsWith('192.168.') ? 0 : ip.startsWith('10.') ? 1 : 2);
  return out.sort((x, y) => rank(x) - rank(y)).slice(0, MAX_ADDRESSES);
}

module.exports = { homeAddresses, VIRTUAL, MAX_ADDRESSES };

// "Home network only" works on networks the user confirmed as a home: private addresses exist in a cafe or an office too.
// A network is known by its router (its hardware address and its address) and its range. On Windows it must also be a
// network Windows treats as private. Where nothing is confirmed, or this PC is somewhere else, there is no home: the
// level then refuses other devices like "confidential".
//
// No question is sent anywhere: the operating system is asked for its routes and its table of neighbours. No Electron
// here; commands and files are passed in, so CI can test it.
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFile } = require('child_process');

// adapters of virtual machines, containers and VPNs are nobody's home (the same list as phonelink.js)
const VIRTUAL = /^(docker|br-|veth|virbr|vmnet|vboxnet|lxc|lxd|cni|flannel|podman|tailscale|zt|wg|tun|tap|utun)|vEthernet|VirtualBox|VMware|Hyper-V|WSL|Loopback|Bluetooth|Teredo|isatap|VPN/i;
const MAX_HOMES = 10;

const ipNumber = (ip) => {
  const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(String(ip || ''));
  if (!m || m.slice(1).some((x) => Number(x) > 255)) return null;
  return m.slice(1).reduce((n, x) => n * 256 + Number(x), 0);
};
const isPrivate = (n) => n !== null && ((n >= 0x0a000000 && n <= 0x0affffff) || (n >= 0xac100000 && n <= 0xac1fffff) || (n >= 0xc0a80000 && n <= 0xc0a8ffff));

// "192.168.1.20", 24 -> "192.168.1.0/24"; null for anything that is not a private range of at most 65536 addresses
function subnetOf(address, prefix) {
  const n = ipNumber(address);
  const p = Number(prefix);
  if (!isPrivate(n) || !Number.isInteger(p) || p < 16 || p > 30) return null;
  const size = 2 ** (32 - p);
  const base = Math.floor(n / size) * size;
  return `${[24, 16, 8, 0].map((s) => Math.floor(base / 2 ** s) % 256).join('.')}/${p}`;
}

// Is this address (a number, never a name) in one of these ranges?
function inSubnets(host, subnets) {
  const n = ipNumber(String(host || '').replace(/^::ffff:/i, ''));
  if (n === null) return false;
  return (subnets || []).some((s) => {
    const [base, p] = String(s).split('/');
    const clean = subnetOf(base, p);
    if (clean !== s) return false;
    const size = 2 ** (32 - Number(p));
    const b = ipNumber(base);
    return n >= b && n < b + size;
  });
}

const cleanMac = (m) => {
  const hex = String(m || '').toLowerCase().split(/[:-]/).map((x) => x.padStart(2, '0')).join('');
  return /^[0-9a-f]{12}$/.test(hex) && !/^(0{12}|f{12})$/.test(hex) ? hex : null;
};

// what the system said about one way out -> { id, name, subnet, category } or null when it cannot be a home
function identify(r) {
  if (!r || VIRTUAL.test(String(r.alias || ''))) return null;
  const mac = cleanMac(r.mac);
  const subnet = subnetOf(r.address, r.prefix);
  if (!mac || !subnet || !inSubnets(r.gateway, [subnet])) return null;
  const id = crypto.createHash('sha256').update(`${mac}|${r.gateway}|${subnet}`).digest('hex').slice(0, 32);
  return { id, name: String(r.name || r.gateway).replace(/[\u0000-\u001f\u007f]/g, '').slice(0, 60), subnet, category: String(r.category || '') };
}

// fixed text, no double quotes: see ollama-install.js (powershell)
const WINDOWS_SCRIPT = "$ErrorActionPreference = 'SilentlyContinue'; $o = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | ForEach-Object { $i = $_.InterfaceIndex; "
  + '$n = Get-NetNeighbor -InterfaceIndex $i -IPAddress $_.NextHop | Select-Object -First 1; $p = Get-NetConnectionProfile -InterfaceIndex $i | Select-Object -First 1; '
  + '$a = Get-NetIPAddress -InterfaceIndex $i -AddressFamily IPv4 | Select-Object -First 1; '
  + 'New-Object PSObject -Property @{ gateway = [string]$_.NextHop; mac = [string]$n.LinkLayerAddress; category = [string]$p.NetworkCategory; name = [string]$p.Name; alias = [string]$_.InterfaceAlias; address = [string]$a.IPAddress; prefix = [int]$a.PrefixLength } }); '
  + 'ConvertTo-Json -Compress -InputObject $o';

const exec = (file, args) => new Promise((resolve) => execFile(file, args, { windowsHide: true, timeout: 15000 }, (err, out) => resolve(err ? '' : String(out))));

async function routes({ platform = process.platform, run = exec, powershell = null, interfaces = () => os.networkInterfaces() } = {}) {
  const own = (alias) => {
    const a = ((interfaces() || {})[alias] || []).find((x) => (x.family === 'IPv4' || x.family === 4) && !x.internal);
    return a ? { address: a.address, prefix: Number(String(a.cidr || '').split('/')[1]) || null } : {};
  };
  try {
    if (platform === 'win32') {
      const out = await (powershell || require('./ollama-install').powershell)(WINDOWS_SCRIPT);
      const list = JSON.parse(out);
      return Array.isArray(list) ? list : [list];
    }
    if (platform === 'darwin') {
      const text = await run('/sbin/route', ['-n', 'get', 'default']);
      const gateway = (text.match(/gateway:\s*(\S+)/) || [])[1];
      const alias = (text.match(/interface:\s*(\S+)/) || [])[1];
      if (!gateway || !alias) return [];
      const arp = await run('/usr/sbin/arp', ['-n', gateway]);
      return [{ gateway, alias, mac: (arp.match(/ at ([0-9a-f:]+)/i) || [])[1], name: '', category: '', ...own(alias) }];
    }
    const out = [];
    for (const r of JSON.parse((await run('ip', ['-j', '-4', 'route', 'show', 'default'])) || '[]')) {
      const near = JSON.parse((await run('ip', ['-j', 'neigh', 'show', r.gateway])) || '[]');
      out.push({ gateway: r.gateway, alias: r.dev, mac: (near[0] || {}).lladdr, name: '', category: '', ...own(r.dev) });
    }
    return out;
  } catch (e) {
    return [];
  }
}

/**
 * dir: where home-networks.json is kept. look(): the ways out of this PC (routes). onChange(subnets): the home networks
 * this PC is in right now changed ([]: none).
 */
function createHomeNetworks({ dir, look = routes, onChange = () => {}, log = () => {}, platform = process.platform, interfaces = () => os.networkInterfaces() }) {
  const file = path.join(dir, 'home-networks.json');
  let homes = [];
  try {
    const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (Array.isArray(saved)) homes = saved.filter((h) => h && typeof h.id === 'string').slice(0, MAX_HOMES);
  } catch (e) { /* none yet, or not readable: no home */ }
  let here = []; // the networks this PC is in now
  let subnets = [];
  let turn = 0;

  const save = () => {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(`${file}.tmp`, JSON.stringify(homes));
    fs.renameSync(`${file}.tmp`, file);
  };
  // Windows says "Public" for networks the user does not trust (cafe, hotel): never a home
  const allowed = (n) => platform !== 'win32' || /^Private|^DomainAuthenticated/i.test(n.category);
  const known = (n) => homes.some((h) => h.id === n.id);
  function apply() {
    const next = [...new Set(here.filter((n) => known(n) && allowed(n)).map((n) => n.subnet))].sort();
    if (JSON.stringify(next) === JSON.stringify(subnets)) return;
    subnets = next;
    log(`home network: ${subnets.length ? 'at home' : 'not at home'}`);
    onChange(subnets.slice());
  }
  async function refresh() {
    const mine = ++turn;
    const found = (await look()).map(identify).filter(Boolean);
    if (mine !== turn) return; // a newer look is on its way
    here = found;
    apply();
  }
  // before anything is known again (the PC slept, the network changed): not at home
  function forgetPlace() {
    turn++;
    here = [];
    apply();
  }
  let signature = null;
  // cheap: called every few seconds; asks the system only when an address of this PC changed
  async function tick() {
    const now = JSON.stringify(interfaces());
    if (now === signature) return false;
    if (signature !== null) forgetPlace();
    signature = now;
    await refresh();
    return true;
  }
  return {
    refresh, forgetPlace, tick,
    subnets: () => subnets.slice(),
    view: () => ({
      here: here.map((n) => ({ id: n.id, name: n.name, known: known(n), allowed: allowed(n) })),
      homes: homes.map((h) => ({ id: h.id, name: h.name, here: here.some((n) => n.id === h.id) })),
      atHome: subnets.length > 0
    }),
    confirm(id) {
      const n = here.find((x) => x.id === id);
      if (!n || !allowed(n)) return false;
      if (!known(n)) {
        homes = [...homes, { id: n.id, name: n.name }].slice(-MAX_HOMES);
        save();
      }
      apply();
      return true;
    },
    forget(id) {
      homes = homes.filter((h) => h.id !== id);
      save();
      apply();
    }
  };
}

module.exports = { createHomeNetworks, routes, identify, subnetOf, inSubnets, WINDOWS_SCRIPT };

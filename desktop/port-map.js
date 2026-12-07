// A port on the home router for phones away from home (docs/phone-away.md, "Direct connection"): only when the user
// turned on "Open a port on the router" in Settings > Phone. The router is asked with UPnP (Internet Gateway Device)
// or, when it has none, with NAT-PMP. The mapping has a lease of one hour, is renewed while it is used and removed when
// the setting goes off, the phone link stops or StarkLLM quits.
//
// Only the router of the home network is asked (the address that answered the discovery, which must be a home-network
// address); its answers are read with size and time limits. Every request to the router is in the network log
// (feature "port_mapping"). Behind the port only phones with a valid key get an answer (phone-direct.js).
//
// No Electron here: discovery, HTTP and UDP can be passed in, so CI tests all of it.
'use strict';
const dgram = require('dgram');
const http = require('http');
const os = require('os');
const { classify } = require('./netguard');
const { isPublicV4 } = require('./phone-direct');

const SSDP = { address: '239.255.255.250', port: 1900 };
const NATPMP_PORT = 5351;
const LEASE_S = 3600;
const RENEW_MS = 45 * 60 * 1000;
const MAX_XML = 256 * 1024;
const HTTP_MS = 4000;
const DESCRIPTION = 'StarkLLM phone link';
// XML namespaces of SOAP, written into the request; they are names, never contacted
const SOAP_ENVELOPE = 'http://schemas.xmlsoap.org/soap/envelope/';
const SOAP_ENCODING = 'http://schemas.xmlsoap.org/soap/encoding/';
const SERVICES = ['urn:schemas-upnp-org:service:WANIPConnection:2', 'urn:schemas-upnp-org:service:WANIPConnection:1', 'urn:schemas-upnp-org:service:WANPPPConnection:1'];

const homeAddress = (a) => classify(String(a || '')) === 'lan' || classify(String(a || '')) === 'this_pc';
const xmlEscape = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const tag = (xml, name) => {
  const m = String(xml).match(new RegExp(`<(?:[\\w-]+:)?${name}>([^<]*)</(?:[\\w-]+:)?${name}>`, 'i'));
  return m ? m[1].trim() : null;
};

// SSDP: one M-SEARCH to the home network; the first router that names a description on its own address
function discover({ timeoutMs = 2500, createSocket = () => dgram.createSocket({ type: 'udp4', reuseAddr: true }) } = {}) {
  return new Promise((resolve) => {
    let s;
    try {
      s = createSocket();
    } catch (e) {
      resolve(null);
      return;
    }
    let done = false;
    const finish = (r) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      try { s.close(); } catch (e) { /* closed */ }
      resolve(r);
    };
    const timer = setTimeout(() => finish(null), timeoutMs);
    s.on('error', () => finish(null));
    s.on('message', (msg, rinfo) => {
      const text = String(msg).slice(0, 4096);
      const location = (text.match(/^location:\s*(\S+)/im) || [])[1];
      if (!location) return;
      let url;
      try { url = new URL(location); } catch (e) { return; }
      // a description elsewhere (another host, the internet) is not followed
      if (url.protocol !== 'http:' || url.hostname !== rinfo.address || !homeAddress(rinfo.address)) return;
      finish({ location: url.href, address: rinfo.address });
    });
    const search = Buffer.from([
      'M-SEARCH * HTTP/1.1', `HOST: ${SSDP.address}:${SSDP.port}`, 'MAN: "ssdp:discover"', 'MX: 2',
      'ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1', '', ''
    ].join('\r\n'));
    try {
      s.send(search, SSDP.port, SSDP.address, () => {});
    } catch (e) {
      finish(null);
    }
  });
}

// one HTTP request to the router (home network only), with limits
function request(url, { method = 'GET', headers = {}, body = null, httpImpl = http } = {}) {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    if (u.protocol !== 'http:' || !homeAddress(u.hostname)) {
      reject(new Error('not a router of the home network'));
      return;
    }
    const req = httpImpl.request({ hostname: u.hostname, port: u.port || 80, path: u.pathname + u.search, method, headers, timeout: HTTP_MS }, (res) => {
      const chunks = [];
      let size = 0;
      res.on('data', (c) => {
        size += c.length;
        if (size > MAX_XML) { req.destroy(new Error('answer too large')); return; }
        chunks.push(c);
      });
      res.on('end', () => resolve({ status: res.statusCode, text: Buffer.concat(chunks).toString('utf8'), local: req.socket && req.socket.localAddress }));
      res.on('error', reject);
    });
    req.on('timeout', () => req.destroy(new Error('the router did not answer')));
    req.on('error', reject);
    req.end(body || undefined);
  });
}

/** The control address of the router's WAN connection service, from its description */
function controlOf(xml, base) {
  for (const type of SERVICES) {
    for (const block of String(xml).split(/<service>/i).slice(1)) {
      if (!block.includes(type)) continue;
      const control = tag(block, 'controlURL');
      if (!control) continue;
      const url = new URL(control, base);
      if (url.hostname !== new URL(base).hostname) continue;    // the router's own address only
      return { url: url.href, type };
    }
  }
  return null;
}

function soapBody(type, action, args) {
  const inner = Object.entries(args).map(([k, v]) => `<${k}>${xmlEscape(v)}</${k}>`).join('');
  return `<?xml version="1.0"?><s:Envelope xmlns:s="${SOAP_ENVELOPE}" s:encodingStyle="${SOAP_ENCODING}">`
    + `<s:Body><u:${action} xmlns:u="${type}">${inner}</u:${action}></s:Body></s:Envelope>`;
}

// NAT-PMP (RFC 6886): one UDP request to the router, the answer or null after a short wait
function natpmp(gateway, payload, { port = NATPMP_PORT, timeoutMs = 1500, createSocket = () => dgram.createSocket('udp4') } = {}) {
  return new Promise((resolve) => {
    let s;
    try { s = createSocket(); } catch (e) { resolve(null); return; }
    let done = false;
    const finish = (r) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      try { s.close(); } catch (e) { /* closed */ }
      resolve(r);
    };
    const timer = setTimeout(() => finish(null), timeoutMs);
    s.on('error', () => finish(null));
    s.on('message', (msg, rinfo) => { if (rinfo.address === gateway && msg.length >= 8) finish(msg); });
    try { s.send(payload, port, gateway, () => {}); } catch (e) { finish(null); }
  });
}

// the routers to ask with NAT-PMP when UPnP found none: x.y.z.1 of each home address
function gatewayGuesses(interfaces = os.networkInterfaces()) {
  const out = [];
  for (const list of Object.values(interfaces || {})) {
    for (const a of list || []) {
      if ((a.family === 'IPv4' || a.family === 4) && !a.internal && classify(a.address) === 'lan' && !/^169\.254\./.test(a.address)) {
        const g = a.address.replace(/\.\d+$/, '.1');
        if (g !== a.address && !out.includes(g)) out.push(g);
      }
    }
  }
  return out.slice(0, 3);
}

/**
 * guard: the network layer (feature "port_mapping"); discoverImpl / requestImpl / natpmpImpl: for tests.
 * map(internalPort) -> { protocol, externalHost, externalPort } or { error: 'unavailable' | 'double-nat' | 'offline' }
 */
function createPortMapper({ guard, log = () => {}, interfaces = () => os.networkInterfaces(), discoverImpl = discover,
  requestImpl = request, natpmpImpl = natpmp, setTimer = setTimeout, clearTimer = clearTimeout }) {
  let current = null;        // { protocol, externalHost, externalPort, internalPort, ... }
  let renewTimer = null;
  let state = 'off';

  const note = (host, purpose, extra = {}) => {
    try { guard.record({ feature: 'port_mapping', host, purpose, ...extra }); } catch (e) { /* the list is not essential here */ }
  };

  async function upnpMap(internalPort, wantedPort) {
    const found = await discoverImpl();
    if (!found) return null;
    note(found.address, 'Phones away from home: asks the home router for a port (UPnP)', { scheme: 'http', method: 'GET' });
    const desc = await requestImpl(found.location);
    const control = controlOf(desc.text, found.location);
    if (!control) return null;
    const internalClient = desc.local && homeAddress(desc.local) ? String(desc.local).replace(/^::ffff:/, '') : null;
    if (!internalClient) return null;
    const call = async (action, args) => {
      const r = await requestImpl(control.url, {
        method: 'POST', body: soapBody(control.type, action, args),
        headers: { 'content-type': 'text/xml; charset="utf-8"', soapaction: `"${control.type}#${action}"` }
      });
      return r;
    };
    const ext = await call('GetExternalIPAddress', {});
    const externalHost = tag(ext.text, 'NewExternalIPAddress');
    if (!isPublicV4(externalHost)) return { error: 'double-nat' };
    for (const port of [wantedPort, 20000 + Math.floor(Math.random() * 40000), 20000 + Math.floor(Math.random() * 40000)]) {
      const r = await call('AddPortMapping', {
        NewRemoteHost: '', NewExternalPort: port, NewProtocol: 'TCP', NewInternalPort: internalPort, NewInternalClient: internalClient,
        NewEnabled: 1, NewPortMappingDescription: DESCRIPTION, NewLeaseDuration: LEASE_S
      });
      if (r.status === 200) {
        return { protocol: 'upnp', externalHost, externalPort: port, internalPort, router: found.address,
          remove: () => call('DeletePortMapping', { NewRemoteHost: '', NewExternalPort: port, NewProtocol: 'TCP' }) };
      }
      log(`port mapping: the router refused port ${port} (${tag(r.text, 'errorCode') || r.status})`);
    }
    return null;
  }

  async function natpmpMap(internalPort, wantedPort) {
    for (const gateway of gatewayGuesses(interfaces())) {
      const addr = await natpmpImpl(gateway, Buffer.from([0, 0]));
      if (!addr || addr[1] !== 128 || addr.readUInt16BE(2) !== 0) continue;
      note(gateway, 'Phones away from home: asks the home router for a port (NAT-PMP)', { scheme: 'nat-pmp', method: 'MAP' });
      const externalHost = `${addr[8]}.${addr[9]}.${addr[10]}.${addr[11]}`;
      if (!isPublicV4(externalHost)) return { error: 'double-nat' };
      const req = Buffer.alloc(12);
      req[1] = 2;                                   // map TCP
      req.writeUInt16BE(internalPort, 4);
      req.writeUInt16BE(wantedPort, 6);
      req.writeUInt32BE(LEASE_S, 8);
      const r = await natpmpImpl(gateway, req);
      if (!r || r.length < 16 || r[1] !== 130 || r.readUInt16BE(2) !== 0) continue;
      const externalPort = r.readUInt16BE(10);
      return { protocol: 'nat-pmp', externalHost, externalPort, internalPort, router: gateway,
        remove: () => {
          const del = Buffer.alloc(12);
          del[1] = 2;
          del.writeUInt16BE(internalPort, 4);
          return natpmpImpl(gateway, del);
        } };
    }
    return null;
  }

  let turn = 0; // counts unmap()

  async function map(internalPort, wantedPort = internalPort) {
    const mine = turn;
    if (guard.isOffline()) { state = 'offline'; return { error: 'offline' }; }
    state = 'mapping';
    let got = null;
    try {
      got = await upnpMap(internalPort, wantedPort);
    } catch (e) {
      log(`port mapping: UPnP failed (${e.message})`);
    }
    if (!got) {
      try {
        const viaPmp = await natpmpMap(internalPort, wantedPort);
        if (viaPmp) got = viaPmp;
      } catch (e) {
        log(`port mapping: NAT-PMP failed (${e.message})`);
      }
    }
    if (!got) { state = 'unavailable'; return { error: 'unavailable' }; }
    if (got.error) { state = got.error; return { error: got.error }; }
    if (mine !== turn) { // turned off while the router was asked: this port is closed again
      await Promise.resolve(got.remove()).catch(() => {});
      return { error: 'off' };
    }
    current = got;
    state = 'mapped';
    log(`port mapping: the router forwards a port to the phone link (${got.protocol})`);
    clearTimer(renewTimer);
    renewTimer = setTimer(() => {
      // the lease is renewed while the setting is on (the router forgets the port after an hour otherwise)
      const keep = current;
      if (!keep) return;
      current = null;
      const t0 = turn;
      Promise.resolve(keep.remove()).catch(() => {}).then(() => (turn === t0 ? map(internalPort, keep.externalPort) : null)).catch(() => {});
    }, RENEW_MS);
    if (renewTimer && renewTimer.unref) renewTimer.unref();
    return { protocol: got.protocol, externalHost: got.externalHost, externalPort: got.externalPort };
  }

  // removes the port again; also while fully offline (it closes something, it opens nothing)
  async function unmap() {
    turn += 1;
    clearTimer(renewTimer);
    renewTimer = null;
    const m = current;
    current = null;
    state = 'off';
    if (!m) return;
    note(m.router, 'Phones away from home: removes the port on the home router again', { scheme: m.protocol === 'upnp' ? 'http' : 'nat-pmp', method: 'DELETE' });
    try {
      await m.remove();
      log('port mapping: removed');
    } catch (e) {
      log(`port mapping: not removed (${e.message}); the router drops it after the lease of one hour`);
    }
  }

  return {
    map,
    unmap,
    state: () => state,
    mapping: () => (current ? { protocol: current.protocol, externalHost: current.externalHost, externalPort: current.externalPort } : null)
  };
}

module.exports = { createPortMapper, discover, controlOf, soapBody, gatewayGuesses, request, natpmp, LEASE_S };

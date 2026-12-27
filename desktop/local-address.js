// The engine listens on 127.0.0.1 only, and the app talks to it there and nowhere else: every request of the app to its
// engine names 127.0.0.1 ("localhost" can also mean [::1]). The window keeps the address http://localhost:<port> (the settings and drafts of the page
// live under that origin), but Chromium is told to reach it at 127.0.0.1 only (resolverRules). No Electron here.
const LOOPBACK = '127.0.0.1';

function parse(url) {
  try {
    return new URL(String(url));
  } catch {
    return null;
  }
}

const bare = (u) => u.hostname.replace(/^\[|\]$/g, '').toLowerCase();
const isLocalName = (host) => host === 'localhost' || host === 'localhost.' || host.endsWith('.localhost');
const isLoopbackV6 = (host) => host === '::1' || host.startsWith('::ffff:7f');

// A request address: names of this PC become 127.0.0.1. ipv6: also [::1] (the engine never listens there).
function onThisPc(url, { ipv6 = true } = {}) {
  const u = parse(url);
  if (!u) return url;
  const host = bare(u);
  if (!isLocalName(host) && !(ipv6 && isLoopbackV6(host))) return url;
  const text = String(url);
  const rest = text.slice(text.indexOf('//') + 2).replace(/^[^/?#]*/, '');
  return `${u.protocol}//${LOOPBACK}${u.port ? `:${u.port}` : ''}${rest}`;
}

// The address of the window: [::1] is not an address of the engine, the page is http://localhost:<port>.
function pageAddress(url) {
  const u = parse(url);
  if (!u || !isLoopbackV6(bare(u))) return url;
  return `${u.protocol}//localhost${u.port ? `:${u.port}` : ''}${u.pathname === '/' ? '' : u.pathname}`;
}

// The value of Chromium's switch "host-resolver-rules": localhost with the app's port is 127.0.0.1, never [::1]. Other
// ports stay as they are (the user's own servers in StarkLLM's browser window may listen on [::1] only).
function resolverRules(appUrl, existing = '') {
  const u = parse(appUrl);
  const rules = [];
  if (u && isLocalName(bare(u))) rules.push(`MAP ${bare(u)}:${u.port || (u.protocol === 'https:' ? 443 : 80)} ${LOOPBACK}`);
  if (existing) rules.push(existing);
  return rules.join(' , ');
}

module.exports = { onThisPc, pageAddress, resolverRules, LOOPBACK };

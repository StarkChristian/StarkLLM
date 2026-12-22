// The icons of the sites in StarkLLM's browser window (#696). An icon comes from the visited page itself and from
// nowhere else: the page names its icon, and a script in a world of its own in that page asks the page's own server for
// it. So the request has the storage of that tab (no cookies are sent), passes the network guard like every request of
// the page (netguard.js, `web_task`) and cannot reach another host. Never for a local tool, this PC or the home network,
// never while a task works in the tab. A small icon is made into a plain picture in the page's own sandboxed process;
// this process takes only a PNG of that size. Kept in memory for this run only; without one the first letter stays.
// No Electron here (test/webtask-icons.test.js).

const WORLD = 1078;   // not the world of the page reader (webtask.js)
const SIZE = 32;      // the picture, px
const MAX_BYTES = 256 * 1024; // of the file of the site
const MAX_DATA = 16 * 1024;   // of the picture as text
const MAX_SITES = 200;
const TYPES = ['image/png', 'image/x-icon', 'image/vnd.microsoft.icon', 'image/jpeg', 'image/gif', 'image/webp'];

const urlOf = (x) => { try { return new URL(String(x)); } catch { return null; } };

// the icon to ask for: the first one of the page's own origin; '' when there is none. blocked(host): this PC, the home network
function pickIcon(pageUrl, named, blocked = () => false) {
  const page = urlOf(pageUrl);
  if (!page || !/^https?:$/.test(page.protocol) || blocked(page.hostname)) return '';
  for (const x of Array.isArray(named) ? named.slice(0, 20) : []) {
    const u = urlOf(x);
    if (u && u.origin === page.origin && !u.username && !u.password && !/\.svg$/i.test(u.pathname) && u.href.length <= 2048) return u.href;
  }
  return '';
}

// runs in the page (own world): the icon as a PNG of SIZE px, or ''
function iconScript(url) {
  return `(async () => {
    const r = await fetch(${JSON.stringify(url)}, { mode: 'same-origin', credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer', signal: AbortSignal.timeout(8000) });
    const type = String(r.headers.get('content-type') || '').split(';')[0].trim().toLowerCase();
    if (!r.ok || !${JSON.stringify(TYPES)}.includes(type) || Number(r.headers.get('content-length')) > ${MAX_BYTES}) return '';
    const parts = []; let size = 0;
    for (const reader = r.body.getReader(); ;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > ${MAX_BYTES}) { reader.cancel(); return ''; }
      parts.push(value);
    }
    const picture = await createImageBitmap(new Blob(parts, { type }), { resizeWidth: ${SIZE}, resizeHeight: ${SIZE}, resizeQuality: 'high' });
    const canvas = new OffscreenCanvas(${SIZE}, ${SIZE});
    canvas.getContext('2d').drawImage(picture, 0, 0);
    const png = new Uint8Array(await (await canvas.convertToBlob({ type: 'image/png' })).arrayBuffer());
    let text = '';
    for (const b of png) text += String.fromCharCode(b);
    return 'data:image/png;base64,' + btoa(text);
  })().catch(() => '')`;
}

// what came back from the page is not trusted: only a PNG of exactly that size, as a data address
function isPicture(data) {
  const m = typeof data === 'string' && data.length <= MAX_DATA ? /^data:image\/png;base64,([A-Za-z0-9+/]+={0,2})$/.exec(data) : null;
  if (!m) return false;
  const b = Buffer.from(m[1], 'base64');
  return b.length > 33 && b.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])) && b.toString('latin1', 12, 16) === 'IHDR'
    && b.readUInt32BE(16) === SIZE && b.readUInt32BE(20) === SIZE;
}

// changed(): there is a new icon. sites(): { host (with its port): picture }
function createIcons({ blocked = () => false, changed = () => {} } = {}) {
  let icons = new Map();
  const asked = new Set(); // one try for each icon in a run
  return {
    sites: () => Object.fromEntries(icons),
    clear() { icons = new Map(); asked.clear(); changed(); },
    // allowed(): false for a tab of a local tool and while a task works in the tab
    watch(wc, allowed) {
      wc.on('page-favicon-updated', async (_event, named) => {
        const page = wc.isDestroyed() ? '' : wc.getURL();
        const url = allowed() ? pickIcon(page, named, blocked) : '';
        if (!url || asked.has(url)) return;
        if (asked.size > 1000) asked.clear();
        asked.add(url);
        const before = icons;
        const { host, hostname, origin } = new URL(page);
        const data = await wc.executeJavaScriptInIsolatedWorld(WORLD, [{ code: iconScript(url) }], false).catch(() => '');
        // not after "Clear history", not when the host turned out to be at home, not when the tab shows another site now
        if (icons !== before || blocked(hostname) || wc.isDestroyed() || (urlOf(wc.getURL()) || {}).origin !== origin || !isPicture(data)) return;
        icons.delete(host);
        icons.set(host, data);
        if (icons.size > MAX_SITES) icons.delete(icons.keys().next().value);
        changed();
      });
    },
  };
}

module.exports = { createIcons, pickIcon, iconScript, isPicture, SIZE, MAX_BYTES, MAX_SITES };

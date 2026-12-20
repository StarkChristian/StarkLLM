// What the address bar of the browser window says about an address (webtask-bar.js draws it; test/webtask-look.test.js).

// scheme: '' for https, 'http://' is said; host: the whole host with its port, in the form the network uses (xn--... for
// other scripts, so that look-alike letters show); rest: the path. null: there is no web address, the field is empty.
function addressParts(url) {
  let u;
  try { u = new URL(String(url || '')); } catch { return null; }
  if (u.protocol !== 'https:' && u.protocol !== 'http:') return null;
  const rest = u.pathname + u.search + u.hash;
  return { scheme: u.protocol === 'https:' ? '' : 'http://', host: u.host, rest: rest === '/' ? '' : rest };
}

// the drawing before the address: a closed lock for https, an open one for http, a glass for the empty field
const LOCKS = {
  closed: 'M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4',
  open: 'M5 11h14v10H5zM8 11V7a4 4 0 0 1 7.5-2',
  search: 'M16 16l5 5M18 10.5a7.5 7.5 0 1 1-15 0a7.5 7.5 0 0 1 15 0z',
};

if (typeof module !== 'undefined') module.exports = { addressParts, LOCKS };

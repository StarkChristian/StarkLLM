// The start page of the browser window: search, favourites, often used, the last pages. Drawn in the window's own page
// (webtask-bar.html) in the place of a web page, while the tab has none (browser-start.js decides and counts). It makes
// no request: nothing is sent while typing; Enter opens the address or the search through the desktop app, like the
// address bar. Uses el, icon, hostOf, fill, openUrl and words of webtask-bar.js, built with textContent.
/* global el, icon, hostOf, fill, openUrl, words, $, bar, barsEnd */

const letterOf = (url, title) => (hostOf(url) || title || '·').slice(0, 1);
// the same site has the same colour everywhere in the window
function tintOf(host) {
  let n = 0;
  for (const c of host) n = (n * 31 + c.codePointAt(0)) % 8;
  return `c${n}`;
}
// the icon of the site, taken from its own page when it was open in this run (webtask-icons.js), else its first letter
let siteIcons = {};
function siteMark(url, title) {
  let data = '';
  try { data = siteIcons[new URL(url).host] || ''; } catch { /* no address: the letter */ }
  return data.startsWith('data:image/png;base64,')
    ? el('span', { class: 'site pic', 'aria-hidden': 'true' }, el('img', { src: data, alt: '', draggable: 'false' }))
    : el('span', { class: `site ${tintOf(hostOf(url))}`, 'aria-hidden': 'true' }, letterOf(url, title));
}
window.setSiteIcons = (icons) => { siteIcons = icons; startShown = ''; };

// a link of the window, not of a page: the desktop app opens it (Ctrl or the middle button: in a new tab)
function siteLink(page, ...extra) {
  return el('li', {}, el('a', {
    href: '#', draggable: 'false', title: `${page.title}\n${page.url}`,
    onclick: (e) => { e.preventDefault(); openUrl(page.url, e); },
    onauxclick: (e) => { e.preventDefault(); if (e.button === 1) openUrl(page.url, e); },
  }, siteMark(page.url, page.title), el('span', { class: 'names' }, el('b', { dir: 'auto' }, page.title), page.host ? el('bdi', { dir: 'ltr' }, page.host) : null)), ...extra);
}
const gone = (label, act) => el('button', { type: 'button', title: label, 'aria-label': label, onclick: act }, icon('close'));

function greeting(hour) { return hour >= 5 && hour < 12 ? words.morning : hour >= 12 && hour < 18 ? words.day : words.evening; }

let startShown = '';
function showStart(s) {
  const box = $('start');
  box.classList.toggle('hide', !s.start);
  if (!s.start) { startShown = ''; box.replaceChildren(); return; }
  box.style.top = `${barsEnd()}px`;
  box.style.insetInlineEnd = `${s.side || 0}px`;
  const favourites = s.favourites.slice(0, 8);
  // drawn again only when something of it changed: what the user types in the field stays
  const key = JSON.stringify([s.active, s.start, favourites, s.lang, greeting(new Date().getHours())]);
  if (key === startShown) return;
  const old = box.querySelector('input.q');
  const sameTab = startShown && JSON.parse(startShown)[0] === s.active;
  const typed = old && (sameTab || !startShown) ? old.value : '';
  startShown = key;
  const { often, recent, on, offline } = s.start;
  const field = el('input', { class: 'q', placeholder: words.placeholder, 'aria-label': words.placeholder, 'aria-describedby': 'startHint', spellcheck: 'false', autocomplete: 'off' });
  field.value = typed;
  const form = el('form', { role: 'search', onsubmit: (e) => { e.preventDefault(); if (field.value.trim()) bar.open(field.value.trim(), false); } }, icon('search'), field);
  const part = (name, title, items) => (items.length ? el('section', { class: name, 'aria-label': title }, el('h2', {}, title), el('ul', {}, items)) : null);
  const lists = [
    part('often', words.often, often.map((p) => siteLink(p, gone(fill(words.hideSite, { site: p.host }), () => bar.act('start-hide', { host: p.host }))))),
    part('recent', words.recent, recent.map((p) => siteLink(p, gone(`${words.forgetPage}: ${p.title}`, () => bar.act('start-forget', { url: p.url }))))),
  ].filter(Boolean);
  box.replaceChildren(el('div', { class: 'in' },
    el('h1', {}, greeting(new Date().getHours())), el('p', { class: 'lead' }, words.looking),
    offline ? el('p', { class: 'off' }, words.offline) : null,
    form, el('p', { class: 'hint', id: 'startHint' }, words.searchNote),
    part('favourites', words.favourites, favourites.map((f) => siteLink(f))),
    lists.length ? el('div', { class: 'cols' }, lists) : null,
    el('div', { class: 'kept' }, el('span', {}, words.startNote),
      el('label', {}, el('input', { type: 'checkbox', checked: on, onchange: (e) => bar.act('start-lists', { on: e.target.checked }) }), words.startLists))));
  // the user can type at once, unless another field of the window has the keyboard
  if (document.activeElement === document.body || sameTab) field.focus({ preventScroll: true });
}
window.showStart = showStart; // webtask-bar.js calls it with every state
window.siteMark = siteMark;

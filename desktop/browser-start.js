// The start page of StarkLLM's browser window (#696): what it shows and when. Pure, no Electron (test/browser-start.test.js);
// webtask.js sends it to the bar, webtask-start.js draws it in the window's own page. It is part of the app, not a web
// page: it makes no request. Often used and the last pages are counted here from the history this PC keeps already
// (browser-core.js: per account, encrypted); they go with "Clear history", one by one, or all with the switch.
const MAX_OFTEN = 6;
const MAX_RECENT = 4;
const MAX_HIDDEN = 200;
const HOUR = 3600000;

const hostOf = (url) => { try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return ''; } };
// the search itself is the field on the page; before 2.8.3 every window also opened its front page
const isSearch = (host) => /(^|\.)duckduckgo\.com$/.test(host);

// Does this tab show the start page? A tab of the user without a page; never a tab in which a task works or is about to.
// url: the address of the tab ('' before its first page), failed: an address that could not be opened (its message stays)
function showsStart({ url = '', failed = '', local = '', loading = false, id = null, kind = 'user', task = null } = {}) {
  if (local || failed || loading || (url && url !== 'about:blank')) return false;
  if (!task || task.scheduled) return true;
  return !(task.tabId === id || (task.tabId == null && kind === 'task'));
}

// The sites the user opens most. A site counts once per hour, so an afternoon of clicking through one shop is not the
// same as a site opened every day; once alone is not "often". What tasks opened does not count. Each site with the page
// of it the user opens most, so a favourite deep page is one click away.
function oftenUsed(history, { hidden = [], allowed = () => true } = {}) {
  const sites = new Map();
  for (const h of history) {
    const host = hostOf(h.url);
    if (h.task || !host || isSearch(host) || hidden.includes(host) || !allowed(h.url)) continue;
    const s = sites.get(host) || { host, hours: new Set(), at: 0, pages: new Map() };
    s.hours.add(Math.floor(h.at / HOUR));
    s.at = Math.max(s.at, h.at);
    const p = s.pages.get(h.url) || { url: h.url, title: h.title, n: 0 };
    p.n += 1;
    s.pages.set(h.url, p);
    sites.set(host, s);
  }
  return [...sites.values()].filter((s) => s.hours.size > 1).sort((a, b) => b.hours.size - a.hours.size || b.at - a.at).slice(0, MAX_OFTEN)
    .map((s) => { const p = [...s.pages.values()].sort((a, b) => b.n - a.n || a.url.length - b.url.length)[0]; return { host: s.host, url: p.url, title: p.title }; });
}

// "Pick up where you left off": the last pages the user opened, one per address
function lastPages(history, { allowed = () => true } = {}) {
  const out = [];
  const seen = new Set();
  for (const h of history) {
    const host = hostOf(h.url);
    const key = h.url.split('#')[0];
    if (h.task || !host || isSearch(host) || seen.has(key) || !allowed(h.url)) continue;
    seen.add(key);
    out.push({ host, url: h.url, title: h.title });
    if (out.length === MAX_RECENT) break;
  }
  return out;
}

// what the start page gets. settings: { off, hidden } of the profile; off: neither list, only the search and favourites
function startData({ history = [], settings = {}, allowed, offline = false } = {}) {
  const on = !settings.off;
  return { offline, on, often: on ? oftenUsed(history, { hidden: settings.hidden || [], allowed }) : [], recent: on ? lastPages(history, { allowed }) : [] };
}

// the settings as they may be kept in the file of the account; undefined when nothing is set
function normalizeStart(x) {
  if (!x || typeof x !== 'object') return undefined;
  const hidden = (Array.isArray(x.hidden) ? x.hidden : []).filter((h) => typeof h === 'string' && h && h.length <= 253).slice(0, MAX_HIDDEN);
  return x.off === true || hidden.length ? { off: x.off === true, hidden } : undefined;
}

// What the buttons of the page do ('start-hide' a site, 'start-forget' a page, 'start-lists' both lists on or off).
function act(profile, what, arg = {}) {
  const s = profile.start;
  if (what === 'start-hide') {
    const host = String(arg.host || '').slice(0, 253);
    if (host) profile.setStart({ ...s, hidden: [host, ...s.hidden.filter((h) => h !== host)] });
  } else if (what === 'start-forget') profile.forgetPage(String(arg.url || ''));
  else if (what === 'start-lists') profile.setStart({ ...s, off: arg.on !== true });
}

module.exports = { showsStart, oftenUsed, lastPages, startData, normalizeStart, act, MAX_OFTEN, MAX_RECENT };

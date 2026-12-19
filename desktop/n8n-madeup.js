// Values a small model made up in a workflow (a placeholder, an example address, a key in a url, a feed address with a
// counting number): found before anything goes to n8n, with an error the model can act on (ask the user). For
// n8n-simple.js; no n8n here.
const feeds = require('./n8n-news');

// ── values a model made up (Topol, 16 Dec 2026: "send me the news" became newsapi.org?apiKey=YOUR_API_KEY, unasked) ──
const PLACEHOLDER_RE = /\byour[\s_-]*(api[\s_-]*)?(key|token|secret|password|email|e-mail|url|feed|address|id|name)\b|\bapi[_-]?key[_-]?here\b|<\s*(your|insert|enter|put|api|key|token|email|e-mail|url|feed|name|address|recipient)\b[^<>]{0,40}>|\b(x{3,8}|placeholder|changeme|replace[_-]?me|todo)\b|\[(your|insert|enter)[^\]]{0,40}\]/i;
// in free text ("Thanks for your email") only what is clearly a gap to fill in
const PLACEHOLDER_IN_TEXT_RE = /\bYOUR_[A-Z_]{2,}\b|<\s*(your|insert|enter|put)\b[^<>]{0,40}>|\[(your|insert|enter)[^\]]{0,40}\]|\bapi[_-]?key[_-]?here\b/i;
const ADDRESS_KEYS = ['url', 'to', 'from', 'path'];
const SECRET_QUERY_RE = /[?&](api[_-]?key|apikey|key|token|access[_-]?token|secret|password|auth)=/i;
// the example domains (RFC 2606) as a feed, a URL or a mail address: copied from an example, never the user's
// (Topol, 16 Dec 2026: "news of the day" got https://example.org/rss.xml and me@example.org)
const EXAMPLE_DOMAIN_RE = /(?:^|[@/.])example\.(?:org|com|net)(?:[/:?#]|$)/i;
// the first made-up value in the params of a step: { key, value, secret } or null
// mine(key, value): an address on a site the user named is no example address; every other check stays (a key in the
// url or a gap to fill in is refused on the user's own site too)
function placeholderIn(params, mine = () => false) {
  const stack = [['', params]];
  while (stack.length) {
    const [k, v] = stack.pop();
    if (typeof v === 'string') {
      if (k === 'js') continue; // code is code: a string "xxx" in it is the user's business
      if (k === 'url' && SECRET_QUERY_RE.test(v)) return { key: k, value: v, secret: true };
      if (['url', 'to', 'from'].includes(k) && EXAMPLE_DOMAIN_RE.test(v.trim()) && !mine(k, v)) return { key: k, value: v, example: true };
      if (k === 'url' && feeds.invented(v)) return { key: k, value: v, invented: true };
      if ((ADDRESS_KEYS.includes(k) ? PLACEHOLDER_RE : PLACEHOLDER_IN_TEXT_RE).test(v)) return { key: k, value: v };
    } else if (v && typeof v === 'object') {
      for (const [kk, vv] of Object.entries(v)) stack.push([Array.isArray(v) ? k : kk, vv]);
    }
  }
  return null;
}
function placeholderError(where, found) {
  const news = ' For news: ask which news site the user wants, then use schedule_rss_text (or schedule_rss_email, schedule_rss_file, rss_read) with its RSS feed; no API key needed.';
  if (found.example) {
    const what = found.key === 'url' ? 'web address or feed (ask which site)' : 'mail address';
    return `${where}: ${found.key} "${found.value.slice(0, 80)}" is an example address (example.org/example.com), not the user's. Never send it to n8n: ask the user for the real ${what}, then call again.${found.key === 'url' ? news : ''}`;
  }
  if (found.invented) {
    const known = feeds.feedOnSite(found.value);
    return `${where}: url "${found.value.slice(0, 80)}" looks made up (a counting number in it). Never invent an address: ${known ? `the known feed of this site is ${known}; use it if that is what the user wants, else ` : ''}ask the user for the feed address. ${feeds.KNOWN_TEXT}`;
  }
  if (found.secret) return `${where}: the url carries a key or token ("${found.value.slice(0, 80)}"). Never put a key into a url and never invent one: ask the user; a real key belongs in an n8n credential.${news}`;
  return `${where}: ${found.key || 'a value'} "${found.value.slice(0, 60)}" is a placeholder. Do not invent values: ask the user for the real ${found.key || 'value'}.${news}`;
}

module.exports = { placeholderIn, placeholderError, PLACEHOLDER_RE, EXAMPLE_DOMAIN_RE };

// Web tasks: the model's replies. parseCall reads a tool call (also one written as JSON text); webUrl an address. And the
// final answer against what the task really read (MSI real-app run, 16 Dec 2026): a flight task that opened no page
// answered with a price table "found on Google Flights and Kayak", "seen at 14:32"; an Amazon link that no page showed
// ended in a 404. judge: one more try for the model; fix: what the app does when the answer stays so. No Electron here.
const { unseenNumbers } = require('./webtask-checks');
const { nothingReadText } = require('./webtask-texts');

// The model's reply -> {name, args}. Native tool calls first; small models sometimes write the call as JSON text.
function parseCall(reply) {
  const calls = reply && reply.tool_calls;
  if (Array.isArray(calls) && calls.length) {
    const f = calls[0].function || calls[0];
    let args = f.arguments;
    if (typeof args === 'string') {
      try { args = JSON.parse(args); } catch { args = {}; }
    }
    return { name: f.name, args: args || {} };
  }
  const content = String((reply && reply.content) || '').replace(/<think>[\s\S]*?<\/think>/g, '').trim();
  const m = content.match(/\{[\s\S]*"name"\s*:\s*"(\w+)"[\s\S]*\}/);
  if (m) {
    try {
      const obj = JSON.parse(m[0]);
      return { name: obj.name, args: obj.arguments || obj.parameters || {} };
    } catch { /* fall through */ }
  }
  if (content) return { name: 'finish', args: { answer: content }, plain: true };
  return null;
}

function webUrl(u) {
  try {
    const url = new URL(String(u || '').trim());
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null;
  } catch {
    // "example.com/page" without a scheme
    if (/^[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(String(u || '').trim())) return 'https://' + String(u).trim();
    return null;
  }
}

// ── what the task read: the hosts of its pages, and every address a page showed (its own, links, addresses in text) ──
const URL_RE = /https?:\/\/[^\s<>()[\]"'»”]+/gi;
const hostKey = (u) => { try { return new URL(u).hostname.replace(/^www\./, '').toLowerCase(); } catch { return ''; } };
function urlKey(u) {
  try {
    const x = new URL(String(u).replace(/[).,;:!?»”"'*_]+$/, ''));
    return `${x.hostname.replace(/^www\./, '').toLowerCase()}${x.pathname.replace(/\/+$/, '')}${x.search}`;
  } catch { return ''; }
}
function sawPage(snap, visited, urls) {
  if (!snap || !/^https?:/i.test(String(snap.url || ''))) return;
  visited.add(hostKey(snap.url));
  urls.add(urlKey(snap.url));
  for (const e of snap.elements || []) if (e.href) urls.add(urlKey(e.href));
  for (const m of String(snap.text || '').matchAll(URL_RE)) urls.add(urlKey(m[0]));
}

// ── sites the answer names as its source: addresses, and the names of well-known sites ──
const DOMAIN = /(?<![\p{L}\p{N}@./-])((?:[a-z0-9-]+\.)+(?:com|de|net|org|at|ch|fr|es|it|nl|tr|ir|sa|ae|cn|jp|uk|eu|io|info))(?![\p{L}\p{N}-])/giu;
const BRANDS = ['google flights', 'kayak', 'skyscanner', 'momondo', 'expedia', 'opodo', 'idealo', 'check24', 'amazon', 'ebay', 'lufthansa', 'ryanair', 'eurowings',
  'trivago', 'airbnb', 'tripadvisor', 'zalando', 'mediamarkt', 'deutsche bahn', 'opentable', 'thefork', 'doctolib', 'agoda', 'rakuten'];
const keyOf = (name) => (name === 'google flights' ? 'google' : name === 'deutsche bahn' ? 'bahn' : name.split('.').slice(-2)[0].replace(/\s+/g, ''));
function sitesNotOpened(answer, visited) {
  const text = String(answer || '').replace(URL_RE, ' ');
  const named = new Set([...text.matchAll(DOMAIN)].map((m) => m[1].toLowerCase().replace(/^www\./, '')));
  const low = text.toLowerCase();
  for (const b of BRANDS) if (new RegExp(`(?<![\\p{L}])${b}(?![\\p{L}])`, 'u').test(low)) named.add(b);
  const hosts = [...visited];
  const once = new Map();
  for (const n of named) if (!once.has(keyOf(n))) once.set(keyOf(n), n);
  return [...once.values()].filter((n) => !hosts.some((h) => h === n || h.endsWith(`.${n}`) || h.split('.').includes(keyOf(n))));
}
// links of the answer that no page of the task showed
const linksNotSeen = (answer, urls) => [...new Set([...String(answer || '').matchAll(URL_RE)].map((m) => m[0].replace(/[).,;:!?»”"'*_]+$/, '')))].filter((u) => !urls.has(urlKey(u)));

// One more try for the model: no page read at all, or a site named that was never opened. -> { kind, note } or null
function judge(answer, { visited, asked }) {
  if (!visited.size && !asked.has('unread')) return { kind: 'unread', note: 'You did not open any page in this task, so nothing in your answer comes from the web. Open the pages first (search_web or open_url) and answer only from what they show. Never write numbers, prices or times that no page showed.' };
  const sites = visited.size ? sitesNotOpened(answer, visited) : [];
  if (sites.length && !asked.has('sites')) return { kind: 'sites', note: `Your answer names ${sites.map((x) => `"${x}"`).join(', ')}, but no page of ${sites.length > 1 ? 'these sites' : 'this site'} was opened in this task. Name only sites you opened, and take every figure from their pages, or open them now.` };
  return null;
}
// What the app does with an answer that stays so. -> { answer, unverified } or null
function fix(answer, { visited, urls, seenNumbers, language }) {
  if (!visited.size) return { answer: nothingReadText(language), unverified: unseenNumbers(answer, seenNumbers) };
  const links = linksNotSeen(answer, urls);
  const sites = sitesNotOpened(answer, visited);
  if (!links.length && !sites.length) return null;
  let text = String(answer);
  for (const u of links) {
    const esc = u.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    text = text.replace(new RegExp(`\\[([^\\]]*)\\]\\(${esc}[^)]*\\)`, 'g'), '$1').replace(new RegExp(`<?${esc}>?`, 'g'), '');
  }
  return { answer: text.replace(/[ \t]{2,}/g, ' ').trim(), unverified: [...links.map((u) => u.slice(0, 80)), ...sites] };
}

module.exports = { parseCall, webUrl, sawPage, judge, fix, sitesNotOpened, linksNotSeen };

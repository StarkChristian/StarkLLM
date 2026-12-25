// Web tasks: the model's replies. parseCall reads a tool call (also one written as JSON text); webUrl an address. And the
// final answer against what the task really read (MSI real-app run, 16 Dec 2026): a flight task that opened no page
// answered with a price table "found on Google Flights and Kayak", "seen at 14:32"; an Amazon link that no page showed
// ended in a 404. judge: one more try for the model; fix: what the app does when the answer stays so. No Electron here.
const { unseenNumbers, numbersIn, statesFacts, phonesNotSeen, URL_RE } = require('./webtask-checks');
const { nothingReadText, snippetText, phoneRemovedText } = require('./webtask-texts');
const { maskAddress, secretNumber } = require('./webtask-rules');
const { sectionsOf } = require('./webtask-small');
const { taskLanguage, scriptLanguage, wordScores, nativeReminder } = require('./task-language');
const { namesPast } = require('./webtask-dates');

const short = (s, n = 80) => {
  const t = String(s || '').replace(/\s+/g, ' ').trim();
  return t.length > n ? t.slice(0, n - 1) + '…' : t;
};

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

// A model that always thinks writes its thought into the reply, up to "</think>". The thought is never the answer: what
// follows it counts, and a reply that ended inside the thought is empty, so the model is asked again.
function withoutThought(message, alwaysThinks) {
  const m = message || {};
  if (!alwaysThinks || (m.tool_calls || []).length) return m;
  const text = String(m.content || '');
  const end = text.lastIndexOf('</think>');
  return { ...m, content: end < 0 ? '' : text.slice(end + 8).trim() };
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
const URL_END = /[).,;:!?\u00bb\u201d"'*_]+$/;
const hostKey = (u) => { try { return new URL(u).hostname.replace(/^www\./, '').toLowerCase(); } catch { return ''; } };
function urlKey(u) {
  try {
    const x = new URL(String(u).replace(URL_END, ''));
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
// The same page written shorter: the site added values of its own to the address of a search (amazon.de/s?k=... became
// s?k=...&crid=...&ref=...; MSI 18 Dec 2026, de W09: the link of the table was taken out). Every value must be the same.
function shorterOf(u, urls) {
  const [path, query] = urlKey(u).split('?');
  if (!path || !query) return false;
  const wants = [...new URLSearchParams(query)];
  return [...urls].some((x) => {
    const at = x.indexOf('?');
    if (at < 0 || x.slice(0, at) !== path) return false;
    const has = new URLSearchParams(x.slice(at));
    return wants.every(([k, v]) => has.getAll(k).includes(v));
  });
}
// links of the answer that no page of the task showed
const linksNotSeen = (answer, urls) => [...new Set([...String(answer || '').matchAll(URL_RE)].map((m) => m[0].replace(URL_END, '')))].filter((u) => !urls.has(urlKey(u)) && !shorterOf(u, urls));

// ── an address the model put together (MSI B5: open_url "amazon.de/dp/B07Q4Q4Q4Q", a product that does not exist): a
// path with a product number (B07Q4Q4Q4Q, 1234567890) that no page showed and the user did not write. Other deeper
// addresses a model knows (an article of Wikipedia) and the start page or a search of a site are opened as before.
// Also a deeper address with a query of its own on a site the task never opened (MSI round 6, W10:
// bahn.de/verbindungen?from=...&to=...): its start page or search form first. visited: the hosts the task read. ──
const PRODUCT_ID = /^(?=[A-Z]*\d)[A-Z0-9]{8,}$|^\d{6,}/;
const SEARCH_KEYS = ['q', 'k', 'query', 'search', 'keywords', 'term', 'text', 'p', 'wd'];
function madeUp(url, urls, said) {
  let x;
  try { x = new URL(url); } catch { return false; }
  const path = x.pathname.replace(/\/+$/, '');
  // a query or a fragment with values of its own (from=...&to=..., #sts=...): only the exact address a page showed or
  // the user wrote; a site named in the task or already opened does not make it known (MSI round 8, W10 en)
  const values = x.search.length > 1 ? [...x.searchParams.keys()] : /=/.test(x.hash) ? ['#'] : [];
  const query = path && values.length && !values.every((k) => SEARCH_KEYS.includes(k.toLowerCase()));
  if (query) return !urls.has(urlKey(url)) && !String(said || '').toLowerCase().includes(`${x.host}${x.pathname}${x.search}`.replace(/^www\./, '').toLowerCase());
  if (!query && !path.split('/').some((part) => PRODUCT_ID.test(part))) return false;
  const k = urlKey(url);
  const bare = k.split('?')[0];
  if (urls.has(k) || [...urls].some((u) => u.split('?')[0] === bare)) return false;
  return !String(said || '').toLowerCase().includes(`${x.hostname.replace(/^www\./, '')}${path}`.toLowerCase());
}
const madeUpNote = (host) => `No page of this task showed this address and the user did not give it: it may be made up (a product number, a deeper path). It was not opened. Open the start page of ${host} and use the site's search or its own form, or a link you saw on a page.`;

// ── only the result list of a search engine was read (MSI B3: "Sunday 12:00 to 22:00. Source: 11880.com" from a
// DuckDuckGo snippet, no page opened): an answer with figures from it says so ──
const SEARCH_HOST = /^((html\.|lite\.)?duckduckgo\.com|(consent\.)?google\.[a-z.]+|bing\.com|search\.brave\.com|startpage\.com|ecosia\.org|search\.yahoo\.com|yandex\.[a-z.]+|qwant\.com)$/i;
// only with facts of the snippets: a number of the answer that the result list showed, and no "could not" answer (MSI
// round 8: the label stood above "Leider konnte ich die Frage nicht beantworten")
const COULD_NOT = /could not|couldn't|was not able|wasn't able|unable to|no results|did not find|didn't find|konnte (ich )?(\p{L}+ )?nicht|nicht gefunden|keine (ergebnisse|informationen)|blockiert|no pude|no se pudo|no encontr|n'ai pas pu|impossible de|aucun r[ée]sultat|non sono riuscit|non è stato possibile|nessun risultato|bulamad|yapamad|eri[şs]emedi|captcha|\u65e0\u6cd5|\u4e0d\u80fd|\u672a\u80fd|\u6ca1\u6709\u627e\u5230|\u672a\u627e\u5230|\u6c92\u6709\u627e\u5230|\u7121\u6cd5|\u9a8c\u8bc1\u7801|\u9a57\u8b49\u78bc|\u4eba\u673a\u9a8c\u8bc1|\u3067\u304d\u307e\u305b\u3093\u3067\u3057\u305f|\u898b\u3064\u304b\u308a\u307e\u305b\u3093\u3067\u3057\u305f|\u3067\u304d\u307e\u305b\u3093|\u0644\u0645 \u0623\u062a\u0645\u0643\u0646|\u062a\u0639\u0630\u0631|\u0644\u0645 \u0623\u062c\u062f|\u0644\u0645 \u064a\u062a\u0645 \u0627\u0644\u0639\u062b\u0648\u0631|\u0646\u062a\u0648\u0627\u0646\u0633\u062a\u0645|\u067e\u06cc\u062f\u0627 \u0646\u06a9\u0631\u062f\u0645|\u067e\u06cc\u062f\u0627 \u0646\u0634\u062f|\u0627\u0645\u06a9\u0627\u0646\u200c\u067e\u0630\u06cc\u0631 \u0646\u0628\u0648\u062f|\u0645\u0645\u06a9\u0646 \u0646\u0628\u0648\u062f/iu;
function snippetOnly(answer, visited, seen = null) {
  const text = String(answer || '');
  if (!visited.size || ![...visited].every((h) => SEARCH_HOST.test(h)) || !/\d/.test(text) || COULD_NOT.test(text)) return false;
  return !seen || [...numbersIn(text)].some((x) => seen.has(x));
}

// An answer in English to a task in another language (MSI rounds 7 and 8, de W16: "According to the Ristorante Esempio
// website ..."): the words outside quotes of a page are counted.
function inEnglish(answer, language) {
  const text = stripQuotes(answer);
  const scores = wordScores(text);
  if (['Arabic', 'Persian', 'Chinese', 'Japanese'].includes(language)) return (scores.English || 0) < 3 ? taskLanguage(text) === 'English' : scriptLanguage(text) !== language;
  // English prose around German names, streets and quoted words (MSI round 12, de W16 after two retries): only the small
  // words of the prose count, without words that start with a capital letter (names, and German nouns)
  const prose = wordScores(text.replace(/(?<![\p{L}])\p{Lu}[\p{L}'’-]*/gu, ' '), false);
  if ((prose.English || 0) < 3) return taskLanguage(text) === 'English';
  return prose.English > 1.5 * (prose[language] || 0);
}
const SNIPPET_NOTE = 'You opened only the results of a search engine: a snippet there can be old or cut. Open the source page (click the result or open_url its address) and take the facts from it, especially opening hours, prices, dates and phone numbers. If it cannot be opened, finish and say that the facts are from a search result snippet only.';

const stripQuotes = (text) => String(text || '').replace(/"[^"\n]*"|“[^”\n]*”|„[^“”\n]*[“”]|«[^»\n]*»|'[^'\n]{8,}'/g, ' ').replace(URL_RE, ' ');

// One more try for the model: no page read at all, only search results, or a site named that was never opened.
// -> { kind, note } or null
function judge(answer, { visited, asked, language = '', seenNumbers = null }) {
  // the language of the answer is the task's (from the user's words, webtask.js), never the pages': an English page made
  // the model answer a German task in English (MSI round 7, C3, W16). Quotes of a page may stay as they are.
  // twice: a small model answered the retry in English again (MSI round 10, de W16, the fourth round of C3)
  if (language && language !== 'English' && !asked.has('language2') && inEnglish(answer, language)) {
    return { kind: asked.has('language') ? 'language2' : 'language', note: `${asked.has('language') ? 'Your answer is STILL in English. ' : ''}Your answer is in English, but the user wrote the task in ${language}. Call finish again with the whole answer in ${language}; quotes of a page may stay in their own language. ${nativeReminder(language)}`.trim() };
  }
  if (snippetOnly(answer, visited, seenNumbers)) return asked.has('snippet') ? null : { kind: 'snippet', note: SNIPPET_NOTE };
  if (!visited.size && !asked.has('unread') && statesFacts(answer)) return { kind: 'unread', note: 'You did not open any page in this task, so nothing in your answer comes from the web. Open the pages first (search_web or open_url) and answer only from what they show. Never write numbers, prices or times that no page showed.' };
  const sites = visited.size ? sitesNotOpened(answer, visited) : [];
  if (sites.length && !asked.has('sites')) return { kind: 'sites', note: `Your answer names ${sites.map((x) => `"${x}"`).join(', ')}, but no page of ${sites.length > 1 ? 'these sites' : 'this site'} was opened in this task. Name only sites you opened, and take every figure from their pages, or open them now.` };
  return null;
}
// Brackets a link was taken out of: "()", "\uff08\uff09", "[]", "\u3010\u3011", "\u300c\u300d" go with the space before them (MSI round 12, de W17)
const withoutEmptyBrackets = (text) => String(text).replace(/[ \t]*(?:\([\s:]*\)|\uff08[\s:\uff1a]*\uff09|\[[\s:]*\]|\u3010\s*\u3011|\u300c\s*\u300d|\u300e\s*\u300f|<\s*>)/gu, '');
// A point of a list that held only a link that was taken out goes with it ("- ", "* ("; MSI 18 Dec 2026, de W07); a line
// the model wrote that way itself stays, and so does a rule ("---")
const EMPTY_POINT = /^\s*(?:[-*\u2022]|\d+[.)])(?:\s[\s()[\]<>:;,.*_\uff08\uff09\uff1a-]*)?$/u;
function withoutEmptyPoints(text, before) {
  const own = new Set(String(before).split('\n'));
  return String(text).split('\n').filter((x) => !EMPTY_POINT.test(x) || own.has(x)).join('\n');
}
// A phone number no page of the task showed is taken out of the answer, not only listed under it: a made-up number shown as
// a fact can send someone to the wrong line (MSI round 13, zh W07: "0800 111 0 111", a crisis line, as the "pharmacy
// hotline"). A short note in the answer's language stands in its place; a tel: link with it goes too. -> { text, removed }
const OPEN = /[(\uff08[]\s*$/;
const CLOSE = /^\s*[)\uff09\]]/;
function withoutPhones(answer, seen, language) {
  const text = String(answer).replace(/\[([^\]]*)\]\(tel:[^)]*\)/gi, '$1');
  const phones = phonesNotSeen(text, seen);
  let out = text;
  for (const p of [...phones].reverse()) {
    const bracketed = OPEN.test(out.slice(0, p.at)) && CLOSE.test(out.slice(p.end));
    out = out.slice(0, p.at).replace(/tel:\s*$/i, '') + phoneRemovedText(language, bracketed) + out.slice(p.end);
  }
  return { text: out, removed: phones.map((p) => p.text) };
}
// A sentence that proposes to try again at a time that is already over goes (MSI round 13, zh W17: "try again around
// November 2026", written in December 2026). today: the day number of webtask-dates.js. -> { text, removed }
const RETRY = /try (?:it )?again|try later|retry|check (?:again|back)|come back|later|erneut|noch ?einmal|nochmal|sp\u00e4ter|wieder|de nuevo|otra vez|m\u00e1s tarde|volver a|\u00e0 nouveau|de nouveau|r\u00e9essay|plus tard|revenir|di nuovo|riprov|pi\u00f9 tardi|tekrar|yeniden|daha sonra|\u0645\u0631\u0629 \u0623\u062e\u0631\u0649|\u0644\u0627\u062d\u0642\u0627|\u062f\u0648\u0628\u0627\u0631\u0647|\u0628\u0639\u062f\u0627|\u518d\u8bd5|\u91cd\u8bd5|\u518d\u6b21|\u518d\u67e5|\u7a0d\u540e|\u5c4a\u65f6|\u5230\u65f6|\u518d\u6765|\u518d\u770b|\u518d\u5c1d\u8bd5|\u518d\u5ea6|\u3082\u3046\u4e00\u5ea6|\u5f8c\u3067|\u6539\u3081\u3066/iu;
function withoutPastRetry(text, today) {
  if (today == null) return { text, removed: 0 };
  const pieces = String(text).split(/(?<=[\u3002\uff01\uff1f\n])|(?<=[.!?])(?=\s)/u);
  const kept = pieces.filter((x) => !(RETRY.test(x) && namesPast(x, today)));
  return kept.length && kept.length < pieces.length ? { text: kept.join('').replace(/^\s+/, ''), removed: pieces.length - kept.length } : { text, removed: 0 };
}
// What the app does with an answer that stays so. -> { answer, unverified } or null
function fix(answer, { visited, urls, seenNumbers, language, today = null }) {
  if (!visited.size) return statesFacts(answer) ? { answer: nothingReadText(language), unverified: unseenNumbers(answer, seenNumbers) } : null;
  const links = linksNotSeen(answer, urls);
  const snippet = snippetOnly(answer, visited, seenNumbers);
  // the site of a snippet was named by the search engine's page: the label above the answer says where it is from
  const sites = snippet ? [] : sitesNotOpened(answer, visited);
  const past = withoutPastRetry(answer, today);
  const phones = withoutPhones(past.text, seenNumbers, language);
  if (!links.length && !sites.length && !snippet && !phones.removed.length && !past.removed) return null;
  let text = snippet ? `${snippetText(language)}\n\n${phones.text}` : phones.text;
  for (const u of links) {
    const esc = u.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    text = text.replace(new RegExp(`\\[([^\\]]*)\\]\\(${esc}[^)]*\\)`, 'g'), '$1').replace(new RegExp(`<?${esc}>?`, 'g'), '');
  }
  return { answer: withoutEmptyPoints(withoutEmptyBrackets(text), answer).replace(/[ \t]+(?=[,.;:!?\u060c\u061b\u061f](?:\s|$)|[\u3001\u3002\uff0c\uff1b\uff1a\uff01\uff1f])/gu, '').replace(/[ \t]{2,}/g, ' ').trim(), unverified: [...phones.removed, ...links.map((u) => u.slice(0, 80)), ...sites] };
}

// a step as the chat shows steps ({ action, detail }, like the events of step()), before it is done
function stepOf(c, page) {
  const a = c.args || {};
  const el = page && a.element != null ? page.elements.find((e) => e.i === Number(a.element)) : null;
  const at = el ? `[${el.i}] ${short(el.label, 60)}` : a.element != null ? `[${short(a.element, 8)}]` : '';
  switch (c.name) {
    case 'open_url': return { action: 'open', detail: short(maskAddress(webUrl(a.url) || '') || a.url, 80) };
    case 'search_web': return { action: 'search', detail: short(a.query, 80) };
    case 'click': return { action: 'click', detail: at };
    case 'type_text': return { action: 'type', detail: `${at} = "${short(secretNumber(a.text) ? '' : a.text, 60)}"` };
    case 'select_option': return { action: 'select', detail: `${at} = "${short(a.option, 40)}"` };
    case 'scroll': return { action: 'scroll', detail: a.direction === 'up' ? 'up' : 'down' };
    case 'go_back': return { action: 'back', detail: '' };
    case 'read_page': return { action: 'read', detail: short(page && page.title, 60) };
    case 'read_section': return { action: 'read', detail: short((sectionsOf(page).find((x) => x.n === Number(a.section)) || {}).title || (page && page.title), 60) };
    case 'paste_workflow': return { action: 'paste', detail: short(a.template, 40) };
    default: return { action: short(c.name, 30), detail: '' };
  }
}

// host and path of an address, without query and fragment: what a declined link leads to (ar W15)
const targetOf = (url) => { try { const u = new URL(url); return `${u.hostname.replace(/^www\./, '')}${u.pathname.replace(/\/+$/, '')}`; } catch { return String(url || ''); } };
module.exports = { URL_RE, withoutEmptyBrackets, targetOf, short, inEnglish, parseCall, withoutThought, webUrl, sawPage, judge, fix, sitesNotOpened, linksNotSeen, madeUp, madeUpNote, snippetOnly, stepOf, keyOf, SEARCH_HOST };

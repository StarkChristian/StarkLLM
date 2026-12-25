// Rules of web tasks (docs/web-tasks.md) that do not depend on a language or on Electron:
//  * what must never reach the AI model or a page through it (card numbers, account numbers, codes);
//  * where data may go without a question: an address, a search or a text that the model wrote can carry what it read
//    before (a file, a mail, a page of a signed-in site), so it is looked at before it leaves (createFlow);
//  * which addresses change something when they are only opened;
//  * the user's site rules, also for subdomains;
//  * text of pages and files as the model may read it.
const { fold, isLeave } = require('./webtask-words');
const { saysDate } = require('./webtask-dates');

// "Example.ORG." -> "example.org"
const plainHost = (h) => String(h || '').toLowerCase().replace(/^\[|\]$/g, '').replace(/\.+$/, '');
const parsed = (url) => { try { return new URL(String(url)); } catch { return null; } };
const hostOf = (url) => { const u = parsed(url); return u ? plainHost(u.hostname) : ''; };

// The part of a host name one owner has ("www.shop.co.uk" -> "shop.co.uk"), without a list of all suffixes: where many
// people have a name under one domain, each name is a site of its own.
const SHARED = /(^|\.)(github\.io|gitlab\.io|pages\.dev|workers\.dev|web\.app|firebaseapp\.com|herokuapp\.com|netlify\.app|vercel\.app|blogspot\.[a-z.]+|wordpress\.com|azurewebsites\.net|cloudfront\.net|amazonaws\.com|ngrok\.io|ngrok-free\.app|trycloudflare\.com|glitch\.me|repl\.co|r2\.dev|onrender\.com|fly\.dev|surge\.sh|duckdns\.org|myshopify\.com)$/;
function siteOf(host) {
  const h = plainHost(host);
  if (!h || /^[\d.]+$/.test(h) || h.includes(':')) return h;
  const parts = h.split('.');
  if (SHARED.test(h)) return h;
  const n = parts.length > 2 && parts[parts.length - 1].length === 2 && parts[parts.length - 2].length <= 3 ? 3 : 2;
  return parts.slice(-n).join('.');
}
const sameSite = (a, b) => Boolean(a && b) && siteOf(a) === siteOf(b);

// The user's rules { host: 'allow' | 'block' }: a rule also holds for the subdomains, the most exact one counts.
function ruleFor(rules, host) {
  let h = plainHost(host);
  const own = rules && typeof rules === 'object' ? rules : {};
  const bare = h.replace(/^www\./, '');
  if (own[h] || own[bare]) return own[h] || own[bare];
  while (h.includes('.')) {
    h = h.slice(h.indexOf('.') + 1);
    if (!h.includes('.')) break;
    if (own[h] || own[`www.${h}`]) return own[h] || own[`www.${h}`];
  }
  return '';
}

// ── What only the user may enter ──
const digits = (s) => String(s || '').normalize('NFKC').replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x660)).replace(/[\u06f0-\u06f9]/g, (c) => String(c.charCodeAt(0) - 0x6f0));
function luhn(n) {
  let sum = 0;
  for (let k = 0; k < n.length; k++) {
    let d = Number(n[n.length - 1 - k]);
    if (k % 2) { d *= 2; if (d > 9) d -= 9; }
    sum += d;
  }
  return sum % 10 === 0;
}
function iban(s) {
  const t = s.slice(4) + s.slice(0, 4);
  let rest = 0;
  for (const c of t) { const v = /\d/.test(c) ? c : String(c.charCodeAt(0) - 55); for (const d of v) rest = (rest * 10 + Number(d)) % 97; }
  return rest === 1;
}
// 'card', 'account' or '': by the check digits of the number, so it does not depend on words
function secretNumber(text) {
  const s = digits(text);
  for (const m of s.matchAll(/(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)/g)) {
    const n = m[0].replace(/\D/g, '');
    if (/^97[89]/.test(n) && n.length === 13) continue; // a book number
    if (/^[2-6]/.test(n) && luhn(n)) return 'card';
  }
  // the grouped form is cut off where the sum is right: words may follow it
  for (const m of s.toUpperCase().matchAll(/(?<![A-Z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,40}/g)) {
    const n = m[0].replace(/ /g, '');
    for (let k = 15; k <= Math.min(34, n.length); k++) if (iban(n.slice(0, k))) return 'account';
  }
  return '';
}
// an answer in the chat that is nothing but a code
const looksSecret = (text) => secretNumber(text) || (/^\s*\d{3}[ -]?\d{3}\s*$/.test(digits(text)) ? 'code' : '');

// "?password=..&token=.." in the address of a page the user worked on
const SECRET_KEY = /pass|pwd|kennwort|otp|(^|[^a-z])(code|pin|tan|token|auth|key|session|sid)([^a-z]|$)|card|cvc|iban|secret/i;
function maskAddress(url) {
  const u = parsed(url);
  if (!u || (!u.search && !u.username && !u.password)) return String(url || '');
  u.username = '';
  u.password = '';
  for (const k of Array.from(u.searchParams.keys())) if (SECRET_KEY.test(k)) u.searchParams.set(k, '(hidden)');
  return u.href;
}

// ── Addresses that do something when they are opened ──
const CHANGES = /^(log-?out|sign-?out|log-?off|unsubscribe|opt-?out|delete|remove|destroy|cancel|confirm|approve|accept|decline|reject|activate|deactivate|disable|enable|vote|upvote|downvote|like|unlike|follow|unfollow|subscribe|buy|buy-?now|purchase|order|place-?order|pay|payment|send|publish|submit|transfer|verify|abmelden|loeschen|kuendigen|kaufen|bestellen|deconnexion|supprimer|eliminar|borrar|cancella|elimina|sil)$/i;
function changesByAddress(url) {
  const u = parsed(url);
  if (!u) return false;
  const part = (s) => { try { return decodeURIComponent(s); } catch { return s; } };
  const segments = u.pathname.split('/').filter(Boolean).map((s) => part(s).replace(/\.(php|aspx?|jsp|do|html?)$/i, ''));
  if (segments.some((s) => /^(log-?out|sign-?out|log-?off|unsubscribe)$/i.test(s))) return true;
  // the last word of a path with nothing else can be a page about it ("/order"): only with a parameter or a number
  const carries = Boolean(u.search) || segments.some((s) => /\d{3,}|^[0-9a-f-]{16,}$/i.test(s));
  if (segments.length && carries && CHANGES.test(segments[segments.length - 1])) return true;
  for (const [k, v] of u.searchParams) {
    if (/^(action|act|do|cmd|op|_method)$/i.test(k) && CHANGES.test(v)) return true;
    if (CHANGES.test(k) && v !== '' && k !== 'order') return true;
  }
  return false;
}

// ── Requests a click causes ──
// A request that asks for something although it is not a GET (a search, a price, statistics). A page that wants to can
// name its requests as it likes; the rule is there for honest pages on which the model presses the wrong thing.
const READS = /(^|[/_.-])(search|searches|suggest|suggestions?|autocomplete|typeahead|autosuggest|filter|filters|facets?|lookup|find|prices?|pricing|quote|calc|calculate|availability|variants?|recommendations?|related|track|tracking|tracker|collect|analytics|stats?|telemetry|metrics?|beacon|logs?|logging|rum|pixel|impressions?|pageviews?|consent|cookies?|csp|sentry|captcha|recaptcha|challenge|heartbeat|ping|translate|geo|geoip|i18n)([/_.?-]|$)/i;
function readsOnly({ url, body = '' }) {
  const u = parsed(url);
  if (!u) return false;
  const b = String(body || '').slice(0, 200000);
  if (/graphql|\/gql(\/|$)/i.test(u.pathname) || /^\s*[[{][\s\S]{0,400}"operationName"\s*:/.test(b)) {
    return b !== '' && !/(^|[^a-z])mutation[\s({]/i.test(b);
  }
  return READS.test(u.pathname);
}

// ── Where data may go ──
// letters and digits only, for finding a text inside another
const squeeze = (s) => fold(digits(s)).replace(/[^\p{L}\p{N}]+/gu, '');
const COPY = 24; // so many letters and digits in a row are not there by chance
function copied(text, from) {
  const t = squeeze(text);
  if (t.length < COPY) return false;
  for (let k = 0; k + COPY <= t.length; k += 1) if (from.includes(t.slice(k, k + COPY))) return true;
  return false;
}
const decoded = (s) => { try { return decodeURIComponent(String(s).replace(/\+/g, ' ')); } catch { return String(s); } };
const MAX_ADDRESS = 2000;
const SEARCH_ENGINE = /(^|\.)duckduckgo\.com$/;

// What a task has read and where that may go. task, previous: what the user wrote; terminal: files of the user are there;
// lookOnly: a scheduled run, nobody can be asked.
function createFlow({ task = '', previous = null, terminal = false, lookOnly = false } = {}) {
  const asked = [task, previous && previous.task].filter(Boolean).join('\n');
  const own = squeeze(asked);
  const ownWords = new Set(fold(digits(asked)).split(/[^\p{L}\p{N}]+/u).filter(Boolean));
  const urls = new Set();
  const hosts = new Set();
  for (const m of asked.matchAll(/https?:\/\/[^\s<>"'()]+/gi)) { const u = parsed(m[0].replace(/[.,;:!?]+$/, '')); if (u) { urls.add(u.href); hosts.add(plainHost(u.hostname)); } }
  for (const m of asked.matchAll(/(?<![\p{L}\p{N}@./-])((?:[\p{L}\p{N}](?:[\p{L}\p{N}-]{0,61}[\p{L}\p{N}])?\.)+\p{L}{2,24})(?![\p{L}\p{N}@])/giu)) { const h = hostOf(`https://${m[1]}`); if (h) hosts.add(h); }
  // the user's own data in the task: numbers of 5 digits or more (phone, customer number; not dates), e-mail addresses, and
  // its words. Sent to a host that neither the task nor a page brought up, they are asked about first (also in a host name)
  const taskNumbers = [...digits(asked).matchAll(/\d[\d\s()./-]{3,}\d/g)].map((m) => m[0])
    .filter((m) => !/^\d{4}[-./]\d{1,2}[-./]\d{1,2}$|^\d{1,2}[-./]\d{1,2}[-./]\d{2,4}$/.test(m.trim())).map((m) => m.replace(/\D/g, '')).filter((d) => d.length >= 5);
  const taskMails = [...fold(asked).matchAll(/[\p{L}\p{N}._%+-]+@[\p{L}\p{N}.-]+\.\p{L}{2,}/gu)].map((m) => m[0]);
  const taskWords = [...ownWords].filter((w) => w.length >= 4 && /^\p{L}+$/u.test(w));
  const linkedHosts = new Set(); // the hosts of those links
  const links = new Set(); // the addresses of links the pages of this task showed
  const visited = new Set(); // hosts opened in this task
  const texts = new Map(); // site -> what its pages said
  const secretFrom = new Set(); // what this task read that is the user's own: 'files', or the site it is from
  const approved = new Set(); // hosts the user allowed for this task
  const answers = []; // { text, site }: what the user answered in the chat
  let searches = false; // the user allowed searches with such words
  let read = false; // something that is not the user's own words was in the prompt
  if (terminal) { secretFrom.add('files'); read = true; }
  // the answer of the task before is in the prompt too, with what that task had read
  if (previous && previous.answer) { read = true; texts.set('previous', squeeze(previous.answer).slice(-60000)); }
  if (previous && previous.private) secretFrom.add('files');

  const isNamed = (host) => hosts.has(host) || hosts.has(host.replace(/^www\./, '')) || hosts.has(`www.${host}`);
  const isBare = (u) => (u.pathname === '/' || u.pathname === '') && !u.search && !u.hash && !u.port;
  // the same page with or without a "/" at the end, "www." and a place in the page
  const canon = (u) => `${plainHost(u.hostname).replace(/^www\./, '')}:${u.port}${u.pathname.replace(/\/+$/, '')}${u.search}`;
  // data of the user that is not from this site
  const foreign = (host) => [...secretFrom].some((x) => x === 'files' || !sameSite(x, host));
  const othersText = (host) => [...texts].filter(([s]) => s !== siteOf(host)).map(([, t]) => t).join(' ');
  const odd = (u) => {
    const tail = decoded(u.pathname + u.search + u.hash);
    const labels = plainHost(u.hostname).split('.');
    return tail.length > 200 || labels.length > 6 || labels.some((l) => l.length > 30) || tail.split(/[^\p{L}\p{N}]+/u).some((w) => w.length >= 32);
  };
  const inTask = (text) => { const t = squeeze(text); return !t || own.includes(t); };
  // a host the task did not bring up: not named, not opened, not linked, not of the same site as one of these
  const newHost = (host) => !SEARCH_ENGINE.test(host) && ![...hosts, ...visited, ...linkedHosts].some((h) => h === host || sameSite(h, host));
  // does the address carry the user's own task data? numbers and mails anywhere; words only in the host name, two or more
  // together that no page showed (a site named like one word of the task is no data)
  const carriesTaskData = (u, host) => {
    const all = fold(digits(decoded(`${host}/${u.pathname}${u.search}${u.hash}`)));
    const nums = all.replace(/\D/g, '');
    if (taskNumbers.some((d) => nums.includes(d)) || taskMails.some((m) => all.includes(m))) return true;
    const seen = squeeze(othersText(''));
    return host.split('.').some((label) => taskWords.filter((w) => label.includes(w) && !seen.includes(w)).length >= 2);
  };
  const words = (text) => fold(digits(text)).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  const answered = (text, host) => { const t = squeeze(text); return answers.some((a) => (!a.site || sameSite(a.site, host)) && squeeze(a.text).includes(t)); };

  const flow = {
    // the page the model is going to read. userWasThere: the user worked in the window (may have signed in)
    page(snap, { kind = '', userWasThere = false } = {}) {
      if (!snap) return;
      read = true;
      const host = hostOf(snap.url);
      const site = siteOf(host);
      if (host) visited.add(host);
      for (const l of [...(snap.links || []), ...(snap.elements || []).map((e) => e.href).filter(Boolean)]) { const u = parsed(l); if (u && links.size < 20000) { links.add(canon(u)); linkedHosts.add(plainHost(u.hostname)); } }
      const here = parsed(snap.url);
      if (here) links.add(canon(here));
      if (site && (userWasThere || kind || (snap.elements || []).some((e) => isLeave(e.label)))) secretFrom.add(site);
      if (SEARCH_ENGINE.test(host)) return; // what a search engine shows is public
      const seen = squeeze(`${snap.title || ''} ${snap.text || ''}`);
      const before = texts.get(site) || '';
      if (!before.includes(seen)) texts.set(site, (before + seen).slice(-60000));
    },
    more(url, text) { const site = siteOf(hostOf(url)); texts.set(site, ((texts.get(site) || '') + squeeze(text)).slice(-60000)); },
    userWasAt(url) { const s = siteOf(hostOf(url)); if (s) secretFrom.add(s); },
    answer(text, url) { answers.push({ text: String(text || ''), site: siteOf(hostOf(url)) }); },
    // Did the user give this text: in the task (or the one before it) or in an answer in the chat? Letters and digits count.
    // a date counts in any spelling: the app writes it the way the page does (MSI round 12, zh W01: "1980\u5e741\u67081\u65e5" -> 01.01.1980)
    fromUser(text) { const t = squeeze(text); return !t || own.includes(t) || answers.some((a) => squeeze(a.text).includes(t)) || saysDate(text, [asked, ...answers.map((a) => a.text)].join(' ')); },
    approve(host) { approved.add(plainHost(host)); },
    approveSearches() { searches = true; },
    // May this address be opened? '' yes, 'ask' only after the user's yes, 'no' never
    address(url) {
      const u = parsed(url);
      if (!u || u.href.length > MAX_ADDRESS) return 'no';
      const host = plainHost(u.hostname);
      if (u.username || u.password) return lookOnly ? 'no' : 'ask';
      if (urls.has(u.href)) return '';
      const named = isNamed(host);
      const known = links.has(canon(u));
      if (lookOnly) {
        if (!read) return '';
        if (changesByAddress(u.href)) return 'no';
        if (known) return '';
        const tail = decoded(u.pathname);
        return (named && !u.search && !u.hash && tail.length <= 80 && !copied(tail, othersText(''))) || (isBare(u) && visited.has(host)) ? '' : 'no';
      }
      if (changesByAddress(u.href)) return 'ask';
      if (approved.has(host) || known || !read) return '';
      if (foreign(host)) return isBare(u) && (named || visited.has(host)) ? '' : 'ask';
      if (newHost(host) && carriesTaskData(u, host)) return 'ask';
      const tail = decoded(u.pathname + u.search + u.hash);
      if (odd(u)) return 'ask';
      return copied(`${plainHost(u.hostname).replace(/\./g, ' ')} ${tail}`, othersText(host)) && !inTask(tail) ? 'ask' : '';
    },
    // The words of a search go to the search engine
    search(query) {
      const ws = words(query);
      const known = ws.every((w) => ownWords.has(w));
      if (lookOnly) {
        // before anything was read, the words can only be the task's or the model's own
        if (!read) { for (const w of ws) ownWords.add(w); return ''; }
        return known ? '' : 'no';
      }
      if (known || searches || !read) return '';
      return secretFrom.size ? 'ask' : '';
    },
    // A text typed into a page: the page can send it without any further click
    typing(text, url, { search = false } = {}) {
      const host = hostOf(url);
      const t = squeeze(text);
      if (t.length <= 3 || inTask(text) || words(text).every((w) => ownWords.has(w)) || answered(text, host)) return '';
      if (lookOnly) return search ? flow.search(text) : 'no';
      if (approved.has(host)) return '';
      // what the user answered for one site is not typed into another
      if (answers.some((a) => a.site && !sameSite(a.site, host) && squeeze(a.text).length > 3 && t.includes(squeeze(a.text)))) return 'ask';
      if (foreign(host)) return 'ask';
      return copied(text, othersText(host)) ? 'ask' : '';
    },
    get private() { return secretFrom.size > 0; },
  };
  return flow;
}

// ── Text of pages and files as the model may read it ──
// The same idea as sanitize_passage of the engine (backend/app/services/untrusted.py): no invisible characters, nothing
// that looks like a part of the conversation or the end of the frame it stands in.
const INVISIBLE = /[\u200b\u2060\ufeff\u00ad\u180e\u2061-\u2064\u3164\uffa0\u115f\u1160\u202a-\u202e\u2066-\u2069\u200e\u200f\u061c]|[\ufe00-\ufe0e]|\u034f|[\u{e0000}-\u{e01ef}]/gu;
const CONTROL = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/g;
const FRAME = /<\s*\/?\s*untrusted_[a-z_]*[^>]{0,60}>/gi;
const TEMPLATE = /<\|[^|<>\n]{1,40}\|>|\[\/?INST\]|<<\s*\/?SYS\s*>>|<\s*\/?\s*(?:start|end)_of_turn\s*>|<\s*\/?\s*(?:tool_call|tool_response|function_call|think|im_start|im_end)\s*>/gi;
function cleanUntrusted(text) {
  return String(text == null ? '' : text).replace(INVISIBLE, '').replace(/(?<=[A-Za-z0-9])[\u200c\u200d](?=[A-Za-z0-9])/g, '').replace(CONTROL, ' ')
    .replace(FRAME, '[marker removed]').replace(TEMPLATE, '[marker removed]');
}
// one line, for a name or a label
const cleanLine = (text, n = 200) => cleanUntrusted(text).replace(/[\s\u2028\u2029]+/g, ' ').trim().slice(0, n);

module.exports = { plainHost, siteOf, sameSite, ruleFor, secretNumber, looksSecret, maskAddress, changesByAddress, readsOnly, createFlow, cleanUntrusted, cleanLine, copied, squeeze };

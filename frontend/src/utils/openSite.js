// "Open starkllm.com", "mach die Seite ... auf", "was steht auf ...": a chat question that asks for a web page. The chat
// model can open nothing itself; code finds the address and the wish, the chat offers a button, and only its click opens
// or reads the page (docs/open-website-from-chat.md). No address from a letter or a pasted text: the message has to be
// a short wish of the user's own, and the engine checks the address against the letters marked as scams
// (POST /web-pages/check) before a button is shown.

// endings a name without "https://" or "www." may have; file endings that are also countries are left out (.md, .py ...)
const ENDINGS = ('com org net edu gov info biz io ai app dev tv online shop store site club blog news cloud eu '
  + 'de at ch li fr be lu es pt it tr ir af iq sa ae eg ma dz tn jo lb sy kw qa bh om ye ly sd cn hk tw sg jp kr uk ie us ca '
  + 'au nz in pk br mx ar cl co pe ve uy nl dk se no fi pl cz sk hu ro bg gr hr si ua ru az').split(' ');
const ENDING = ENDINGS.join('|');
const LABEL = '[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?';
// the character before: no letter, "@" (an e-mail address), path or dot
const ADDRESS = new RegExp(`(?<![\\p{Script=Latin}\\p{N}@._/\\\\-])(?:(https?://)[^\\s<>"'\u00ab\u00bb\u201c\u201d\u201e\u3001\u3002\uff0c()]+|(www\\.)?((?:${LABEL}\\.)+(?:${ENDING}))(?![\\p{Script=Latin}\\p{N}@_-]|\\.[a-z0-9])(/[^\\s<>"'\u00ab\u00bb\u201c\u201d\u3001\u3002\uff0c()]*)?)`, 'giu');
const EMAIL = /[\p{L}\p{N}._%+-]+@[\p{L}\p{N}.-]+/giu;

// spoken: "stark llm punkt com". The word for the dot and the ending as ten languages say (and dictation writes) them
const DOT = 'punkt|dot|point|punto|nokta|\u0646\u0642\u0637\u0629|\u0646\u0642\u0637\u0647|\u062f\u0627\u062a|\u062f\u0648\u062a|\u70b9|\u9ede|\u30c9\u30c3\u30c8';
const SPOKEN_ENDING = { kom: 'com', komm: 'com', '\u30b3\u30e0': 'com', '\u0643\u0648\u0645': 'com', '\u06a9\u0627\u0645': 'com', '\u06a9\u0648\u0645': 'com' };
const SPOKEN = new RegExp(`(?<![\\p{Script=Latin}\\p{N}])((?:[a-z0-9-]+\\s+){0,3}[a-z0-9-]+)\\s*(?:${DOT})\\s*(${[...ENDINGS, ...Object.keys(SPOKEN_ENDING)].join('|')})(?![\\p{Script=Latin}\\p{N}])`, 'giu');
// words before a spoken name that are not part of it
const NOT_NAME = new Set(('open go to visit show me the a page site website web please on at what is says say read look check launch '
  + '\u00f6ffne oeffne mach mache machst du kannst k\u00f6nnen sie bitte mal die der das den seite webseite internetseite auf von zu zeig zeige mir gehe geh rufe ruf steht was lies '
  + 'ouvre ouvrez ouvrir va vas sur le la les de du page moi affiche visite dit lis site s\'il te vous pla\u00eet '
  + 'abre abrir abra ve en el los p\u00e1gina pagina sitio dice lee por favor que qu\u00e9 hay muestra '
  + 'apri aprire vai su sul il sito cosa dice leggi mostra mostrami per favore c\'\u00e8 '
  + 'l\u00fctfen sitesini site sayfas\u0131n\u0131 a\u00e7 git bana').split(' '));

const word = (list) => `(?<![\\p{L}\\p{N}])(?:${list})(?![\\p{L}\\p{N}])`;
const OPEN = new RegExp([
  word('open|visit|go to|take me to|navigate to|launch|pull up|bring up|show me'),
  word('\u00f6ffne[nt]?|oeffne[nt]?|aufmachen|aufrufen|aufzumachen|aufzurufen|zeige?(?: mir)?|geh(?:e|en)? (?:mal )?(?:auf|zu)|besuche?|ansteuern'),
  '(?<![\\p{L}])(?:mach|ruf)(?:e|st|t|en)?(?![\\p{L}]).{0,80}(?<![\\p{L}])auf(?![\\p{L}])',
  word('ouvre|ouvrez|ouvrir|affiche[rz]?|va sur|allez sur|aller sur|visite[rz]?|montre(?:-moi|z-moi)?'),
  word('abre|abra|abrir|\u00e1breme|\u00e1brame|abrirme|ve a|vaya a|ir a|entra en|mu\u00e9strame|mu\u00e9streme|visita'),
  word('apri|apra|aprire|aprimi|aprirmi|vai su|vai a|vada su|andare su|mostrami|mi mostri|visita'),
  word('a\u00e7|a\u00e7ar|a\u00e7\u0131n|a\u00e7\u0131n\u0131z|a\u00e7abilir|a\u00e7sana|git|gider|g\u00f6ster|g\u00f6sterir|ziyaret et'),
  '\u6253\u5f00|\u6253\u958b|\u8bbf\u95ee|\u8fdb\u5165|\u6d4f\u89c8|\u524d\u5f80',
  '\u958b\u3044\u3066|\u958b\u304f|\u958b\u3051|\u958b\u304d|\u30a2\u30af\u30bb\u30b9|\u8868\u793a\u3057\u3066|\u898b\u305b\u3066',
  '(?<!\\p{L})(?:\u0627\u0641\u062a\u062d|\u0627\u0641\u062a\u062d\u064a|\u0627\u0641\u062a\u062d\u0648\u0627|\u062a\u0641\u062a\u062d|\u0641\u062a\u062d|\u0627\u0630\u0647\u0628 \u0625\u0644\u0649|\u0632\u0631|\u0627\u0639\u0631\u0636|\u0623\u0631\u0646\u064a)(?!\\p{L})',
  '\u0628\u0627\u0632 \u06a9\u0646|\u0628\u0627\u0632 \u0645\u06cc\u200c?\\s?\u06a9\u0646\u06cc|\u0628\u0627\u0632\u0634 \u06a9\u0646|\u0628\u0627\u0632 \u06a9\u0646\u06cc|\u0628\u0627\u0632 \u0628\u0634\u0647|\u0628\u0631\u0648 \u0628\u0647|\u0628\u0631\u0648 \u062a\u0648|\u0646\u0634\u0627\u0646 \u0628\u062f\u0647|\u0646\u0634\u0627\u0646\u0645 \u0628\u062f\u0647|\u0646\u0634\u0648\u0646 \u0628\u062f\u0647|\u0628\u0628\u0631 \u0628\u0647',
].join('|'), 'iu');
const READ = new RegExp([
  word("what(?:'s|\u2019s| is| does| do| are| can).{0,60}|read|summari[sz]e|summary|look (?:at|on|up)|check|tell me what|find out"),
  word('was (?:steht|sagt|gibt es|findet man|findest|bietet|ist)|lies|lesen|lese|fass(?:e|t)?|zusammenfass\\p{L}*|schau\\p{L}*|sieh|nachsehen|nachschauen|such\\p{L}*'),
  word("qu['\u2019]y a-t-il|qu['\u2019]est-ce qu\\p{L}*|que dit|que trouve-t-on|lis|lire|lisez|r\u00e9sume[rz]?|regarde[rz]?"),
  word('qu\u00e9 (?:hay|dice|pone|ofrece)|que (?:hay|dice|pone)|lee|lea|leer|resume|resuma|resumir|mira|mire'),
  word("cosa (?:c['\u2019]\u00e8|dice|offre)|che cosa .{0,20}|leggi|legga|leggere|riassumi|riassuma|riassumere|guarda|guardi"),
  word('ne yaz\u0131yor|neler var|ne var|ne diyor|oku|okur|\u00f6zetle|\u00f6zetler|bak|bakar'),
  '\u5199\u4e86\u4ec0\u4e48|\u6709\u4ec0\u4e48|\u8bf4\u4e86\u4ec0\u4e48|\u8bfb|\u603b\u7ed3|\u6982\u62ec|\u770b\u770b|\u770b\u4e00\u4e0b',
  '\u4f55\u304c\u66f8|\u4f55\u3068\u66f8|\u66f8\u3044\u3066\u3042|\u8aad\u3093\u3067|\u8981\u7d04|\u307e\u3068\u3081\u3066|\u898b\u3066|\u8abf\u3079\u3066',
  '\u0645\u0627\u0630\u0627 (?:\u064a\u0648\u062c\u062f|\u064a\u0642\u0648\u0644|\u0643\u062a\u0628|\u0641\u064a|\u0639\u0644\u0649)|\u0645\u0627 (?:\u0627\u0644\u0645\u0648\u062c\u0648\u062f|\u0627\u0644\u0645\u0643\u062a\u0648\u0628)|\u0627\u0642\u0631\u0623|\u0644\u062e\u0635|\u0644\u062e\u0651\u0635|\u0627\u0646\u0638\u0631',
  '\u0686\u0647 \u0646\u0648\u0634\u062a\u0647|\u0686\u06cc \u0646\u0648\u0634\u062a\u0647|\u0686\u06cc \u0647\u0633\u062a|\u0686\u0647 \u0686\u06cc\u0632\u06cc|\u0686\u06cc\u0633\u062a|\u0686\u06cc\u0647|\u0686\u06cc \u062f\u0627\u0631\u0647|\u0628\u062e\u0648\u0627\u0646|\u0628\u062e\u0648\u0646|\u062e\u0644\u0627\u0635\u0647|\u0646\u06af\u0627\u0647 \u06a9\u0646|\u0628\u0628\u06cc\u0646',
].join('|'), 'iu');

// not a wish to open: a refusal, the question whether an address is safe, and what stands in letters and messages of
// others (an amount, a code, a payment, a parcel). Such a message goes to the chat as before.
const NOT_A_WISH = new RegExp([
  word("don['\u2019]?t|do not|never|safe|secure|scam|phishing|fake|legit\\p{L}*|trust\\p{L}*|fraud\\p{L}*|virus"),
  word('nicht|niemals|nie|sicher|unsicher|betrug\\p{L}*|betr\u00fcg\\p{L}*|seri\u00f6s|unseri\u00f6s|gef\u00e4hrlich|vertrauensw\u00fcrdig|echt'),
  word("ne (?:pas|l'|ouvr\\p{L}*)|n['\u2019]ouvre\\p{L}*|jamais|arnaque\\p{L}*|s\u00fbr|fiable|s\u00e9curis\u00e9|dangereux"),
  word('no|nunca|segur[oa]|estafa|fiable|peligros[oa]|fraude'),
  word('non|mai|sicur[oa]|truffa|affidabile|pericolos[oa]'),
  word('a\u00e7ma|a\u00e7may\u0131n|gitme|g\u00fcvenli|g\u00fcvenilir|doland\u0131r\u0131c\u0131\\p{L}*|sahte'),
  '\u4e0d\u8981|\u522b\u6253\u5f00|\u5b89\u5168|\u8bc8\u9a97|\u9a97\u5c40|\u53ef\u9760|\u958b\u304b\u306a\u3044|\u5b89\u5168|\u8a50\u6b3a|\u602a\u3057\u3044',
  '(?<!\\p{L})(?:\u0644\u0627|\u0644\u0645|\u0622\u0645\u0646|\u0622\u0645\u0646\u0629|\u0627\u062d\u062a\u064a\u0627\u0644|\u0627\u062d\u062a\u064a\u0627\u0644\u064a|\u0645\u0648\u062b\u0648\u0642)(?!\\p{L})',
  '\u0628\u0627\u0632 \u0646\u06a9\u0646|\u0646\u0631\u0648|\u0627\u0645\u0646|\u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc|\u0645\u0639\u062a\u0628\u0631|\u0642\u0627\u0628\u0644 \u0627\u0639\u062a\u0645\u0627\u062f|\u062c\u0639\u0644\u06cc',
  '[\u20ac$\u00a3\u00a5\u20ba\ufdfc]\\s*\\d|\\d\\s*(?:[\u20ac$\u00a3\u00a5\u20ba\ufdfc]|eur\\b|usd\\b|euro\\p{L}*|dollar\\p{L}*)',
  word('paket|parcel|package|colis|paquete|pacco|kargo\\p{L}*|pay|payment|zahl\\p{L}*|bezahl\\p{L}*|payer|pagar|pagare|\u00f6de\\p{L}*|konto|account|iban|pin|tan'),
].join('|'), 'iu');

const MAX_WISH = 240;   // characters: a wish is short, a letter is not
const MAX_LINES = 2;
const MAX_SENTENCES = 3;

// { url, host } of an address, or null: only a web address of the internet, without a user name in front of the host
export function siteOf(address) {
  let url = null;
  try { url = new URL(/^https?:\/\//i.test(address) ? address : `https://${address}`); } catch { return null; }
  const host = url.hostname.toLowerCase();
  if (url.username || url.password || !/^(?:[a-z0-9-]+\.)+(?:[a-z]{2,}|xn--[a-z0-9-]+)$/.test(host)) return null;
  if (/\.(?:local|lan|internal|localhost|home\.arpa|test)$/.test(host)) return null;
  return { url: url.href, host: host.replace(/^www\./, '') };
}

// the text with a spoken address written out ("stark llm punkt com" -> "starkllm.com")
export function spokenAddress(text) {
  return String(text || '')
    .replace(/(?<![\p{L}\p{N}])stark[\s-]+l\s?l\s?m(?![\p{L}\p{N}])/giu, 'starkllm')
    .replace(SPOKEN, (whole, words, ending) => {
      const parts = words.split(/\s+/);
      let k = parts.length;
      while (k > 0 && !NOT_NAME.has(parts[k - 1].toLowerCase())) k -= 1;
      const name = parts.slice(k).join('').toLowerCase();
      if (!name) return whole;
      const end = ending.toLowerCase();
      return `${parts.slice(0, k).join(' ')}${k ? ' ' : ''}${name}.${SPOKEN_ENDING[end] || end}`;
    });
}

// The wish of a message: { url, host, kind: 'open' | 'read' }, or null. 'read': the question is about what the page says.
export function siteWish(message) {
  const text = String(message || '').trim();
  if (!text || text.length > MAX_WISH) return null;
  if (text.split(/\n+/).filter((l) => l.trim()).length > MAX_LINES) return null;
  const plain = spokenAddress(text).replace(EMAIL, ' ');
  const sites = new Map();
  let rest = plain;
  for (const m of plain.matchAll(ADDRESS)) {
    const site = siteOf(m[0].replace(/[.,;:!?\u061f\u060c\u061b\uff1f\uff01]+$/u, ''));
    rest = rest.replace(m[0], ' ');
    if (site && !sites.has(site.url)) sites.set(site.url, site);
  }
  if (sites.size !== 1) return null;
  if (rest.split(/[.!?\u061f\u3002\uff01\uff1f]+(?:\s|$)/u).filter((s) => /\p{L}{2}/u.test(s)).length > MAX_SENTENCES) return null;
  if (NOT_A_WISH.test(rest)) return null;
  const [site] = sites.values();
  if (READ.test(rest)) return { ...site, kind: 'read' };
  if (OPEN.test(rest)) return { ...site, kind: 'open' };
  return /[\p{L}\p{N}]/u.test(rest) ? null : { ...site, kind: 'open' }; // only an address
}

// The search of the question, for the browser the user sees (the same service the web search asks first)
export const searchAddress = (question) => `https://duckduckgo.com/?q=${encodeURIComponent(String(question || '').replace(/\s+/g, ' ').trim().slice(0, 300))}`;

// Why the web search of an answer gave nothing: 'blocked_by_check', 'no_results', 'unreachable', or ''. An older engine
// sends no reason: then an answer written by rule to a question with web search on means that nothing was found.
export function searchProblem(headers, searched) {
  if (!searched) return '';
  const reason = headers.get('X-Web-Failed');
  if (reason) return ['blocked_by_check', 'no_results', 'unreachable'].includes(reason) ? reason : 'unreachable';
  return reason === null && headers.get('X-Answer-Kind') === 'rule' ? 'no_results' : '';
}

// Opens the address after the user's click: in StarkLLM's own browser window where there is one ('own'), else in the
// browser of the system ('system'; the Mac, where the own one is off, and a page without the desktop app).
export async function openAddress(url, bridge) {
  if (!siteOf(url)) return { error: 'address' };
  if (bridge && bridge.openBrowser) {
    const r = await bridge.openBrowser(url);
    return r && r.ok ? { where: 'own' } : { error: (r && r.error) || 'failed' };
  }
  window.open(url, '_blank', 'noopener,noreferrer');
  return { where: 'system' };
}

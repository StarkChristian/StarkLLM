// News in n8n the way a user asks for it (owner's demo on Topol, 17 Dec 2026, qwen3:14b, German chat: "Erstelle mir
// einen n8n-Workflow … der jeden Morgen um 7:00 die wichtigsten Nachrichten-Schlagzeilen holt und sie mir als Text
// zeigt"): the mail template was chosen twice ("Feld to fehlt"), a feed address was made up (…/extern/1234567890.xml),
// and the headlines of a run that worked were never shown. Here: the words that ask to SHOW the news (not mail it), the
// well-known feeds a source name stands for, a made-up feed address, and the output of a run as text for the chat.
// Pure functions, no n8n here (n8n-simple.js and n8n-core.js use them).

// Public feeds, each checked on 17 Dec 2026 (HTTP 200 with an RSS, Atom or RDF document). A name the user gives without
// an address is one of these; any other source needs its address from the user. Reuters has no public feed any more.
const FEEDS = [
  { names: ['tagesschau', 'ard'], url: 'https://www.tagesschau.de/xml/rss2/' },
  { names: ['spiegel', 'der spiegel'], url: 'https://www.spiegel.de/schlagzeilen/index.rss' },
  { names: ['zeit', 'die zeit', 'zeit online'], url: 'https://newsfeed.zeit.de/index' },
  { names: ['faz', 'frankfurter allgemeine'], url: 'https://www.faz.net/rss/aktuell/' },
  { names: ['heise'], url: 'https://www.heise.de/rss/heise-atom.xml' },
  { names: ['dw', 'deutsche welle'], url: 'https://rss.dw.com/xml/rss-de-all' },
  { names: ['bbc', 'bbc news'], url: 'https://feeds.bbci.co.uk/news/rss.xml' },
  { names: ['bbc persian', 'bbc farsi', '\u0628\u06cc\u200c\u0628\u06cc\u200c\u0633\u06cc \u0641\u0627\u0631\u0633\u06cc', '\u0628\u06cc \u0628\u06cc \u0633\u06cc \u0641\u0627\u0631\u0633\u06cc'], url: 'https://feeds.bbci.co.uk/persian/rss.xml' },
  { names: ['bbc arabic', '\u0628\u064a \u0628\u064a \u0633\u064a \u0639\u0631\u0628\u064a'], url: 'https://feeds.bbci.co.uk/arabic/rss.xml' },
  { names: ['bbc chinese', 'bbc zhongwen'], url: 'https://feeds.bbci.co.uk/zhongwen/simp/rss.xml' },
  { names: ['bbc turkce', 'bbc türkçe'], url: 'https://feeds.bbci.co.uk/turkce/rss.xml' },
  { names: ['bbc mundo'], url: 'https://feeds.bbci.co.uk/mundo/rss.xml' },
  { names: ['new york times', 'nytimes', 'nyt'], url: 'https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml' },
  { names: ['guardian', 'the guardian'], url: 'https://www.theguardian.com/world/rss' },
  { names: ['npr'], url: 'https://feeds.npr.org/1001/rss.xml' },
  { names: ['al jazeera', 'aljazeera', '\u0627\u0644\u062c\u0632\u064a\u0631\u0629'], url: 'https://www.aljazeera.com/xml/rss/all.xml' },
  { names: ['le monde'], url: 'https://www.lemonde.fr/rss/une.xml' },
  { names: ['france 24', 'france24'], url: 'https://www.france24.com/fr/rss' },
  { names: ['el pais', 'el país'], url: 'https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada' },
  { names: ['ansa'], url: 'https://www.ansa.it/sito/ansait_rss.xml' },
  { names: ['repubblica', 'la repubblica'], url: 'https://www.repubblica.it/rss/homepage/rss2.0.xml' },
  { names: ['ntv', 'ntv türkiye'], url: 'https://www.ntv.com.tr/gundem.rss' },
  { names: ['nhk'], url: 'https://www3.nhk.or.jp/rss/news/cat0.xml' },
];
const squash = (s) => String(s || '').toLowerCase().replace(/\u200c/g, ' ').replace(/[-_.]+/g, ' ').replace(/\s+/g, ' ').trim();
const hostOf = (u) => { try { return new URL(String(u).trim()).hostname.toLowerCase().replace(/^www\d?\./, ''); } catch { return ''; } };
const domainOf = (h) => h.split('.').slice(-2).join('.');

// "Tagesschau", "tagesschau.de", "BBC News" -> the feed's address; null for anything else
function feedFor(name) {
  const s = squash(name).replace(/\s+(de|com|co uk|it|fr|es|jp|tr|net|org)$/, '').replace(/^(the|die|der)\s+/, '');
  if (!s || s.length > 40 || /[/:@]/.test(s)) return null;
  const f = FEEDS.find((x) => x.names.some((n) => squash(n) === s || squash(n).replace(/^(the|die|der)\s+/, '') === s));
  return f ? f.url : null;
}
// the known feed on the same site as an address (tagesschau.de/... -> the Tagesschau feed), or null
function feedOnSite(url) {
  const h = hostOf(url);
  if (!h) return null;
  const f = FEEDS.find((x) => domainOf(hostOf(x.url)) === domainOf(h));
  return f ? f.url : null;
}
// a feed address with a made-up number in it (…/extern/1234567890.xml): a run of counting digits or of one digit
const INVENTED_RE = /(?:0?1234|2345|3456|4567|5678|6789|9876|8765|7654|6543|5432|4321)\d*|(\d)\1{4,}/;
function invented(url) {
  let p;
  try { p = new URL(String(url).trim()); } catch { return false; }
  return INVENTED_RE.test(`${p.pathname}${p.search}`);
}
const KNOWN_TEXT = `Known feeds (give the name as url, StarkLLM puts in the address): ${['Tagesschau', 'Spiegel', 'Zeit', 'FAZ', 'heise', 'DW', 'BBC', 'BBC Persian', 'BBC Arabic', 'New York Times', 'Guardian', 'NPR', 'Al Jazeera', 'Le Monde', 'France 24', 'El Pais', 'ANSA', 'Repubblica', 'NTV', 'NHK'].join(', ')}. For any other source ask the user for its feed address; never make one up.`;

// the user wants to SEE the result (in the chat, as text), in the app's ten languages
const SHOW_RE = /\b(?:show|display|as (?:a )?text|in (?:the )?chat|tell me|zeig\w*|anzeig\w*|als text|nur (?:als )?text|im chat|mostr\w*|muestr\w*|muéstr\w*|como texto|montre\w*|affich\w*|en texte|come testo|göster\w*|metin olarak)\b|显示|给我看|文本|表示|見せ|テキスト|\u0646\u0634\u0627\u0646 \u0628\u062f\u0647|\u0646\u0645\u0627\u06cc\u0634|\u0627\u0639\u0631\u0636|\u0623\u0638\u0647\u0631|\u0643\u0646\u0635/i;
const MAIL_RE = /\b(?:e-?mails?|mail(?:s|ed|en)?|correo|courriel|e-?posta|posta elettronica)\b|邮件|メール|\u0627\u06cc\u0645\u06cc\u0644|\u0628\u0631\u064a\u062f/i;
// "ohne E-Mail", "without mail", "no email", "sin correo", "sans e-mail", "senza e-mail", "e-posta olmadan", …
const NO_MAIL_RE = /\b(?:ohne|without|no|not by|kein\w*|nicht per|sin|sans|pas de|pas par|senza|nessuna)\s+(?:e-?mails?|mail\w*|correo|courriel|e-?posta)\b|\be-?posta\s+(?:olmadan|yok)\b|不要邮件|不发邮件|メールなし|メールは不要|\u0628\u062f\u0648\u0646 (?:\u0627\u06cc\u0645\u06cc\u0644|\u0628\u0631\u064a\u062f)/i;
// does the text ask for a mail (and not "without mail")?
const withoutNoMail = (text) => String(text || '').replace(new RegExp(NO_MAIL_RE.source, 'gi'), ' ');
const asksMail = (text) => MAIL_RE.test(withoutNoMail(text));
const asksShow = (text) => SHOW_RE.test(String(text || '')) || NO_MAIL_RE.test(String(text || ''));

// ── the output of a run, as text for the chat ──
const MAX_ITEMS = 25;
const MAX_CHARS = 3000;
const clip = (s, n) => { const t = String(s == null ? '' : s).replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, ' ').trim(); return t.length > n ? `${t.slice(0, n - 1)}…` : t; };
// the items the last node gave: [{ json }] -> lines; headlines (title + link, as lists or one per item) as "- title (link)"
function itemsText(items) {
  const js = (items || []).map((x) => (x && typeof x === 'object' && x.json && typeof x.json === 'object' ? x.json : null)).filter(Boolean);
  if (!js.length) return '';
  const first = js[0];
  for (const k of ['headlines', 'text', 'message', 'summary']) if (typeof first[k] === 'string' && first[k].trim()) return clip(first[k], MAX_CHARS);
  if (Array.isArray(first.title)) {
    const links = Array.isArray(first.link) ? first.link : [];
    return first.title.slice(0, MAX_ITEMS).map((t, i) => `- ${clip(t, 200)}${links[i] ? ` (${clip(links[i], 300)})` : ''}`).join('\n');
  }
  if (js.some((j) => typeof j.title === 'string')) {
    return js.filter((j) => typeof j.title === 'string').slice(0, MAX_ITEMS).map((j) => `- ${clip(j.title, 200)}${typeof j.link === 'string' ? ` (${clip(j.link, 300)})` : ''}`).join('\n');
  }
  let raw = '';
  try { raw = JSON.stringify(js.slice(0, 5)); } catch { raw = ''; }
  return clip(raw, 1500);
}
// n8n's execution data (get_workflow_execution with includeData) -> { node, text } of the node that ran last, or null
function outputOf(data) {
  const rd = data && data.resultData;
  const runData = rd && rd.runData && typeof rd.runData === 'object' ? rd.runData : null;
  if (!runData) return null;
  const node = typeof rd.lastNodeExecuted === 'string' && runData[rd.lastNodeExecuted] ? rd.lastNodeExecuted : Object.keys(runData).pop();
  const runs = node ? runData[node] : null;
  const last = Array.isArray(runs) && runs.length ? runs[runs.length - 1] : null;
  const main = last && last.data && Array.isArray(last.data.main) ? last.data.main : [];
  const text = itemsText(main.find((x) => Array.isArray(x) && x.length) || []);
  return text ? { node: clip(node, 80), text } : null;
}
const SHOW_LINE = 'Show this output to the user now, as a list in your answer (titles with their links), in the language of the user\'s question; do not only say that it ran.';

module.exports = { FEEDS, feedFor, feedOnSite, invented, KNOWN_TEXT, asksMail, asksShow, withoutNoMail, outputOf, itemsText, SHOW_LINE };

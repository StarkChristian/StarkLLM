// The in-app help (2.8.1, "the user never gets lost"): pure helpers, no build tool needed, so node can test them.
//
// One source for every help text: frontend/help/<language>/<article>.md, one markdown file per article and language
// (the website's manual can be generated from the same files later). Each file is
//
//   ---
//   title: Chat
//   summary: One sentence for the search results.
//   keywords: ask, question, answer
//   ---
//   Intro paragraph.
//
//   ## Ask a question {#ask}
//
// The {#id} after a heading is its anchor: the same in every language, so a "?" button can open "chat#ask" whatever
// the interface language is. Links between articles are written [text](help:chat#ask).
// frontend/help/features.json lists every feature and settings page with the article (and anchor) that explains it;
// scripts/check-help.py fails CI when one of them has no article in one of the UI languages.

export const HELP_EVENT = 'starkllm-help';
export const TOUR_EVENT = 'starkllm-tour';

/** Opens the help centre at an article ("chat", "chat#ask"; nothing: the list of articles). */
export function openHelp(topic = '', target = globalThis) {
  try { target.dispatchEvent?.(new CustomEvent(HELP_EVENT, { detail: { topic } })); } catch { /* not in a browser */ }
}

/** Starts the guided tour (from the help centre). */
export function startTour(target = globalThis) {
  try { target.dispatchEvent?.(new CustomEvent(TOUR_EVENT)); } catch { /* not in a browser */ }
}

/** "chat#ask" -> { id: 'chat', anchor: 'ask' } */
export function splitTopic(topic) {
  const [id = '', anchor = ''] = String(topic || '').split('#');
  return { id: id.trim(), anchor: anchor.trim() };
}

const ANCHOR = /\s*\{#([a-z0-9-]+)\}\s*$/;

/** A help file: front matter (title, summary, keywords) and the markdown body. */
export function parseArticle(text) {
  const src = String(text || '').replace(/^\ufeff/, '').replace(/\r\n?/g, '\n');
  const meta = { title: '', summary: '', keywords: [] };
  let body = src;
  const m = src.match(/^---\n([\s\S]*?)\n---\n?/);
  if (m) {
    body = src.slice(m[0].length);
    for (const line of m[1].split('\n')) {
      const kv = line.match(/^(\w+):\s*(.*)$/);
      if (!kv) continue;
      const [, key, value] = kv;
      if (key === 'keywords') meta.keywords = value.split(/[,\u060c\u3001\uff0c]/).map((k) => k.trim()).filter(Boolean);
      else if (key === 'title' || key === 'summary') meta[key] = value.trim();
    }
  }
  return { ...meta, body: body.trim(), sections: sectionsOf(body) };
}

/** The headings with an anchor: [{ level, id, title }] */
export function sectionsOf(body) {
  const out = [];
  for (const line of String(body || '').split('\n')) {
    const h = line.match(/^(#{2,4})\s+(.*)$/);
    if (!h) continue;
    const a = h[2].match(ANCHOR);
    if (a) out.push({ level: h[1].length, id: a[1], title: h[2].replace(ANCHOR, '').trim() });
  }
  return out;
}

/** Strips the {#id} of a heading's text (the markdown renderer of the help centre uses it). */
export function headingAnchor(text) {
  const a = String(text || '').match(ANCHOR);
  return a ? { text: text.replace(ANCHOR, ''), id: a[1] } : { text, id: '' };
}

/**
 * The articles of a language from the files found by the build ({ './help/de/chat.md': text, ... } or any path that
 * ends in <lang>/<id>.md). A language without an article falls back to English, so the help is never empty.
 * Returns [{ id, lang, title, summary, keywords, body, sections }] in the order of `order` (ids), then by title.
 */
export function articlesFor(files, lang, order = [], source = 'en') {
  const byLang = {};
  for (const [path, text] of Object.entries(files || {})) {
    const m = String(path).match(/([\w-]+)[\\/]([\w-]+)\.md$/);
    if (!m) continue;
    (byLang[m[1]] ||= {})[m[2]] = text;
  }
  const ids = new Set([...Object.keys(byLang[source] || {}), ...Object.keys(byLang[lang] || {})]);
  const list = [...ids].map((id) => {
    const own = byLang[lang]?.[id];
    const text = own ?? byLang[source]?.[id];
    return { id, lang: own !== undefined ? lang : source, ...parseArticle(text) };
  });
  const rank = (id) => { const i = order.indexOf(id); return i < 0 ? order.length : i; };
  return list.sort((a, b) => rank(a.id) - rank(b.id) || a.title.localeCompare(b.title));
}

// Search: case, accents and the Arabic/Persian forms of a letter do not matter (Arabic and Persian yeh and kaf, teh
// marbuta and heh, alef with hamza or madda and plain alef), nor do the Hindi nukta (often left out when typing) and
// the chandrabindu written as an anusvara.
export function normalize(text) {
  return String(text || '')
    .toLocaleLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f\u064b-\u065f\u0670]/g, '')
    .replace(/[\u064a\u0649]/g, '\u06cc')
    .replace(/\u0643/g, '\u06a9')
    .replace(/\u0629/g, '\u0647')
    .replace(/[\u0622\u0623\u0625]/g, '\u0627')
    .replace(/\u093c/g, '')
    .replace(/\u0901/g, '\u0902')
    .replace(/\u200c/g, ' ');
}

/** Plain text of markdown: what the search reads and what a local model would be given. */
export function plainText(md) {
  return String(md || '')
    .replace(ANCHOR, '')
    .replace(/\{#[a-z0-9-]+\}/g, '')
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/[*_`>#]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Articles matching the words searched for, best first: every word must be found in the article; a word in the
 * title counts most, then keywords and summary, then the text. CJK has no spaces between words, so a word is a
 * substring. Returns null for an empty query (the help centre then shows all articles).
 */
export function searchArticles(articles, query) {
  const words = normalize(query).split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const hits = [];
  for (const a of articles || []) {
    const title = normalize(a.title);
    const keys = normalize([a.summary, ...(a.keywords || [])].join(' '));
    const text = normalize(plainText(a.body));
    let score = 0;
    let all = true;
    for (const w of words) {
      const s = (title.includes(w) ? 10 : 0) + (keys.includes(w) ? 4 : 0) + (text.includes(w) ? 1 : 0);
      if (!s) { all = false; break; }
      score += s;
    }
    if (all) hits.push({ article: a, score });
  }
  return hits.sort((x, y) => y.score - x.score).map((h) => h.article);
}

// ---------------------------------------------------------------------------------------------------------------
// Lucy's answers (2.8.1): "how do I ...?" answered from the help text ONLY, on this PC. The question is matched against
// every section of every article; words that stand in many sections count little, rare ones ("backup", "Sicherung",
// "备份") much (inverse document frequency), and the few words that only make a question ("how do I", "wie kann ich")
// not at all. Chinese and Japanese have no spaces: their runs of characters are read as pairs of characters.
// frontend/tests/fixtures/help-questions.json holds questions in every UI language that must find their article.

const CJK = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]/;
const CJK_RUN = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]+/g;
const COMMON = 0.25;     // a word in more than a quarter of the sections says little about the question
const UNKNOWN = 0.6;     // the weight of a word no section has, against a rare one that is found
const ENOUGH = 0.4;      // the share of the question's telling words a section must have to be an answer
// The words of a question that say nothing about its subject ("how do I", "wie kann ich", ...), normalized, in the
// fourteen UI languages (Arabic and Persian written as escapes: only translation files hold Arabic script).
const QUESTION_WORDS = new Set([
  '\u0628\u06af\u06cc\u0631\u0645', '\u0628\u0632\u0646\u0645', '\u0628\u0631\u0648\u0645',
  '\u0628\u062f\u0647\u0645', '\u0628\u0628\u06cc\u0646\u0645', '\u0628\u0633\u0627\u0632\u0645',
  '\u06a9\u0646\u06cc\u0645', '\u0634\u0648\u062f', '\u0645\u06cc\u0634\u0648\u062f', 'alla', 'al\u0131r\u0131m',
  'avec', 'bir', 'bitte', 'can', 'come', 'comment', 'como', 'con', 'cosa', 'could', 'cuando', 'dans', 'das', 'dei',
  'del', 'den', 'der', 'des', 'die', 'does', 'donde', 'dove', 'ederim', 'eine', 'einen', 'einer', 'est', 'faccio',
  'faire', 'fare', 'from', 'fur', 'gibt', 'hacer', 'hago', 'hangi', 'have', 'how', 'ich', 'icin', 'ile', 'into',
  'kann', 'konnen', 'las', 'les', 'los', 'mache', 'machen', 'make', 'mein', 'meine', 'meinen', 'meiner', 'meines',
  'mes', 'mia', 'miei', 'mine', 'mio', 'mis', 'mit', 'mochte', 'mon', 'muss', 'nas\u0131l', 'neden', 'nedir', 'need',
  'nerede', 'para', 'per', 'peux', 'por', 'posso', 'pour', 'puedo', 'puis', 'quando', 'que', 'quiero', 'quoi',
  'should', 'that', 'there', 'this', 'una', 'und', 'une', 'uno', 'voglio', 'von', 'wann', 'want', 'warum', 'was',
  'welche', 'welcher', 'welches', 'what', 'when', 'where', 'which', 'why', 'wie', 'with', 'wo', 'would',
  'yapar\u0131m', 'yap\u0131l\u0131r', 'your', '\u0627\u062e\u0631', '\u0627\u0631\u06cc\u062f', '\u0627\u0632',
  '\u0627\u0644\u06cc', '\u0627\u06cc\u0646', '\u0628\u0627', '\u0628\u0647', '\u0628\u06a9\u0646\u0645',
  '\u062f\u06cc\u06af\u0631', '\u0631\u0627', '\u0639\u0644\u06cc', '\u0639\u0646', '\u0641\u06cc',
  '\u0645\u0627\u0630\u0627', '\u0645\u0646', '\u0645\u06cc\u062e\u0648\u0627\u0647\u0645', '\u0647\u0644',
  '\u0686\u0631\u0627', '\u0686\u0637\u0648\u0631', '\u0686\u0637\u0648\u0631\u06cc',
  '\u0686\u06af\u0648\u0646\u0647', '\u06a9\u062c\u0627', '\u06a9\u0646\u0645', '\u06a9\u06cc\u0641',
  '\u06cc\u0645\u06a9\u0646\u0646\u06cc', '\u06cc\u06a9', '\u3059\u308b', '\u3068\u3099\u3046', '\u306b\u306f',
  '\u307e\u3059', '\u308b\u306b', '\u4ec0\u4e48', '\u53ef\u4ee5', '\u54ea\u91cc', '\u5982\u4f55', '\u600e\u4e48',
  '\u600e\u6837', '\u6211\u7684',
  // Portuguese
  'faco', 'fazer', 'meu', 'minha', 'meus', 'minhas', 'onde', 'posso', 'quero', 'qual', 'quais', 'preciso', 'um', 'uma',
  'dos', 'das', 'isso', 'esta', 'este',
  // Indonesian
  'bagaimana', 'cara', 'caranya', 'apa', 'apakah', 'saya', 'aku', 'bisa', 'dapat', 'mau', 'ingin', 'perlu', 'harus',
  'untuk', 'yang', 'dan', 'atau', 'dengan', 'di', 'ke', 'dari', 'mana', 'dimana', 'ini', 'itu', 'agar', 'supaya',
  // Russian (normalized: the breve is gone, so "moi" also stands for "moy")
  'как', 'где', 'что', 'мне', 'мои', 'моя', 'мое', 'мою', 'можно', 'могу', 'хочу', 'нужно', 'надо', 'для', 'или',
  'это', 'этот', 'чтобы', 'почему', 'когда', 'какои', 'какая', 'какие', 'свои', 'свою',
  // Hindi (normalized: no nukta, the chandrabindu written as the anusvara)
  'कैसे', 'क्या', 'कहां', 'क्यों', 'कौन', 'मैं', 'मुझे', 'मेरा', 'मेरी', 'मेरे', 'अपना', 'अपनी', 'अपने', 'करूं', 'करें',
  'करना', 'करते', 'सकता', 'सकती', 'सकते', 'हूं', 'हैं', 'में', 'लिए', 'चाहिए', 'चाहता', 'चाहती', 'होता', 'होती', 'कोई',
]);
// what stands between two words; the vowel signs of Hindi are marks (\p{M}), not letters, and belong to the word
const NOT_WORD = /[^\p{L}\p{N}\p{M}]+/u;
const PERSIAN_ENDING = /^\u0647\u0627(\u06cc)?(\u0645|\u062a|\u0634|\u0645\u0627\u0646|\u062a\u0627\u0646|\u0634\u0627\u0646)?$/;
const ARABIC_SCRIPT = /[\u0600-\u06ff]/;
const ARABIC_PREFIX = /^(\u0648\u0627\u0644|\u0628\u0627\u0644|\u0644\u0644|\u0627\u0644|\u0648|\u0628|\u0644|\u0641)(?=.{3})/;

/**
 * The search terms of a question: normalized words (long ones cut to their stem) and the pairs of characters of a
 * Chinese or Japanese run, in order: [{ term, cjk, run, at, word }].
 */
export function questionTerms(text) {
  const norm = normalize(text);
  const out = [];
  const seen = new Set();
  const add = (term, extra) => { if (!seen.has(term) && !QUESTION_WORDS.has(term)) { seen.add(term); out.push({ term, ...extra }); } };
  (norm.match(CJK_RUN) || []).forEach((run, r) => {
    if (run.length === 1) add(run, { cjk: true, run: r, at: 0 });
    for (let i = 0; i < run.length - 1; i++) add(run.slice(i, i + 2), { cjk: true, run: r, at: i });
  });
  for (const w of norm.replace(CJK_RUN, ' ').split(NOT_WORD)) {
    if ((w.length < 3 && !/^\p{N}+$/u.test(w)) || QUESTION_WORDS.has(w) || PERSIAN_ENDING.test(w)) continue;
    add(w.length >= 7 ? w.slice(0, w.length - 2) : w.length === 6 ? w.slice(0, 5) : w, { cjk: false, word: w });
  }
  return out;
}

/** Every section of every article, with the text the matching reads and the markdown the answer shows. */
export function helpSections(articles) {
  const out = [];
  for (const a of articles || []) {
    for (const part of String(a.body || '').split(/\n(?=#{2,4}\s)/)) {
      const head = part.match(/^#{2,4}\s+(.*)/);
      const { text: heading, id } = head ? headingAnchor(head[1]) : { text: a.title, id: '' };
      const markdown = (head ? part.slice(head[0].length) : part).trim();
      if (!markdown) continue;
      const text = plainText(markdown);
      out.push({
        topic: id ? `${a.id}#${id}` : a.id, article: a.id, lang: a.lang,
        title: head ? `${a.title}: ${heading.trim()}` : a.title,
        head: normalize(`${a.title} ${heading} ${(a.keywords || []).join(' ')}`), name: normalize(a.title),
        hay: normalize(text), text, markdown,
      });
      const last = out[out.length - 1];
      last.hayWords = wordsOf(last.hay);
      last.headWords = wordsOf(last.head);
      last.nameWords = wordsOf(last.name);
    }
  }
  return out;
}

// A short word (five letters or less, as the question writes it) is found only as a word of its own or with one more
// letter ("phone", "phones"), not inside a longer one ("backe" is not "Backend"); a stem and a pair of CJK characters may
// stand anywhere (German compounds: "sicherung" in "Sicherungskopie").
const wordsOf = (text) => text.split(NOT_WORD).filter(Boolean);
function has(s, term, part, whole = false) {
  // a title or keyword is also found by a longer form of it in the question ("telefon" for "telefonumu")
  if (part === 'head' && !CJK.test(term) && s.headWords.some((w) => w.length >= 4 && term.startsWith(w))) return true;
  if (!whole) return s[part].includes(term);
  return s[`${part}Words`].some((w) => w.startsWith(term) && w.length <= term.length + 1);
}
const inSection = (s, term, whole) => has(s, term, 'hay', whole) || has(s, term, 'head', whole);

// A word of the question that no section has may be a form the help writes differently (Turkish "yedeğini" for
// "yedek", Arabic with the article "al-"): shorter forms are tried, down to half the word and never under four
// letters. A word that still matches nothing stays: the help does not know it, which is what "not found" means.
function variants(word) {
  const out = [];
  const bare = String(word).replace(ARABIC_PREFIX, '');
  if (bare !== word && bare.length >= 3) out.push(bare);
  for (const base of new Set([word, bare])) {
    if (ARABIC_SCRIPT.test(base)) for (const cut of [1, 2]) if (base.length - cut >= 4) out.push(base.slice(0, base.length - cut));
    if (base.length >= 7) for (let n = base.length - 1; n >= Math.max(4, Math.ceil(base.length / 2)); n--) out.push(base.slice(0, n));
  }
  return out;
}

/**
 * The sections of the help that answer a question, best first: [{ topic, title, text, markdown, score }], and whether
 * the best one is good enough to be called an answer (found). Nothing found: Lucy says so and offers the support form.
 */
export function lucyFind(articles, question, { limit = 3 } = {}) {
  const sections = helpSections(articles);
  const n = sections.length || 1;
  const df = (term, whole = false) => sections.filter((s) => inSection(s, term, whole)).length;
  const terms = questionTerms(question).map((q) => {
    let term = q.term;
    const whole = !q.cjk && q.word.length <= 5;
    let count = df(term, whole);
    if (!count && !q.cjk) {
      for (const v of variants(q.word)) { const c = df(v); if (c) { term = v; count = c; break; } }
    }
    // a word the help does not have counts less than a rare word it has: often it is only a verb in another form
    return { ...q, term, whole: whole && term === q.word, df: count, idf: Math.log((n + 1) / (count + 0.5)) * (count ? 1 : UNKNOWN) };
  });
  // a pair of characters no section has, next to a pair that is found, is the seam between two words ("份我" in
  // "备份我的"), not a word the help lacks
  const known = (run, at) => terms.some((x) => x.cjk && x.run === run && x.at === at && x.df > 0);
  const seam = (w) => w.cjk && !w.df && (known(w.run, w.at - 1) || known(w.run, w.at + 1));
  // a word that stands in many sections still counts when it is what an article is about ("chat" in the title Chat)
  const topical = (w) => sections.some((s) => has(s, w.term, 'name', w.whole));
  const telling = terms.filter((w) => (w.df / n <= COMMON || topical(w)) && !seam(w));
  const total = telling.reduce((x, w) => x + w.idf, 0);
  if (!total) return { found: false, passages: [] };
  const scored = [];
  for (const s of sections) {
    let got = 0;
    let bonus = 0;
    let words = 0;
    for (const w of telling) {
      const inHead = has(s, w.term, 'head', w.whole);
      if (inHead || has(s, w.term, 'hay', w.whole)) { got += w.idf; words += 1; }
      if (inHead) bonus += w.idf;
      // the very word before one that only begins like it: Persian "poshtiban" (backup), not "poshtibani" (support)
      if (!w.cjk && s.headWords.includes(w.word)) bonus += w.idf / 10;
      if (has(s, w.term, 'name', w.whole)) bonus += w.idf;     // the article is about it
    }
    if (got) scored.push({ section: s, share: got / total, score: got + bonus, words });
  }
  scored.sort((x, y) => y.score - x.score);
  const best = scored[0];
  // an answer has enough of the question's weight, and at least as many of its telling words as it misses
  const found = Boolean(best && best.share >= ENOUGH && best.words * 2 >= telling.length);
  const passages = scored.slice(0, limit).filter((x) => x.share >= ENOUGH / 2)
    .map(({ section: s, score }) => ({ topic: s.topic, title: s.title, text: s.text, markdown: s.markdown, score }));
  return { found, passages };
}

/** The passages given to the local model (utils/support.js, POST /help/answer): title and text, nothing else. */
export function helpPassages(articles, question, { limit = 3 } = {}) {
  return lucyFind(articles, question, { limit }).passages.map(({ topic, title, text }) => ({ topic, title, text }));
}

// ---------------------------------------------------------------------------------------------------------------
// The support / suggestion form (2.8.1): the form shows `payload` exactly as it is sent (backend/app/services/
// help_support.py checks the same rules); technical details are in it only when the user ticked them; nothing can be
// sent in Offline or Confidential.

export const SUPPORT_KINDS = ['question', 'suggestion'];
export const MIN_MESSAGE = 10;
export const MAX_MESSAGE = 4000;
const EMAIL = /^[^\s@<>"',;]+@[^\s@<>"',;]+\.[^\s@<>"',;]{2,}$/;
export const DIAGNOSTIC_KEYS = ['app_version', 'platform', 'desktop_app', 'ui_language', 'privacy_level', 'model'];

/**
 * supportRequest({ kind, message, email, language, includeDiagnostics, diagnostics, level })
 *   -> { allowed, reason, payload }   reason: offline, confidential, empty, short, long, email ('' when allowed)
 */
export function supportRequest({ kind = 'question', message = '', email = '', language = 'en', includeDiagnostics = false,
  diagnostics = null, level = 'connected' } = {}) {
  if (level === 'offline' || level === 'confidential') return { allowed: false, reason: level, payload: null };
  const text = String(message).trim();
  const address = String(email || '').trim();
  const payload = { kind: SUPPORT_KINDS.includes(kind) ? kind : 'question', message: text };
  if (address) payload.email = address;
  payload.language = language;
  if (includeDiagnostics && diagnostics) {
    const picked = Object.fromEntries(DIAGNOSTIC_KEYS.filter((k) => diagnostics[k] !== undefined && diagnostics[k] !== null && diagnostics[k] !== '')
      .map((k) => [k, diagnostics[k]]));
    if (Object.keys(picked).length) payload.diagnostics = picked;
  }
  let reason = '';
  if (!text) reason = 'empty';
  else if (text.length < MIN_MESSAGE) reason = 'short';
  else if (text.length > MAX_MESSAGE) reason = 'long';
  else if ((payload.kind === 'question' && !address) || (address && (address.length > 254 || !EMAIL.test(address)))) reason = 'email';
  return { allowed: !reason, reason, payload };
}

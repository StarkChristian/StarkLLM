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
  try { target.dispatchEvent?.(new CustomEvent(HELP_EVENT, { detail: { topic } })); } catch (_) { /* not in a browser */ }
}

/** Starts the guided tour (from the help centre). */
export function startTour(target = globalThis) {
  try { target.dispatchEvent?.(new CustomEvent(TOUR_EVENT)); } catch (_) { /* not in a browser */ }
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
// marbuta and heh, alef with hamza or madda and plain alef).
export function normalize(text) {
  return String(text || '')
    .toLocaleLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f\u064b-\u065f\u0670]/g, '')
    .replace(/[\u064a\u0649]/g, '\u06cc')
    .replace(/\u0643/g, '\u06a9')
    .replace(/\u0629/g, '\u0647')
    .replace(/[\u0622\u0623\u0625]/g, '\u0627')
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

/**
 * The hook for Lucy (later, not in 2.8.1): "how do I ...?" answered by a local model from the help text ONLY.
 * Splits the articles into their sections and returns the ones that best match the question, as plain text with the
 * article and anchor they come from, so the answer can link to them. Nothing here leaves the PC.
 *   [{ topic: 'backup#backup', title, text }]
 */
export function helpPassages(articles, question, { limit = 3 } = {}) {
  const words = normalize(question).split(/\s+/).filter((w) => w.length > 2 || /[\u3000-\u9fff]/.test(w));
  const passages = [];
  for (const a of articles || []) {
    const parts = String(a.body || '').split(/\n(?=#{2,4}\s)/);
    for (const part of parts) {
      const head = part.match(/^#{2,4}\s+(.*)/);
      const { text: heading, id } = head ? headingAnchor(head[1]) : { text: a.title, id: '' };
      const text = plainText(part);
      const hay = normalize(`${a.title} ${heading} ${(a.keywords || []).join(' ')} ${text}`);
      const score = words.reduce((n, w) => n + (hay.includes(w) ? 1 : 0), 0);
      if (score) passages.push({ topic: id ? `${a.id}#${id}` : a.id, title: `${a.title}: ${heading.trim()}`, text, score });
    }
  }
  return passages.sort((x, y) => y.score - x.score).slice(0, limit).map(({ score, ...p }) => p);
}

/**
 * The hook for the support / suggestion form (later, not in 2.8.1). The form shows `payload` to the user exactly as it
 * would be sent; diagnostics are in it only when the user ticked them; nothing can be sent in Offline or Confidential.
 *   supportRequest({ message, includeDiagnostics, diagnostics, level }) -> { allowed, reason, payload }
 */
export function supportRequest({ message = '', includeDiagnostics = false, diagnostics = null, level = 'connected' } = {}) {
  if (level === 'offline' || level === 'confidential') return { allowed: false, reason: level, payload: null };
  const payload = { message: String(message).trim() };
  if (includeDiagnostics && diagnostics) payload.diagnostics = diagnostics;
  if (!payload.message) return { allowed: false, reason: 'empty', payload };
  return { allowed: true, reason: '', payload };
}

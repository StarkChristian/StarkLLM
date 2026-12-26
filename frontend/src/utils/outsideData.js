// "Outside data" in this chat (desktop/outside-data.js keeps the full rule): text that neither the user nor StarkLLM
// wrote. The chat page tells the desktop app content=true when the chat has read any of it; the desktop app marks the
// chat and keeps the mark (desktop/tool-policy.js), so this can only make the rules stricter. By where the text came
// from, never by what it says:
//  * an answer with sources: documents (also uploaded files and imported mails), web pages, web search results, the
//    result of a web task. A saved answer keeps them in sources; an answer of this session carries them in the fields
//    the live response headers fill (App.jsx: kbSources, wsSources, webSources, kbUsed, sourcesUsed, webService);
//  * a web task in the chat (its card, also while it runs; a saved one: sources.web_task);
//  * a picture the user added (its text is read by the model; a saved one: the question ends with "🖼 name", and its
//    answer keeps photo_check);
//  * text quoted from an earlier chat (memory entries of kind "chat", saved or live).
// The output of tools of n8n and other connections is marked by the desktop app itself.
const nonEmpty = (v) => (Array.isArray(v) ? v.length > 0 : Boolean(v) && typeof v === 'object' && Object.keys(v).length > 0);

// every field a live answer of this session carries its sources in (App.jsx fills them from the response headers)
const LIVE_LISTS = ['kbSources', 'wsSources', 'webSources'];

// A saved answer keeps an object of sources even when nothing was read (api/chat.py saves mode, language, speed, ...
// with every answer). These parts say nothing about text from outside; every other part that holds something does,
// also a part added later, so a new kind of source is never missed.
const OWN_PARTS = new Set(['mode', 'kb_used', 'used', 'cloud', 'memory', 'language', 'speed', 'cut', 'prompt_tokens',
  'warnings', 'waiting_warnings', 'unverified_quotes']);
const holds = (v) => v === true || nonEmpty(v) || (typeof v === 'string' && v.trim() !== '') || (typeof v === 'number' && v !== 0);

// a search service asked with the user's key that found pages (own_search.used: {service, reason, found}); without a
// count it counts as found
const searchFound = (v) => Boolean(v) && typeof v === 'object' && !v.reason && v.found !== 0;
// the memories of an answer that quote an earlier chat (chat_recall; utils/memory.js: kind "chat")
const quotesChat = (list) => Array.isArray(list) && list.some((x) => Boolean(x) && typeof x === 'object' && x.kind === 'chat');
// how a saved picture question ends (api/chat.py image_question): "<question>\n\n🖼 <file name>"
const SAVED_PICTURE = /\n\n\u{1F5BC}\uFE0F? [^\n]+$/u;

function sourcesRead(src) {
  if (Array.isArray(src)) return src.length > 0;
  if (!src || typeof src !== 'object') return false;
  if (src.kb_used === true || src.used === true) return true;
  return Object.entries(src).some(([k, v]) => {
    if (k === 'web_service') return searchFound(v);
    if (k === 'memory') return quotesChat(v);
    if (k === 'photo_check') return Array.isArray(v) || holds(v); // a picture's answer keeps it, also empty
    return !OWN_PARTS.has(k) && holds(v);
  });
}

// the saved shape (sources) and the live one (the fields of LIVE_LISTS, kbUsed, sourcesUsed, webService, memorySources)
function answerHasSources(m) {
  if (sourcesRead(m.sources)) return true;
  if (LIVE_LISTS.some((k) => nonEmpty(m[k]))) return true;
  if (m.kbUsed === true || m.sourcesUsed === true) return true;
  return searchFound(m.webService) || quotesChat(m.memorySources);
}

export function messageHasOutsideData(m) {
  if (!m || typeof m !== 'object') return false;
  if (m.role === 'assistant' && answerHasSources(m)) return true;
  if (m.webTask) return true;
  if (m.role === 'user' && (m.image || m.imageName || SAVED_PICTURE.test(String(m.content || '')))) return true;
  return false;
}

export const chatHasOutsideData = (messages) => Array.isArray(messages) && messages.some(messageHasOutsideData);

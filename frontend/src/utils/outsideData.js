// "Outside data" in this chat (desktop/outside-data.js keeps the full rule): text that neither the user nor StarkLLM
// wrote. The chat page tells the desktop app content=true when the chat has read any of it; the desktop app marks the
// chat and keeps the mark (desktop/tool-policy.js), so this can only make the rules stricter. By where the text came
// from, never by what it says:
//  * an answer with sources: documents (also uploaded files and imported mails), web pages, web search results, the
//    result of a web task. A saved answer keeps them in sources; an answer of this session carries them in the fields
//    the live response headers fill (App.jsx: kbSources, wsSources, webSources, kbUsed, sourcesUsed, webService);
//  * a web task in the chat (its card, also while it runs);
//  * a picture the user added (its text is read by the model).
// The output of tools of n8n and other connections is marked by the desktop app itself.
const nonEmpty = (v) => (Array.isArray(v) ? v.length > 0 : Boolean(v) && typeof v === 'object' && Object.keys(v).length > 0);

// every field an answer can carry its sources in, the saved shape and the live one
const SOURCE_LISTS = ['sources', 'kbSources', 'wsSources', 'webSources'];

function answerHasSources(m) {
  if (SOURCE_LISTS.some((k) => nonEmpty(m[k]))) return true;
  if (m.kbUsed === true || m.sourcesUsed === true) return true;
  return Boolean(m.webService) && typeof m.webService === 'object' && !m.webService.reason; // a search service answered
}

export function messageHasOutsideData(m) {
  if (!m || typeof m !== 'object') return false;
  if (m.role === 'assistant' && answerHasSources(m)) return true;
  if (m.webTask) return true;
  if (m.role === 'user' && (m.image || m.imageName)) return true;
  return false;
}

export const chatHasOutsideData = (messages) => Array.isArray(messages) && messages.some(messageHasOutsideData);

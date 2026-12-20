'use strict';

// What a question of a paired phone may ask of the engine (phonelink.js): its fields, the web search, the model.

// the fields of a chat request a phone may set (the apps send these); every other one is dropped, also one the engine learns later
const CHAT_FIELDS = new Set(['workspace_id', 'chat_id', 'message', 'stream', 'language', 'model', 'use_knowledge_base', 'today']);
// "use_web_search" (a question with a web search, which runs on this PC) is passed on only as exactly true or false, for a
// phone of these levels, while the app is connected: offline and confidential always win. The engine checks it once more.
const WEB_SEARCH = 'use_web_search';
const WEB_SEARCH_LEVELS = ['work', 'manage'];
const webSearchFor = (level, guard) => WEB_SEARCH_LEVELS.includes(level) && guard.getLevel() === 'connected';

// Drops every field the phone may not set, in place
function onlyAllowedFields(data, level, guard) {
  const web = typeof data[WEB_SEARCH] === 'boolean' && webSearchFor(level, guard);
  for (const f of Object.keys(data)) if (!CHAT_FIELDS.has(f) && !(web && f === WEB_SEARCH)) delete data[f];
}

// Ollama's cloud models run on Ollama's servers although StarkLLM talks to the local Ollama. The same rule as
// is_cloud_model in backend/app/core/netguard.py.
function isCloudModel(name) {
  const n = String(name || '').toLowerCase();
  if (!n) return false;
  return n.endsWith(':cloud') || n.endsWith('-cloud') || n.split('/').pop().includes(':cloud') || n.split(':').pop().includes('-cloud');
}

module.exports = { CHAT_FIELDS, isCloudModel, onlyAllowedFields, webSearchFor };

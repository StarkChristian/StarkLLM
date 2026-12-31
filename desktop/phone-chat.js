// What a phone may say to the engine's chat (phonelink.js, docs/android-companion.md): the fields of a question, the Stop
// of its own answers (both return the body the engine gets; what is wrong in it throws), and no cloud model.

// the fields of a chat request a phone may set (the apps send these); every other one is dropped, also one the engine learns later
const CHAT_FIELDS = new Set(['workspace_id', 'chat_id', 'message', 'stream', 'language', 'model', 'use_knowledge_base', 'today', 'request_id',
  'fresh_document_ids']);

// Stop: the phone makes up an id for its question and stops the answer with the same id. In both calls the paired device
// is put in front of it, so a phone's id never names an answer of another phone or of this PC.
const REQUEST_ID = /^[A-Za-z0-9-]{1,36}$/;
const requestIdOf = (device, id) => (typeof id === 'string' && REQUEST_ID.test(id) ? `phone:${device.id}:${id}` : null);

// the uploads the phone showed in this chat since the last answer (the engine's fresh_document_ids, at most 20)
const freshIdsOk = (v) => Array.isArray(v) && v.length <= 20 && v.every((n) => Number.isSafeInteger(n) && n > 0);

function question(device, raw) {
  const data = JSON.parse(raw.toString('utf8'));
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('not an object');
  for (const f of Object.keys(data)) if (!CHAT_FIELDS.has(f)) delete data[f];
  // an odd id is dropped: the question is answered, it only cannot be stopped by its id
  const id = requestIdOf(device, data.request_id);
  if (id) data.request_id = id;
  else delete data.request_id;
  // a list of another shape is dropped: the question is still answered, only without the hint
  if ('fresh_document_ids' in data && !freshIdsOk(data.fresh_document_ids)) delete data.fresh_document_ids;
  return data;
}

function stop(device, raw) {
  const data = JSON.parse(raw.toString('utf8'));
  const id = requestIdOf(device, data && data.request_id);
  if (!id) throw new Error('no id');
  return { request_id: id };
}

// Ollama's cloud models run on Ollama's servers although StarkLLM talks to the local Ollama. The same rule as
// is_cloud_model in backend/app/core/netguard.py.
function isCloudModel(name) {
  const n = String(name || '').toLowerCase();
  if (!n) return false;
  return n.endsWith(':cloud') || n.endsWith('-cloud') || n.split('/').pop().includes(':cloud') || n.split(':').pop().includes('-cloud');
}

module.exports = { CHAT_FIELDS, question, stop, isCloudModel };

// Where a model of the local Ollama runs. Ollama's cloud models are in the same list and answer at the same address on this
// PC, but run on Ollama's servers; a cloud model can have any name (ollama cp), so Ollama is asked. The same rule as
// model_host in backend/app/core/netguard.py.
const { classify, hostOf } = require('./netguard');

function cloudName(name) {
  const n = String(name || '').toLowerCase();
  return n.endsWith(':cloud') || n.endsWith('-cloud') || n.split('/').pop().includes(':cloud') || n.split(':').pop().includes('-cloud');
}

// what Ollama says about a model or an answer -> the other computer, '' for this PC
function remoteOf(entry) {
  if (!entry || typeof entry !== 'object' || !(entry.remote_host || entry.remote_model)) return '';
  const url = String(entry.remote_host || '');
  const host = hostOf(url.includes('://') ? url : `https:${'//'}${url}`) || 'ollama.com';
  return classify(host) === 'this_pc' ? '' : host;
}

// post(url, options): fetch through the network layer. -> { host: '' | 'ollama.com' ... } or { unknown: true }
async function modelHost({ model, post, baseUrl }) {
  if (cloudName(model)) return { host: 'ollama.com' };
  try {
    const res = await post(`${baseUrl}/api/show`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ model }) });
    if (!res.ok) return { unknown: true };
    const j = await res.json();
    if (!j || typeof j !== 'object') return { unknown: true };
    return { host: remoteOf(j) };
  } catch (e) {
    return { unknown: true };
  }
}

module.exports = { modelHost, remoteOf, cloudName };

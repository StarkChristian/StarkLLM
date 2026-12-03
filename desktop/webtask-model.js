// Can the chosen local AI model do a task (docs/web-tasks.md, "The model is checked before a task")? A web task or a
// task in a project folder is a chain of tool calls: a model without the "tools" capability cannot do one at all, and
// the measured small models (under about 14B) often repeat the same steps without finishing. Ollama on this PC is
// asked before the task starts (/api/show: capabilities and details.parameter_size), so the user is told at once
// instead of after minutes. Nothing is downloaded here, ever: the user is only told which kind of model fits.
// No Electron: the fetch of the network layer (post), Ollama's address and fs are passed in.
const { cloudName, remoteOf } = require('./model-host');

// "about 14B": Ollama reports 14.8B for qwen3:14b and 12.2B for a 12B model
const SMALL_BELOW = 13.5;

// "14.8B" -> 14.8, "770M" -> 0.77, anything else -> null
function billionsOf(text) {
  const m = /(?<![\p{L}\p{N}.])(\d+(?:\.\d+)?)\s*([bm])(?![\p{L}\p{N}])/iu.exec(String(text || ''));
  if (!m) return null;
  const n = parseFloat(m[1]);
  if (!(n > 0)) return null;
  return m[2].toLowerCase() === 'm' ? n / 1000 : n;
}

// The size Ollama names; without one, the size in the tag of the name ("qwen2.5:7b-instruct" -> 7). null: not known.
function sizeOf(show, model) {
  const said = billionsOf(show && show.details && show.details.parameter_size);
  if (said != null) return said;
  const tag = String(model || '').split('/').pop().split(':').slice(1).join(':');
  return billionsOf(tag.split(/[-_]/).find((part) => billionsOf(part) != null));
}

const sizeText = (billions) => (billions == null ? '' : billions >= 1 ? `${Math.round(billions * 10) / 10}B` : `${Math.round(billions * 1000)}M`);

// What Ollama says about a model -> 'no-tools' (cannot do a task), 'small' (may go in circles), 'ok', or 'unknown'
// (an Ollama that does not name capabilities and no size: nothing is held against the model).
function judge(show, model) {
  const caps = show && Array.isArray(show.capabilities) ? show.capabilities.map((c) => String(c).toLowerCase()) : null;
  const billions = sizeOf(show, model);
  const size = sizeText(billions);
  if (caps && !caps.includes('tools')) return { verdict: 'no-tools', size };
  if (billions != null && billions < SMALL_BELOW) return { verdict: 'small', size };
  return { verdict: caps || billions != null ? 'ok' : 'unknown', size };
}

async function showOf({ model, post, baseUrl }) {
  const res = await post(`${baseUrl}/api/show`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ model }) });
  if (!res.ok) return null;
  const j = await res.json();
  return j && typeof j === 'object' ? j : null;
}

// -> { verdict, size }. Ollama does not answer: 'unknown' (the start of the task says what is wrong with Ollama).
async function modelFit({ model, post, baseUrl }) {
  try {
    return judge(await showOf({ model, post, baseUrl }), model);
  } catch (e) {
    return { verdict: 'unknown', size: '' };
  }
}

// Models that are already on this PC and fit (tools, about 14B or more), to name them to the user: at most `limit`,
// the smallest fitting ones first. Only what is installed: nothing is looked up or downloaded.
async function suitableInstalled({ post, baseUrl, not = '', limit = 3, look = 8 }) {
  try {
    const res = await post(`${baseUrl}/api/tags`, { method: 'GET' });
    if (!res.ok) return [];
    const j = await res.json();
    const local = (Array.isArray(j && j.models) ? j.models : [])
      .map((m) => ({ name: String((m && (m.name || m.model)) || ''), entry: m }))
      .filter((m) => m.name && m.name !== not && !cloudName(m.name) && !remoteOf(m.entry))
      .map((m) => ({ ...m, billions: sizeOf(m.entry, m.name) }))
      .filter((m) => m.billions != null && m.billions >= SMALL_BELOW)
      .sort((a, b) => a.billions - b.billions)
      .slice(0, look);
    const found = [];
    for (const m of local) {
      if (found.length >= limit) break;
      const show = await showOf({ model: m.name, post, baseUrl }).catch(() => null);
      if (show && !remoteOf(show) && judge(show, m.name).verdict === 'ok' && Array.isArray(show.capabilities)) found.push(m.name);
    }
    return found;
  } catch (e) {
    return [];
  }
}

// The small models the user was told about and went on with: told once per model, kept in the profile folder.
function readToldSmall(file, fs) {
  try {
    const list = JSON.parse(fs.readFileSync(file, 'utf8'));
    return Array.isArray(list) ? list.filter((x) => typeof x === 'string').slice(0, 200) : [];
  } catch (e) {
    return [];
  }
}

function rememberToldSmall(file, fs, model) {
  const name = String(model || '').slice(0, 200);
  const list = readToldSmall(file, fs);
  if (!name || list.includes(name)) return list;
  const next = [...list, name].slice(-200);
  try { fs.writeFileSync(file, JSON.stringify(next, null, 1)); } catch (e) { /* told again next time */ }
  return next;
}

module.exports = { modelFit, judge, sizeOf, billionsOf, suitableInstalled, readToldSmall, rememberToldSmall, SMALL_BELOW };

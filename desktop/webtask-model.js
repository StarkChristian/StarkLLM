// Can the chosen local AI model do a task (docs/web-tasks.md, "The model is checked before a task")? A task is a
// chain of steps the model chooses. A model with the "tools" capability chooses them as tool calls. One without it
// cannot call tools: a task on websites then runs with JSON actions instead (webtask-small.js; profileOf below says
// so), and only a task in a project folder, whose file tools need real tool calls, does not start. The measured small
// models (under about 14B) often repeat the same steps without finishing. Ollama on this PC is asked before the task
// starts (/api/show: capabilities and details.parameter_size), so the user is told at once instead of after minutes.
// Nothing is downloaded here, ever: the user is only told which kind of model fits.
// No Electron: the fetch of the network layer (post), Ollama's address and fs are passed in.
const { cloudName, remoteOf } = require('./model-host');
const { byPictures, hardlyReads, MODIFIED } = require('./models');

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

// "about 9B and less" (docs/web-tasks.md, "Small models"): Ollama reports 8.2B for qwen3:8b; a 9B model is under 10
const LOOP_SMALL_BELOW = 10;
// families whose tool-call template in Ollama is known to go wrong with small sizes: these answer with JSON actions
const TOOL_TEMPLATE_DOUBT = /(^|\/)qwen3\.5([:-]|$)/i;

// How a task talks to the model (webtask-small.js): { verdict, size, json, small }.
//  json: the model answers with one flat JSON object per step instead of a tool call. Always for a model without the
//    "tools" capability (it cannot do anything else). For a model with tools of about 9B and less: when its family is
//    in TOOL_TEMPLATE_DOUBT, or when the setting says so (jsonActions: 'small' = every such model, 'off' = none of them;
//    the default is 'auto').
//  small: about 9B and less, or no tools and no size known: the sampling and the page view for small models.
function profileOf(show, model, settings = {}) {
  const fit = judge(show, model);
  const billions = sizeOf(show, model);
  const noTools = fit.verdict === 'no-tools';
  const small = billions != null ? billions < LOOP_SMALL_BELOW : noTools;
  const mode = ['small', 'off'].includes(settings && settings.jsonActions) ? settings.jsonActions : 'auto';
  const json = noTools || (small && fit.verdict !== 'unknown' && (mode === 'small' || (mode === 'auto' && TOOL_TEMPLATE_DOUBT.test(String(model || '')))));
  return { ...fit, json, small };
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
  } catch {
    return { verdict: 'unknown', size: '' };
  }
}

// -> { verdict, size, json, small }. Ollama does not answer: 'unknown', with tool calls as before.
async function modelProfile({ model, post, baseUrl, settings = {} }) {
  try {
    return profileOf(await showOf({ model, post, baseUrl }), model, settings);
  } catch {
    return { verdict: 'unknown', size: '', json: false, small: false };
  }
}

// The settings of tasks with small models, kept in the profile folder:
//   { jsonActions: 'auto' | 'small' | 'off', planner: 'same' | 'bigger' | 'off' }
// planner: who makes the plan of a small model: the model itself ('same', the default), a larger model that is already
// on this PC ('bigger'; without one, the model itself), or nobody ('off').
// A missing or broken file is the default.
function readModelSettings(file, fs) {
  try {
    const j = JSON.parse(fs.readFileSync(file, 'utf8'));
    return j && typeof j === 'object' && !Array.isArray(j) ? j : {};
  } catch {
    return {};
  }
}

const plannerOf = (settings) => (['bigger', 'off'].includes(settings && settings.planner) ? settings.planner : 'same');

// How well a model of this PC suits web tasks, for the badge in the model list (docs/web-tasks.md, "Small models"):
//  'good': tools and about 14B or more; 'limited': it can do simple tasks (small, or without tools: JSON actions);
//  'unsuitable': no chat model at all (an embedding model), or under 3B; '': not known, or not a model of this PC.
const TOO_SMALL_BELOW = 3;
function suitability(show, model) {
  if (!show || typeof show !== 'object' || cloudName(model) || remoteOf(show)) return '';
  const caps = Array.isArray(show.capabilities) ? show.capabilities.map((c) => String(c).toLowerCase()) : null;
  const billions = sizeOf(show, model);
  if (caps && !caps.includes('completion')) return 'unsuitable';
  if (billions != null && billions < TOO_SMALL_BELOW) return 'unsuitable';
  const verdict = judge(show, model).verdict;
  if (verdict === 'no-tools' || verdict === 'small') return 'limited';
  return verdict === 'ok' && caps ? 'good' : '';
}

// -> { name: 'good' | 'limited' | 'unsuitable' | '' } for the installed models named (at most 40; Ollama is asked with
// /api/show only, nothing is downloaded)
async function suitabilityOf({ models, post, baseUrl }) {
  const out = {};
  for (const name of [...new Set((Array.isArray(models) ? models : []).map((m) => String(m || '').slice(0, 200)).filter(Boolean))].slice(0, 40)) {
    out[name] = suitability(await showOf({ model: name, post, baseUrl }).catch(() => null), name);
  }
  return out;
}

// For the model the user chose: how it suits web tasks, and a stronger model that is already on this PC ('' when the
// chosen one is good, when nothing is known, or when there is none). Never a model that would have to be downloaded.
async function adviceFor({ model, post, baseUrl }) {
  const fit = suitability(await showOf({ model, post, baseUrl }).catch(() => null), model);
  const stronger = fit === 'limited' || fit === 'unsuitable' ? (await suitableInstalled({ post, baseUrl, not: model, limit: 1 }))[0] || '' : '';
  return { fit, stronger };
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
      .filter((m) => m.name && m.name !== not && !cloudName(m.name) && !remoteOf(m.entry) && !MODIFIED.test(m.name))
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
  } catch {
    return [];
  }
}

// An image model of this PC (Ollama names the capability "vision"), for the description of a web page that has nothing to
// read (webtask.js describe). The one the app chose for pictures (engine.js useModels), unless it hardly reads writing; then
// the best reader of pictures among at most `look` installed models (models.js); '' when there is none. Only what is
// installed: nothing is downloaded, and never a cloud model.
async function visionInstalled({ post, baseUrl, look = 12, chosen = process.env.DEFAULT_VISION_MODEL || '' }) {
  try {
    const res = await post(`${baseUrl}/api/tags`, { method: 'GET' });
    if (!res.ok) return '';
    const j = await res.json();
    const local = (Array.isArray(j && j.models) ? j.models : [])
      .map((m) => ({ name: String((m && (m.name || m.model)) || ''), entry: m }))
      .filter((m) => m.name && !cloudName(m.name) && !remoteOf(m.entry))
      .map((m) => m.name);
    const first = hardlyReads(chosen) ? [] : local.filter((name) => name === chosen || name === `${chosen}:latest`);
    const others = local.filter((name) => !MODIFIED.test(name)); // never an uncensored one by itself
    for (const name of [...new Set([...first, ...byPictures(others)])].slice(0, look)) {
      const show = await showOf({ model: name, post, baseUrl }).catch(() => null);
      const caps = show && !remoteOf(show) && Array.isArray(show.capabilities) ? show.capabilities.map((c) => String(c).toLowerCase()) : [];
      if (caps.includes('vision')) return name;
    }
    return '';
  } catch {
    return '';
  }
}

// The small models the user was told about and went on with: told once per model, kept in the profile folder.
function readToldSmall(file, fs) {
  try {
    const list = JSON.parse(fs.readFileSync(file, 'utf8'));
    return Array.isArray(list) ? list.filter((x) => typeof x === 'string').slice(0, 200) : [];
  } catch {
    return [];
  }
}

function rememberToldSmall(file, fs, model) {
  const name = String(model || '').slice(0, 200);
  const list = readToldSmall(file, fs);
  if (!name || list.includes(name)) return list;
  const next = [...list, name].slice(-200);
  try { fs.writeFileSync(file, JSON.stringify(next, null, 1)); } catch { /* told again next time */ }
  return next;
}

module.exports = { suitability, suitabilityOf, adviceFor, plannerOf, modelProfile, profileOf, readModelSettings, LOOP_SMALL_BELOW, modelFit, judge, sizeOf, billionsOf, suitableInstalled, visionInstalled, readToldSmall, rememberToldSmall, SMALL_BELOW };

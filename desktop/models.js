// Chooses the AI models from what is already installed in Ollama, so the first start downloads only what is
// missing. Found on a real Windows PC (8 Nov 2026): qwen3:14b, a Qwen 3.5 model and qwen3-embedding were
// installed, but the app downloaded qwen2.5:7b and llava (about 9 GB) because it only looked for exact names.

// The chat model part of this rule is also in the engine (backend/app/services/model_choice.py), for a chosen model that
// is missing later. Its tables are backend/app/core/model_ranking.json; test/models.test.js fails when they differ, and
// both are tested with the same cases (backend/tests/model_choice_cases.json). The picture model: services/picture_model.py.

const { grade } = require('./model-languages');

const DEFAULTS = { text: 'qwen2.5:7b', embedding: 'nomic-embed-text', vision: 'llava' };

// Higher is better. Matched against the model name and its Ollama family, first match wins.
const TEXT_RANK = [
  [/qwen3\.8|qwen38/, 95],
  [/qwen3\.5|qwen35/, 90],
  [/qwen3\.[0-9]/, 85],
  [/qwen3(?![.0-9]|-?embed)/, 80],
  [/gemma4/, 78],
  [/gemma3/, 70],
  [/llama3\.3|llama4/, 68],
  [/mistral-small|mistral-nemo|ministral/, 62],
  [/llama3\.[12]|llama3(?!\.)/, 60],
  [/phi4/, 58],
  [/qwen2\.5/, 55],
  [/mistral/, 50],
  [/deepseek-r1/, 50],
];
const EMBED_RANK = [
  [/qwen3-?embed/, 90],
  [/bge-m3/, 85],
  [/embeddinggemma/, 80],
  [/snowflake-arctic-embed2/, 75],
  [/mxbai-embed/, 65],
  [/nomic-embed/, 60],
];
// How well a model reads pictures of letters; the measurement is in model_ranking.json.
const VISION_RANK = [
  [/qwen4/, 95],
  [/qwen3\.[5-9]|qwen35/, 90],
  [/gemma4:(?:26|31)b/, 86],
  [/inkling-2/, 84],
  [/gemma3:(?:12|27)b/, 80],
  [/gemma4:12b/, 72],
  [/gemma4/, 76],
  [/qwen3-?vl/, 70],
  [/qwen2\.5-?vl/, 68],
  [/gemma3/, 60],
  [/minicpm-v/, 55],
  [/llama3\.2-vision|llama4|mistral-small/, 50],
  [/llava/, 1],
];
// read none of 122 letters: only used when no other installed model sees pictures
const HARDLY_READS = /llava/;
const hardlyReads = (name) => HARDLY_READS.test(String(name || '').toLowerCase());

const rank = (table, m) => {
  const key = `${m.name} ${m.family || ''}`.toLowerCase();
  for (const [re, score] of table) if (re.test(key)) return score;
  return 10;
};

// Ollama ":cloud" models run on Ollama's servers, not on this PC.
// Community copies whose safety training was removed or changed ("abliterated", "uncensored" ...) are never chosen
// automatically: the user can still pick one in the Model Hub, and a saved choice is kept. Found on the MSI test PC
// (16 Nov 2026): a fresh profile chose huihui_ai/Qwen3.8-abliterated although the official qwen3.8:27b was installed.
const MODIFIED = /abliterat|uncensor|jailbreak|nsfw|unfiltered|unaligned/i; // the same pattern as services/model_list.py
const isModified = (m) => MODIFIED.test(m.name);
// Image models describe pictures and do not hold a conversation about documents: never the chat model.
const VISION_ONLY = /llava|moondream|minicpm-v|vision|clip|ocr/i;
const isCloud = (m) => /(^|[:-])cloud(\b|$)/i.test(m.name) || /-cloud$/i.test(m.name.split(':')[1] || '');
const isEmbedding = (m) => (m.capabilities || []).includes('embedding') || /embed|bge-|nomic-bert|bert/i.test(`${m.name} ${m.family || ''}`);
const canChat = (m) => !isEmbedding(m) && !VISION_ONLY.test(m.name) && (!m.capabilities || m.capabilities.length === 0 || m.capabilities.includes('completion'));
const canSee = (m) => (m.capabilities || []).includes('vision') || /llava|-vl|vl:|vision|minicpm-v/i.test(m.name);

const GB = 1024 ** 3;

// A model fits on the graphics card if its file needs at most 90 % of the video memory; without a usable card it
// must fit in half of the RAM (the rest is for Windows, Docker and the app), and runs slower.
function fit(m, hw) {
  const vram = hw.vramBytes || 0;
  if (vram >= 4 * GB && m.size <= vram * 0.9) return 'gpu';
  if (m.size <= (hw.ramBytes || 8 * GB) * 0.5) return 'ram';
  return null;
}

// Billions of parameters from Ollama's "14.8B" / "751.63M"; without it, estimated from the file size.
const paramsB = (m) => {
  const match = String(m.parameterSize || '').trim().match(/^([0-9.]+)\s*([KMBT])?/i);
  if (!match) return m.size / 1e9;
  const unit = { K: 1e-6, M: 1e-3, B: 1, T: 1e3 }[(match[2] || 'B').toUpperCase()];
  return parseFloat(match[1]) * unit;
};

// Models below 3 billion parameters answer too poorly from documents; they only win when nothing larger fits.
const TINY_B = 3;
// A model that is poor in the user's language (model-languages.js) comes after all others that fit; model_choice.py
// has the same number. More than the graphics card counts (1000).
const POOR_IN_LANGUAGE = 2000;
// A model the user made from another one (`ollama create`, e.g. "starkllm-letters:v2" from qwen3:4b): the list knows its
// family, not its name. The app never makes it the chat model by itself while another chat model fits; the user picks it.
// Found on the test PC (2.9.0-beta.1): such a model, the newest of the list, ranked like qwen3 and became the chat model.
// model_choice.py has the same rule and number (more than the language and the graphics card count together).
const OWN_MODEL = 5000;
const ownModel = (table, m) => !table.some(([re]) => re.test(String(m.name).toLowerCase()))
  && table.some(([re]) => re.test(String(m.family || '').toLowerCase()));

function best(candidates, table, hw, { penalizeTiny = false, penalizeVisionOnly = false, penalizeOwn = false, poor = () => false } = {}) {
  const scored = candidates
    .map((m) => ({ m, where: fit(m, hw) }))
    .filter((x) => x.where)
    .map((x) => ({
      ...x,
      score: (x.where === 'gpu' ? 1000 : 0) + rank(table, x.m) * 10 + Math.min(paramsB(x.m), 40) * 3
        - (penalizeTiny && paramsB(x.m) < TINY_B ? 400 : 0)
        - (penalizeVisionOnly && /vl\b|vl:|-vl|vision|llava/i.test(x.m.name) ? 30 : 0)
        - (poor(x.m) ? POOR_IN_LANGUAGE : 0)
        - (penalizeOwn && ownModel(table, x.m) ? OWN_MODEL : 0),
    }))
    .sort((a, b) => b.score - a.score);
  return scored[0] || null;
}

// The installed model that reads pictures best: on the graphics card before the processor, then by VISION_RANK, the larger
// one of equals. One that hardly reads comes after all others, one that is poor at pictures in the language after the rest.
function bestPicture(candidates, hw, poor = () => false) {
  const score = (m) => (hardlyReads(m.name) ? -8000 : 0) - (poor(m) ? POOR_IN_LANGUAGE : 0)
    + (fit(m, hw) === 'gpu' ? 1000 : 0) + rank(VISION_RANK, m) * 10 + Math.min(paramsB(m), 40) / 5;
  return candidates.filter((m) => fit(m, hw)).sort((a, b) => score(b) - score(a))[0] || null;
}

// Names of installed models, the best reader of pictures first, modified ones last (the memory is not looked at).
const byPictures = (names) => {
  const score = (name) => rank(VISION_RANK, { name }) - (hardlyReads(name) ? 1000 : 0) - (isModified({ name }) ? 2000 : 0);
  return [...names].sort((a, b) => score(b) - score(a));
};

/**
 * installed: [{ name, size, family, parameterSize, capabilities }]
 * hw: { ramBytes, vramBytes }
 * saved: the previous choice ({ text, embedding, vision }) or null
 * existingIndex: documents were indexed before (the embedding model must then stay the same)
 * recommended: { text, vision } for this PC (model-tiers.js), used instead of the defaults when nothing suitable is
 *   installed (the first start on a new PC); model-tiers.js already chose it for the language
 * language, languages: the user's language and the table of model-languages.js; without them no model is judged by it
 * Returns { text, embedding, vision, pull: [names to download now], notes: [lines for the log],
 *   recommendedText: true when the recommended chat model is downloaded now }
 */
function chooseModels({ installed = [], hw = {}, saved = null, existingIndex = false, recommended = null, language = '', languages = null }) {
  const poor = (m) => grade(m.name, language, languages) === 'poor';
  const local = installed.filter((m) => !isCloud(m));
  const official = local.filter((m) => !isModified(m));
  const has = (name) => local.some((m) => m.name === name || m.name === `${name}:latest` || `${m.name}:latest` === name);
  const notes = [];
  const pull = [];
  let recommendedText = false;

  // Search model: fixed once documents exist, because the stored vectors only match the model that made them.
  let embedding;
  if (saved && saved.embedding) {
    embedding = saved.embedding;
  } else if (existingIndex) {
    embedding = DEFAULTS.embedding;
    notes.push(`documents already indexed: keeping the search model ${embedding}`);
  } else {
    const e = best(official.filter(isEmbedding), EMBED_RANK, { ...hw, vramBytes: 0, ramBytes: Math.max(hw.ramBytes || 0, 16 * GB) });
    embedding = e ? e.m.name : DEFAULTS.embedding;
    notes.push(e ? `search model ${embedding} is installed` : `no search model installed: ${embedding} will be downloaded`);
  }
  if (!has(embedding)) pull.push(embedding);

  // Chat model: the previous choice while it is still installed, otherwise the best installed one that fits.
  let text;
  if (saved && saved.text && has(saved.text)) {
    text = saved.text;
  } else {
    const t = best(official.filter(canChat), TEXT_RANK, hw, { penalizeTiny: true, penalizeVisionOnly: true, penalizeOwn: true, poor });
    if (t && paramsB(t.m) < TINY_B) notes.push(`installed chat models are small (largest fitting: ${t.m.name})`);
    if (t && paramsB(t.m) >= TINY_B) {
      text = t.m.name;
      notes.push(`chat model ${text} is installed (${t.where === 'gpu' ? 'fits the graphics card' : 'runs on the processor'})`);
    } else {
      text = (recommended && recommended.text) || DEFAULTS.text;
      recommendedText = Boolean(recommended && recommended.text);
      notes.push(`no suitable chat model installed: ${text} will be downloaded`);
      pull.push(text);
    }
  }

  // Image model: the best installed one that can see; otherwise the one recommended for this PC (without a
  // recommendation llava), downloaded with the first image (not now). It is chosen again at every start, because the app
  // has no setting for it: what is saved is only the choice of the start before, and it kept llava on PCs that got a
  // better one later. Only a modified model is kept, which the app never chooses itself.
  let vision;
  const kept = saved && saved.vision && has(saved.vision) ? saved.vision : '';
  const seen = bestPicture(official.filter(canSee), hw, (m) => grade(m.name, language, languages, 'pictures') === 'poor');
  if (kept && isModified({ name: kept })) {
    vision = kept;
  } else if (seen && (!kept || hardlyReads(kept) || !hardlyReads(seen.name))) {
    vision = seen.name;
    notes.push(`image model ${vision} is installed`);
  } else if (kept) {
    vision = kept;
  } else {
    vision = (recommended && recommended.vision) || DEFAULTS.vision;
    notes.push(`no image model installed: ${vision} is downloaded with the first image`);
  }
  if (hardlyReads(vision)) notes.push(`image model ${vision} hardly reads writing; ${(recommended && recommended.vision) || 'another one'} is recommended for this computer`);

  return { text, embedding, vision, pull, notes, recommendedText };
}

/**
 * The models for a start without Ollama (it is not installed or does not answer) and without an earlier choice: the ones
 * chooseModels would download on this PC, so the app, the health page and a later download name the same model. Nothing is
 * installed, so nothing is judged by what is there. Returns { text, embedding, vision }.
 */
function modelsWithoutOllama({ hw = {}, existingIndex = false, recommended = null, language = '', languages = null }) {
  const { text, embedding, vision } = chooseModels({ installed: [], hw, existingIndex, recommended, language, languages });
  return { text, embedding, vision };
}

module.exports = { chooseModels, modelsWithoutOllama, byPictures, hardlyReads, DEFAULTS, TEXT_RANK, VISION_RANK, VISION_ONLY, HARDLY_READS, MODIFIED, isModified };

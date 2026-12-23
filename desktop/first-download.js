// How much the first start downloads in all on a PC without Ollama: Ollama itself and the AI models chosen for this
// PC. The start page names the size of Ollama, and later the size of each model; this is the one figure before any of
// it begins ("about 11 GB"), so nobody on a slow or metered line is surprised after the first 2 GB.
const OLLAMA_GB = 2; // the installer of Ollama, as the start page names it ("about 2 GB")

// "2.5 GB", "274 MB" (model_tiers.json, sizes) in GB; null for anything else
function inGb(size) {
  const m = /^(\d+(?:\.\d+)?) (GB|MB)$/.exec(String(size || ''));
  if (!m) return null;
  return m[2] === 'GB' ? Number(m[1]) : Number(m[1]) / 1024;
}

/**
 * The total as a text in whole GB, rounded up ("11 GB"), or null when the size of one of the models is not known
 * (a wrong total is worse than none). models: the names chosen for chat, search and images; a name counts once.
 * sizeOf(name): the size text of a model, or null.
 */
function firstDownloadTotal({ models = [], sizeOf, ollamaGb = OLLAMA_GB } = {}) {
  const names = [...new Set(models.filter(Boolean).map((n) => String(n).replace(/:latest$/, '')))];
  if (!names.length || typeof sizeOf !== 'function') return null;
  let sum = ollamaGb;
  for (const name of names) {
    const gb = inGb(sizeOf(name));
    if (gb === null) return null;
    sum += gb;
  }
  return `${Math.ceil(sum - 1e-9)} GB`;
}

/**
 * The total for this PC at a start without Ollama, or null: when this PC had a first start before (saved: its choice
 * of models, which may still be on the disk), when the three models are not chosen, or when a size is not known.
 * The engine start puts the models it chose into the environment (engine.js useModels).
 */
function firstDownloadHere({ saved, engineDir, env = process.env } = {}) {
  if (saved) return null;
  const models = [env.DEFAULT_TEXT_MODEL, env.DEFAULT_EMBEDDING_MODEL, env.DEFAULT_VISION_MODEL];
  if (!models.every(Boolean)) return null;
  try {
    const modelTiers = require('./model-tiers');
    const file = modelTiers.tiersFile(engineDir);
    return firstDownloadTotal({ models, sizeOf: (name) => modelTiers.sizeOf(file, name) });
  } catch {
    return null;
  }
}

module.exports = { firstDownloadTotal, firstDownloadHere, inGb, OLLAMA_GB };

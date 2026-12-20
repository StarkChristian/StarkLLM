// Uncensored models: models whose refusals were removed by others (the list is backend/app/core/model_list.json).
// They are never chosen or recommended by the program. This file is only for showing them: the closed section of the
// Model Hub, the mark next to the model name and the version of Ollama they need. Pure, node tests it
// (tests/uncensored.test.mjs).

// the same pattern as the engine (services/model_list.py MODIFIED) and the desktop app (desktop/models.js)
const MODIFIED = /abliterat|uncensor|jailbreak|nsfw|unfiltered|unaligned/i;

export const isUncensoredName = (name) => MODIFIED.test(String(name || ''));

// only text models are uncensored entries (the engine refuses anything else when it reads the list: model_list.py check);
// the page shows no generator of pictures, video or sound even if one slipped into a catalog
const GENERATOR = /flux|diffusion|sdxl|\bsd3|\bwan\d|video|svd|animate|tts|whisper|audio|music|speech|voice|dall-?e|imagen|image-gen|text2img|txt2img/i;
export const isTextModel = (m) => !!m && (m.purpose === undefined || m.purpose === 'chat') && !GENERATOR.test(String(m.name || ''));

/** The models of the catalog that are uncensored, the one for this PC's graphics card first (the engine's gpu_class),
 *  then by the size of the card they are made for; an installed one stays where its card puts it. */
export function uncensoredList(catalog, gpuClass) {
  const order = { none: 0, 8: 1, 12: 2, 24: 3 };
  return (catalog || [])
    .filter((m) => m && (m.uncensored || isUncensoredName(m.name)) && isTextModel(m))
    .map((m, i) => ({ m, i }))
    .sort((a, b) => (b.m.gpu_class === gpuClass) - (a.m.gpu_class === gpuClass)
      || (order[a.m.gpu_class] ?? 9) - (order[b.m.gpu_class] ?? 9) || a.i - b.i)
    .map((x) => ({ ...x.m, fits_this_pc: x.m.fits_this_pc ?? x.m.gpu_class === gpuClass }));
}

/** What the page shows: a PC without a card or with less than 8 GB of graphics memory is offered none of them (the engine
 *  says it: offered), only one that is already installed stays in the list. */
export const offeredHere = (models) => (models || []).filter((m) => m.offered !== false || m.is_installed);

/** Nothing is offered to this PC: the page says why. */
export const noneOffered = (models) => (models || []).length > 0 && models.every((m) => m.offered === false);

/** The catalog without the uncensored models: what the normal list and its categories show. */
export const withoutUncensored = (catalog) => (catalog || []).filter((m) => !(m && (m.uncensored || isUncensoredName(m.name))));

/** The Ollama version a model needs when this PC's is older (the engine says it: needs_ollama), else ''. */
export const neededOllama = (model) => (model && model.needs_ollama) || '';

// ── what OUR test showed (new fields of backend/app/core/model_list.json: measured, facts, good_for, not_for) ──
const FACT_ORDER = ['persian', 'german', 'handwriting', 'hard_print'];

/** The facts of a model's card as [kind, value] in a fixed order; a model that was not measured has none. Plain numbers
 *  from the file, nothing worked out or rounded up here. */
export function testFacts(model) {
  const f = (model && model.measured && model.facts) || {};
  const out = [];
  if (f.as_normal) out.push(['as_normal', true]);
  for (const k of FACT_ORDER) if (Number.isFinite(f[k])) out.push([k, f[k]]);
  if (Number.isFinite(f.tools_passed) && Number.isFinite(f.tools_total)) out.push(['tools', [f.tools_passed, f.tools_total]]);
  if (Number.isFinite(f.tokens_per_s) && Number.isFinite(f.tokens_gb)) out.push(['speed', [f.tokens_per_s, f.tokens_gb]]);
  return out;
}

/** The day of the newest measurement among the models ('' when none was measured). */
export const testDate = (models) => (models || []).map((m) => m && m.measured).filter(Boolean).sort().pop() || '';

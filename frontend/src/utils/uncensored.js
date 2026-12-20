// Uncensored models: models whose refusals were removed by others (the list is backend/app/core/model_list.json).
// They are never chosen or recommended by the program. This file is only for showing them: the closed section of the
// Model Hub, the mark next to the model name and the version of Ollama they need. Pure, node tests it
// (tests/uncensored.test.mjs).

// the same pattern as the engine (services/model_list.py MODIFIED) and the desktop app (desktop/models.js)
const MODIFIED = /abliterat|uncensor|jailbreak|nsfw|unfiltered|unaligned/i;

export const isUncensoredName = (name) => MODIFIED.test(String(name || ''));

/** The models of the catalog that are uncensored, the one for this PC's graphics card first (the engine's gpu_class),
 *  then by the size of the card they are made for; an installed one stays where its card puts it. */
export function uncensoredList(catalog, gpuClass) {
  const order = { none: 0, 8: 1, 12: 2, 24: 3 };
  return (catalog || [])
    .filter((m) => m && (m.uncensored || isUncensoredName(m.name)))
    .map((m, i) => ({ m, i }))
    .sort((a, b) => (b.m.gpu_class === gpuClass) - (a.m.gpu_class === gpuClass)
      || (order[a.m.gpu_class] ?? 9) - (order[b.m.gpu_class] ?? 9) || a.i - b.i)
    .map((x) => ({ ...x.m, fits_this_pc: x.m.fits_this_pc ?? x.m.gpu_class === gpuClass }));
}

/** The catalog without the uncensored models: what the normal list and its categories show. */
export const withoutUncensored = (catalog) => (catalog || []).filter((m) => !(m && (m.uncensored || isUncensoredName(m.name))));

/** The Ollama version a model needs when this PC's is older (the engine says it: needs_ollama), else ''. */
export const neededOllama = (model) => (model && model.needs_ollama) || '';

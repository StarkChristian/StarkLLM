// Recipes of a workspace (docs/workspace-recipes.md): pure helpers, so node can test them without a build tool. The
// texts are chosen in the components (t() needs the build); these helpers only read and clean what the engine sends.

const text = (v) => (typeof v === 'string' ? v : '');
const count = (v) => (Number.isFinite(Number(v)) && Number(v) > 0 ? Math.round(Number(v)) : 0);
const names = (v) => (Array.isArray(v) ? v.filter((x) => typeof x === 'string' && x.trim()) : []);

/** What an answer with a recipe read (sources.recipe of a saved answer, or the X-Recipe header), cleaned; null when
 * the answer used no recipe. */
export function recipeInfo(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw) || !text(raw.task).trim()) return null;
  const read = names(raw.read);
  return {
    task: raw.task.trim(),
    step: text(raw.step) || null,
    recipeFiles: names(raw.recipe_files),
    read,
    readMore: count(raw.read_more),
    notTouched: count(raw.not_touched),
    documents: count(raw.documents),
    contextTokens: count(raw.context_tokens),
    numbers: (Array.isArray(raw.numbers) ? raw.numbers : [])
      .filter((n) => n && typeof n === 'object' && text(n.label))
      .map((n) => ({
        label: n.label,
        value: n.value === null || n.value === undefined ? null : String(n.value),
        error: text(n.error) || null,
        groups: (Array.isArray(n.groups) ? n.groups : [])
          .filter((g) => g && text(g.key))
          .map((g) => ({ key: g.key, value: g.value === null || g.value === undefined ? null : String(g.value) })),
      })),
    progress: text(raw.progress).trim(),
  };
}

/** The same from the X-Recipe header (URL-encoded JSON). Never throws. */
export function parseRecipeHeader(value) {
  if (!value) return null;
  try {
    return recipeInfo(JSON.parse(decodeURIComponent(value)));
  } catch {
    return null;
  }
}

/** The code of a refused recipe change (422 or 403 from the engine): { code, detail } or null. */
export function recipeError(body) {
  const d = body && body.detail;
  return d && typeof d === 'object' && typeof d.code === 'string' ? { code: d.code, detail: text(d.detail) } : null;
}

/** The files of the "Read" line: at most `limit` names, and how many more there are. */
export function shownFiles(info, limit = 8) {
  const all = (info && info.read) || [];
  return { files: all.slice(0, limit), more: Math.max(0, all.length - limit) + ((info && info.readMore) || 0) };
}

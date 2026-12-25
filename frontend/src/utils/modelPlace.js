// Where a model of the list runs, for the mark "Cloud" next to its name (components/CloudMark.jsx): 'local' (the Ollama
// of the app runs it itself), 'cloud' (Ollama's servers) or 'unknown'. The engine says it for every model of the list
// ("places" of /chat/models, "place" of /chat/models/detailed, "model_places" of the system status), by the rule of
// model_host in backend/app/core/netguard.py (backend/app/core/model_place.py). Pure, node tests it (tests/modelPlace.test.mjs).

const PLACES = ['local', 'cloud', 'unknown'];

// A name without a tag means ":latest" (Ollama's own rule).
const norm = (name) => {
  const n = String(name || '').trim().toLowerCase();
  if (!n) return '';
  return n.split('/').pop().includes(':') ? n : `${n}:latest`;
};

/** Whether the name alone says "cloud model" (":cloud", "-cloud"): is_cloud_model of the engine. */
export function cloudName(name) {
  const n = String(name || '').trim().toLowerCase();
  return Boolean(n) && (n.endsWith(':cloud') || n.endsWith('-cloud') || n.split('/').pop().includes(':cloud') || n.split(':').pop().includes('-cloud'));
}

/** { name: place } of the answer of /chat/models/detailed (its "models"). */
export function placesOf(detailed) {
  const out = {};
  for (const m of Array.isArray(detailed) ? detailed : []) {
    if (m && typeof m === 'object' && m.name && PLACES.includes(m.place)) out[m.name] = m.place;
  }
  return out;
}

/** The place of one model. places: what the engine said, { name: place }. A model the engine said nothing about (an older
 *  engine, a list that did not load, a name that is not installed) is 'unknown', never 'local'; a cloud name is 'cloud'
 *  whatever else is known. */
export function placeOf(name, places) {
  if (!norm(name)) return 'unknown';
  if (cloudName(name)) return 'cloud';
  const known = places && typeof places === 'object' ? places : {};
  let said = known[name];
  if (said === undefined) {
    const key = Object.keys(known).find((k) => norm(k) === norm(name));
    said = key === undefined ? undefined : known[key];
  }
  return PLACES.includes(said) ? said : 'unknown';
}

/** A line of a list that cannot hold a mark (an <option>): "glm-5:cloud · Cloud". word: t('Cloud'). */
export function withPlace(label, place, word) {
  return place === 'cloud' ? `${label} \u00b7 ${word}` : label;
}

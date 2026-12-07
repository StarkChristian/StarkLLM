// The chosen chat model when it is not installed (any more): the engine names the best installed one for this PC
// (best_chat of /chat/models/detailed, backend/app/services/model_choice.py). Pure, node tests it (tests/modelChoice.test.mjs).

// A name without a tag means ":latest" (Ollama's own rule).
const norm = (name) => {
  const n = String(name || '').trim().toLowerCase();
  return n.split('/').pop().includes(':') ? n : `${n}:latest`;
};

/** names: the installed models; best: best_chat or null. A chosen model that is installed is never replaced, and nothing
 *  is replaced while the list is empty (Ollama is not running). */
export function installedChoice(wanted, names, best) {
  const same = (names || []).find((n) => norm(n) === norm(wanted));
  if (!wanted || same || !best || !(names || []).length) return { model: same || wanted || '', replaced: false };
  return { model: best, replaced: true };
}

import { sameModel } from './modelFit.js';
import { FSI, PDI } from './bidi.js';

// The Model Hub's recommendation names a model by its id ("qwen3:4b-instruct"), a card by its friendly title
// ("Qwen 3 (4B)"). So every card shows its id, and each id in the sentence leads to its card. Leading there never
// switches the model: that stays on the card's own button. Pure, no React: node tests it (tests/modelCardLink.test.mjs).

// "qwen3:4b" must not be found inside "qwen3:4b-instruct" or "qwen3:4b.q4"
const INSIDE_BEFORE = /[\w:./-]$/;
const INSIDE_AFTER = /^(?:[\w:/-]|\.\w)/;

/**
 * The sentence cut at the model ids: [{ text }, { model }, { text }, ...]. names: the ids that have a card. The
 * invisible isolation marks around an id (utils/bidi.js) leave with it: the link takes its own direction.
 */
export function sentenceParts(text, names) {
  const s = String(text ?? '');
  const wanted = [...new Set((names || []).filter(Boolean).map(String))].sort((a, b) => b.length - a.length);
  const parts = [];
  let from = 0;
  let at = 0;
  const push = (to) => { if (to > from) parts.push({ text: s.slice(from, to) }); };
  while (at < s.length) {
    const name = wanted.find((n) => s.startsWith(n, at) && !INSIDE_BEFORE.test(s.slice(0, at)) && !INSIDE_AFTER.test(s.slice(at + n.length)));
    if (!name) { at += 1; continue; }
    const isolated = s[at - 1] === FSI && s[at + name.length] === PDI && at - 1 >= from;
    push(isolated ? at - 1 : at);
    parts.push({ model: name });
    at += name.length + (isolated ? 1 : 0);
    from = at;
  }
  push(s.length);
  return parts;
}

/**
 * Where the card of a model is: { tab: 'explore' | 'installed', name } with the name the card carries, or null when
 * no card shows this model (then its id stays plain text). The list of offered models comes first: that card says why.
 */
export function cardPlace(name, catalog, installed) {
  const offered = (catalog || []).find((m) => sameModel(m.name, name));
  if (offered) return { tab: 'explore', name: offered.name };
  const here = (installed || []).find((m) => sameModel(m.name, name));
  return here ? { tab: 'installed', name: here.name } : null;
}

/** The ids a recommendation may name (chat model, the one it replaces, the second model for tools, the image model). */
export function namedModels(recommendation, current) {
  const text = recommendation?.text || {};
  return [text.name, text.instead_of, text.tool_model?.name, recommendation?.vision?.name, current?.name].filter(Boolean);
}

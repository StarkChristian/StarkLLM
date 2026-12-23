// One recommended chat model and image model per hardware tier (StarkLLM 2.7, model picker). The tiers are in one
// data file, backend/app/core/model_tiers.json, which the engine uses for the Model Hub and the desktop app uses at the
// first start; it ships with the engine files (package.json, extraResources "app/**/*"). Same rule as
// backend/app/services/model_fit.py choose_tier: the highest tier the PC reaches, by the video memory of a graphics
// card of its own, else by the memory (integrated graphics share the memory and count as the processor tier). Macs with Apple
// Silicon have their own tiers by memory (kind "unified").
const fs = require('fs');
const path = require('path');

const { best, grade, tools } = require('./model-languages');

const GIB = 1024 ** 3;

const tiersFile = (engineDir) => path.join(engineDir, 'backend', 'app', 'core', 'model_tiers.json');

// The tiers, or null when the file is missing or broken (the start then keeps the older default models).
function loadTiers(file) {
  try {
    const tiers = JSON.parse(fs.readFileSync(file, 'utf8')).tiers;
    return Array.isArray(tiers) && tiers.length && tiers.every((t) => t.id && t.text && t.vision) ? tiers : null;
  } catch {
    return null;
  }
}

// The download size of a model as the table names it ("2.5 GB"), or null when it is not in the table.
function sizeOf(file, name) {
  try {
    const sizes = JSON.parse(fs.readFileSync(file, 'utf8')).sizes || {};
    const key = String(name || '').replace(/:latest$/, '');
    return typeof sizes[key] === 'string' && key !== '_about' ? sizes[key] : null;
  } catch {
    return null;
  }
}

function graphicsCard(hw) {
  const cards = (hw.gpus || []).filter((g) => g.kind !== 'integrated' && g.kind !== 'unified' && g.vram_total > 0);
  return cards.length ? cards.reduce((a, b) => (b.vram_total > a.vram_total ? b : a)) : null;
}

function chooseTier(hw, tiers) {
  if (!tiers || !tiers.length) return null;
  const card = graphicsCard(hw || {});
  const vramGb = card ? card.vram_total / GIB : 0;
  const ramGb = ((hw && hw.ram_total) || 0) / GIB;
  const unified = ((hw && hw.gpus) || []).some((g) => g.kind === 'unified' && g.vram_total > 0);
  let reached = unified ? tiers.filter((t) => t.kind === 'unified' && ramGb >= (t.ram_gb || 0)) : [];
  if (!reached.length) reached = tiers.filter((t) => (t.kind === 'gpu' && card && vramGb >= (t.gpu_gb || 0)) || (t.kind === 'cpu' && ramGb >= (t.ram_gb || 0)));
  if (!reached.length) reached = tiers.filter((t) => t.kind === 'cpu');
  if (!reached.length) reached = tiers.slice(0, 1);
  const rank = (t) => [t.kind === 'gpu' ? 1 : 0, t.gpu_gb || 0, t.ram_gb || 0];
  return reached.reduce((best, t) => {
    const a = rank(best);
    const b = rank(t);
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return b[i] > a[i] ? t : best;
    return best;
  });
}

// The tier with the models for the user's language: a model that is poor in it is replaced by the best of the tier's
// other ones (text_also, vision_also), as backend/app/services/model_fit.py recommendation does; a chat model without
// tools takes the place only of one that is poor in the language, and only when it is at least usable. instead_of: the
// tier's own chat model, when another one was taken. text_by_language of the tier comes first: the chat model measured
// as the better writer of that language on such a PC, also where the tier's own model is not poor.
function forLanguage(tier, language, languages) {
  if (!tier) return tier;
  const code = String(language || '').trim().toLowerCase().replace('_', '-').split('-')[0];
  const measured = Object.hasOwn(tier.text_by_language || {}, code) ? tier.text_by_language[code] : null;
  if (typeof measured === 'string' && measured && measured !== tier.text && grade(measured, language, languages) !== 'poor') {
    const vision = best([tier.vision, ...(tier.vision_also || [])], language, languages, 'pictures');
    return { ...tier, text: measured, vision, instead_of: tier.text };
  }
  const others = (kind) => (tier[`${kind}_also`] || []).filter((name) => kind === 'vision' || tools(name, languages) !== false);
  const pick = (kind) => best([tier[kind], ...others(kind)], language, languages, kind === 'vision' ? 'pictures' : 'grades');
  let text = pick('text');
  if (grade(text, language, languages) === 'poor') {
    const writer = best([text, ...(tier.text_also || [])], language, languages);
    if (['usable', 'good'].includes(grade(writer, language, languages))) text = writer;
  }
  return { ...tier, text, vision: pick('vision'), ...(text !== tier.text ? { instead_of: tier.text } : {}) };
}

module.exports = { tiersFile, loadTiers, sizeOf, chooseTier, forLanguage, graphicsCard };

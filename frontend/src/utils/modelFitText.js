import { t } from '../i18n';
import { memoryText, sizeText, durationParts, mainGraphics, largerFittingCurrent } from './modelFit';
import { isolate } from './bidi';
import { UI_LOCALE, list } from './locale';
import { chatModelSentence, languageSentence } from './modelLanguageText';

// The texts of the model picker: "Fits well" / "Tight (slower)" / "Will not fit" and why, in one sentence.

export function fitLabel(fit) {
  if (!fit) return '';
  if (fit.fit === 'good') return t('Fits well');
  if (fit.fit === 'tight') return t('Tight (slower)');
  return t('Will not fit');
}

export function fitReason(fit) {
  if (!fit) return '';
  const need = memoryText(fit.need_bytes, UI_LOCALE);
  const vram = memoryText(fit.vram_bytes, UI_LOCALE);
  const ram = memoryText(fit.ram_bytes, UI_LOCALE);
  switch (fit.reason) {
    case 'gpu': return t('Needs about {need}; your graphics card has {vram}.', { need, vram });
    case 'igpu': return t('Needs about {need}; the integrated graphics may use {vram} of the memory.', { need, vram });
    case 'unified': return t('Needs about {need}; AI models may use up to {pool} of the {ram} of memory.', { need, pool: memoryText(fit.pool_bytes, UI_LOCALE), ram });
    case 'unified_split': return t('Needs about {need}; that is more than the graphics of this Mac may use, so a part runs on the processor and is slower.', { need });
    case 'cpu': return t('Needs about {need}; runs on the processor with {ram} of memory.', { need, ram });
    case 'split': return t('Needs about {need}; your graphics card has {vram}, the rest runs on the processor and is slower.', { need, vram });
    case 'cpu_slow': return t('Needs about {need}; without a suitable graphics card it runs on the processor and is slower.', { need });
    case 'disk': return t('Needs {size} of free disk space; only {free} are free.', { size: sizeText(fit.size_bytes, UI_LOCALE), free: sizeText(fit.disk_free, UI_LOCALE) });
    default:
      return fit.vram_bytes
        ? t('Needs about {need}; this PC has {ram} of memory and {vram} of video memory, which is not enough.', { need, ram, vram })
        : t('Needs about {need}; this PC has {ram} of memory, which is not enough.', { need, ram });
  }
}

export function durationText(seconds) {
  const d = durationParts(seconds);
  if (d.unit === 's') return t('{n} s', { n: d.n });
  if (d.unit === 'min') return t('{n} min', { n: d.n });
  return t('{h} h {m} min', { h: d.h, m: d.m });
}

/**
 * One sentence: why this model is recommended for this PC (tier from core/model_tiers.json). current: the chat model in
 * use ({ name, fit }); when it is larger and fits well, the sentence says to keep it instead of offering a smaller one.
 */
export function recommendationSentence(recommendation, hardware, current) {
  if (!recommendation?.text?.name) return '';
  const model = recommendation.text.name;
  const keep = largerFittingCurrent(recommendation, current);
  if (keep) return t('Keep your model {model}: it fits well on this PC and is larger than the general suggestion {suggestion}, and larger models give more careful answers.', { model: isolate(keep), suggestion: isolate(model) });
  const aboutLanguage = languageSentence(recommendation.text, recommendation.language);
  if (aboutLanguage) return aboutLanguage;
  return [reason(recommendation, hardware, isolate(model)), chatModelSentence(recommendation.text, recommendation.language)].filter(Boolean).join(' ');
}

function reason(recommendation, hardware, model) {
  const tier = recommendation.tier || '';
  const card = mainGraphics({ gpus: (hardware?.gpus || []).filter((g) => g.kind !== 'integrated') });
  const vram = card ? memoryText(card.vram_total, UI_LOCALE) : '';
  if (tier === 'gpu_24') return t('StarkLLM recommends {model} because your graphics card with {vram} holds a larger model, which gives more careful answers.', { model, vram });
  if (tier.startsWith('gpu')) return t('StarkLLM recommends {model} because it fits completely in the {vram} of your graphics card and answers quickly.', { model, vram });
  if (tier.startsWith('unified')) return t('StarkLLM recommends {model} because it fits in the memory this Mac shares between processor and graphics ({ram}).', { model, ram: memoryText(hardware?.ram_total, UI_LOCALE) });
  return t('StarkLLM recommends {model}, a small model that answers quickly on the processor, because this PC has no graphics card of its own for AI.', { model });
}

/** "32 GB of memory, NVIDIA GeForce RTX 4070 with 12 GB, 120.4 GB free disk space" */
export function hardwareSummary(hw) {
  if (!hw) return '';
  const parts = [];
  if (hw.ram_total) parts.push(t('{ram} of memory', { ram: memoryText(hw.ram_total, UI_LOCALE) }));
  const gpu = mainGraphics(hw);
  // a Mac: the graphics use a part of the memory that is already named
  if (gpu?.kind === 'unified') parts.push(gpu.name);
  else if (gpu) parts.push(t('{gpu} with {vram}', { gpu: gpu.name || t('graphics card'), vram: memoryText(gpu.vram_total, UI_LOCALE) }));
  else parts.push(t('no graphics card for AI'));
  if (hw.disk_free != null) parts.push(t('{free} free disk space', { free: sizeText(hw.disk_free, UI_LOCALE) }));
  return list(parts);
}

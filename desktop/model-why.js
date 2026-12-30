const modelTiers = require('./model-tiers');
const { t, language } = require('./i18n');

// The one sentence that explains the model chosen at the first start, by hardware tier (model_tiers.json).
function whyThisModel(tier, model, hw) {
  if (tier.instead_of) { // the tier's usual model is poor in the user's language (model-languages.js)
    const name = new Intl.DisplayNames([language()], { type: 'language' }).of(language());
    return t('StarkLLM chose {model}: it fits on this computer and writes {language} better than {other}.', { model, other: tier.instead_of, language: name });
  }
  const card = modelTiers.graphicsCard(hw);
  if (tier.kind === 'unified') return t('StarkLLM chose {model} because it fits in the memory this Mac shares between processor and graphics ({ram}).', { model, ram: `${Math.round(hw.ram_total / 1024 ** 3)} GB` });
  const vram = card ? `${Math.round(card.vram_total / 1024 ** 3)} GB` : ''; // video memory as the card is sold: 12 GB
  if (tier.kind === 'gpu' && tier.gpu_gb >= 20) return t('StarkLLM chose {model} because your graphics card with {vram} holds a larger model, which gives more careful answers.', { model, vram });
  if (tier.kind === 'gpu') return t('StarkLLM chose {model} because it fits completely in the {vram} of your graphics card and answers quickly.', { model, vram });
  return t('StarkLLM chose {model}, a small model that answers quickly on the processor, because this computer has no graphics card of its own for AI.', { model });
}

module.exports = { whyThisModel };

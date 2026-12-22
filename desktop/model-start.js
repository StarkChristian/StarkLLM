// The first choice of models on a PC where Ollama does not answer and no choice was saved yet (engine.js ensureOllama).
const modelTiers = require('./model-tiers');
const hardwareInfo = require('./hardware');
const { modelsWithoutOllama } = require('./models');
const { languagesFile, loadLanguages } = require('./model-languages');

// The models of this PC for the engine's start, as when Ollama is there (the same tier), but nothing is downloaded or saved.
function chooseWithoutOllama({ machine, engineDir, language, existingIndex }) {
  const languages = loadLanguages(languagesFile(engineDir));
  const tier = modelTiers.forLanguage(modelTiers.chooseTier(machine, modelTiers.loadTiers(modelTiers.tiersFile(engineDir))), language, languages);
  return modelsWithoutOllama({ hw: hardwareInfo.forModelChoice(machine), existingIndex, recommended: tier, language, languages });
}

module.exports = { chooseWithoutOllama };

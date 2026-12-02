// The environment of an Ollama that StarkLLM starts itself. While StarkLLM is fully offline it gets OLLAMA_NO_CLOUD=1, the
// setting Ollama documents for "local only mode" (docs.ollama.com/faq): no cloud models and no web search of Ollama. In
// Ollama's source (0.40.19, server/model_recommendations.go, refresh()) the same setting also stops the list of recommended
// models it fetches from ollama.com at its start and every few hours.
// Ollama stays a program of its own: one that runs already is left as it is, the user's own settings (server.json, variables)
// are not touched, and its app's update check is not part of that setting. Online, nothing is added. No Electron here.
const NAME = 'OLLAMA_NO_CLOUD';

function ollamaEnv({ offline = false, env = process.env } = {}) {
  return offline ? { ...env, [NAME]: '1' } : env;
}

module.exports = { ollamaEnv, NAME };

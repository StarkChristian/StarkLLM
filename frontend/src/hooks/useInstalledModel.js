import { useEffect } from 'react';
import { installedChoice } from '../utils/modelChoice';
import { language } from '../i18n';

/** When the chosen chat model is not installed (any more): onReplace(chosen, best installed one). Looked at when the
 *  choice is known and when the Model Hub closes (a model can be deleted there). The saved choice is not touched. */
export function useInstalledModel({ token, model, hubOpen, getHeaders, onReplace }) {
  useEffect(() => {
    const local = (localStorage.getItem('llm_provider') || 'ollama') === 'ollama' && !localStorage.getItem('llm_base_url');
    if (!token || !model || hubOpen || !local) return undefined;
    let current = true;
    fetch(`/api/v1/chat/models/detailed?language=${language()}`, { headers: getHeaders() })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!current || !data?.models) return;
        const choice = installedChoice(model, data.models.map((m) => m?.name).filter(Boolean), data.best_chat);
        if (choice.replaced) onReplace(model, choice.model);
      })
      .catch(() => {});
    return () => { current = false; };
  }, [token, model, hubOpen]);
}

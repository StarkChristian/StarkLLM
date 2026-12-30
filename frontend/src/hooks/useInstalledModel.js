import { useEffect } from 'react';
import { installedChoice } from '../utils/modelChoice';
import { placeOf, placesOf } from '../utils/modelPlace';
import { language } from '../i18n';

/** When the chosen chat model is not installed (any more): onReplace(chosen, best installed one). Looked at when the
 *  choice is known and when the Model Hub closes (a model can be deleted there). The saved choice is not touched.
 *  onPlace(place): where the chosen model runs ('cloud' for one of Ollama's cloud models, utils/modelPlace.js); until the
 *  engine has said it, and with an online AI provider (it has its own line in the chat), only what the name says.
 *  onPlaces(places): the place of every installed model, { name: place }, as the engine said it (Talk's notice: a
 *  comparison model can be a cloud model under another name). */
export function useInstalledModel({ token, model, hubOpen, getHeaders, onReplace, onPlace, onPlaces }) {
  useEffect(() => {
    const ollama = (localStorage.getItem('llm_provider') || 'ollama') === 'ollama';
    const local = ollama && !localStorage.getItem('llm_base_url');
    if (!hubOpen) onPlace?.(ollama ? placeOf(model, {}) : 'unknown');
    if (!token || !model || hubOpen || !ollama) return undefined;
    let current = true;
    fetch(`/api/v1/chat/models/detailed?language=${language()}`, { headers: getHeaders() })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!current || !data?.models) return;
        onPlace?.(placeOf(model, placesOf(data.models)));
        onPlaces?.(placesOf(data.models));
        if (!local) return;
        const choice = installedChoice(model, data.models.map((m) => m?.name).filter(Boolean), data.best_chat);
        if (choice.replaced) onReplace(model, choice.model);
      })
      .catch(() => {});
    return () => { current = false; };
  }, [token, model, hubOpen]);
}

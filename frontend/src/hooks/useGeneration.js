// The AI model and how it answers, for Settings: what the account has saved (/auth/generation-settings), the installed
// models and whether they fit this PC, and the online AI provider. Its key is not here: utils/cloudKey.js keeps it.
import { useCallback, useEffect, useRef, useState } from 'react';
import { installedChoice } from '../utils/modelChoice';
import { placeOf } from '../utils/modelPlace';
import { saveKey } from '../utils/cloudKey';
import { language } from '../i18n';

// Embedding models only turn text into numbers for the search; they cannot answer, so the list leaves them out
// (image models like llava stay: they can chat).
const isEmbeddingModel = (m) => /embed/i.test(m);
export const USUAL = { temperature: 0.7, top_p: 0.9, max_tokens: null };
const stored = (key) => localStorage.getItem(key) || '';
const storedProvider = () => ({ provider: stored('llm_provider') || 'ollama', baseUrl: stored('llm_base_url'), model: stored('llm_custom_model') });

/** onModel: tells the app which model the chat uses from now on. */
export function useGeneration(token, currentModel, onModel) {
  const [me, setMe] = useState(null);           // the account; null until it is loaded (nothing is saved before that)
  const [models, setModels] = useState([]);
  const [places, setPlaces] = useState({});     // where each installed model runs (utils/modelPlace.js)
  const [fits, setFits] = useState({});
  const [best, setBest] = useState(null);       // the best installed chat model for this PC
  const [pc, setPc] = useState(null);           // the hardware and the model recommended for it
  const [online, setOnline] = useState(storedProvider);
  const values = useRef(null);
  const headers = useCallback(() => ({ 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }), [token]);

  useEffect(() => {
    const get = (path) => fetch(path, { headers: headers() }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    get('/api/v1/auth/me').then((d) => {
      if (!d) return;
      values.current = { default_model: d.default_model || null, temperature: d.temperature ?? USUAL.temperature, top_p: d.top_p ?? USUAL.top_p, max_tokens: d.max_tokens ?? null };
      setMe({ ...d, ...values.current });
    });
    get('/api/v1/chat/models').then((d) => { if (d?.models) setModels(d.models); if (d?.places) setPlaces(d.places); });
    get(`/api/v1/chat/models/detailed?language=${language()}`).then((d) => {
      setBest(d?.best_chat || null);
      if (d?.models) setFits(Object.fromEntries(d.models.filter((m) => m?.name && m.fit).map((m) => [m.name, { ...m.fit, grade: m.language_grade }])));
    });
    get(`/api/v1/chat/models/hardware?language=${language()}`).then((d) => { if (d) setPc(d); });
  }, [headers]);

  /** Saves some of default_model, temperature, top_p, max_tokens; the others stay as they are on screen. */
  const put = async (change) => {
    if (!values.current) return false;
    values.current = { ...values.current, ...change };
    const r = await fetch('/api/v1/auth/generation-settings', { method: 'PUT', headers: headers(), body: JSON.stringify(values.current) });
    return r.ok;
  };
  // a slider is shown at once and saved a moment later; what is saved then is the newest value, not the one of its time
  const show = (change) => {
    if (values.current) values.current = { ...values.current, ...change };
    setMe((m) => ({ ...m, ...change }));
  };

  // The model the chat uses. One that is not installed (any more) shows as the best installed one, with a note.
  const wanted = currentModel || me?.default_model || '';
  const shown = online.provider === 'ollama' ? installedChoice(wanted, models, best) : { model: wanted, replaced: false };
  const chooseModel = (name) => { show({ default_model: name }); onModel?.(name); return put({ default_model: name }); };

  const keepOnline = (next) => {
    localStorage.setItem('llm_provider', next.provider);
    localStorage.setItem('llm_base_url', next.baseUrl);
    localStorage.setItem('llm_custom_model', next.model);
    setOnline(next);
  };
  /** Back to the AI on this PC. */
  const useLocal = () => { keepOnline({ ...online, provider: 'ollama' }); return put({ default_model: wanted || null }); };
  /** An online AI, only after its form was saved. newKey: '' keeps the saved one. Gives 'key' when the key could not be
   *  saved; then nothing else changes either. */
  const useOnline = async (form, newKey) => {
    if (newKey.trim() && !await saveKey(token, newKey, form.baseUrl)) return 'key';
    keepOnline({ ...form, provider: 'openai_compatible' });
    return put({ default_model: form.model || wanted || null });
  };

  return {
    me, put, show, online, useLocal, useOnline, chooseModel, pc, fits, best,
    // 'cloud': the chosen model runs on Ollama's servers; 'unknown': the engine did not say, so nothing is claimed
    places, place: online.provider === 'ollama' ? placeOf(shown.model, places) : 'unknown',
    model: shown.model, missing: shown.replaced ? wanted : '', models: models.filter((m) => !isEmbeddingModel(m) || m === shown.model),
  };
}

import { t } from '../i18n';

// Why the first word of an answer takes long, from the engine's status note (utils/streamStatus.js): the model is still
// loading (after 20 s), or it thinks before every answer and another model answers at once ("faster_model:<name>",
// backend services/always_thinks.py). '' when there is nothing to say.
export function waitingText(status) {
  if (status === 'model_loading') return t('The model is loading…');
  const faster = /^faster_model:(.+)$/.exec(status || '');
  if (faster) return t('This AI model thinks before every answer, so you wait longer. {model} answers at once; you can install it in the Model Hub.', { model: faster[1] });
  return '';
}

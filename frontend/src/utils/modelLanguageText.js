import { t, language } from '../i18n';
import { languageName } from '../i18n/locales';
import { isolate } from './bidi';

// The sentences about models and languages (the same wording as the ones about dictation). They say what the model
// cannot do, never that the user did something wrong.

const named = (code) => languageName(code, language());

export function gradeText(grade, code) {
  if (grade === 'poor') return t('Makes many mistakes in {language}', { language: named(code) });
  if (grade === 'usable') return t('Understands {language}. Check its letters before you send them.', { language: named(code) });
  return '';
}

/** For the recommendation of the Model Hub and the first start: '' when the tier's usual model suits the language. */
export function languageSentence(text, code) {
  if (!text?.name || !code) return '';
  const values = { model: isolate(text.name), other: isolate(text.instead_of || ''), language: named(code) };
  if (text.grade === 'poor' && !text.for_chat) return t('No AI model that fits on this PC writes {language} well. {model} is the best one available, but it makes many mistakes.', values);
  if (text.instead_of) return t('StarkLLM recommends {model}: it fits on this PC and writes {language} better than {other}.', values);
  return '';
}

const forWebTasks = (model) => t('For web tasks, {model} is the better choice.', { model: isolate(model) });

/** Behind the recommendation: a model without tools that writes the language better; '' without one. */
export function chatModelSentence(text, code) {
  if (!text?.for_chat?.name || !code) return '';
  return `${t('{model} writes {language} better than {other}.', { model: isolate(text.for_chat.name), other: isolate(text.name), language: named(code) })} ${forWebTasks(text.name)}`;
}

/** The hint above the chat: better = { name, no_tools } of /models/language, or null. */
export function hintSentence(model, code, better) {
  const first = t('With the AI model {model}, StarkLLM makes many mistakes in {language}.', { model: isolate(model), language: named(code) });
  const second = better ? t('{model} writes it better and fits on this PC.', { model: isolate(better.name) }) : t('No AI model that fits on this PC writes it better.');
  return [first, second, better?.no_tools ? forWebTasks(model) : ''].filter(Boolean).join(' ');
}

export const poorGroupTitle = (code, n) => t('Not recommended for {language} ({n})', { language: named(code), n });
export const poorGroupReason = (code) => t('These models make many mistakes in {language}. You can still install them.', { language: named(code) });

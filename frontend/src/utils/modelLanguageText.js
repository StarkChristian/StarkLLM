import { t, language } from '../i18n';
import { languageName } from '../i18n/locales';
import { isolate } from './bidi';
import { sizeText } from './modelFit';
import { UI_LOCALE } from './locale';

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
  if (text.grade === 'poor') return t('No AI model that fits on this computer writes {language} well. {model} is the best one available, but it makes many mistakes.', values);
  if (text.instead_of) return [t('StarkLLM recommends {model}: it fits on this computer and writes {language} better than {other}.', values), text.tool_model ? secondModel(text.tool_model) : ''].filter(Boolean).join(' ');
  return '';
}

const secondModel = (m) => t('For web tasks, project folders and n8n, StarkLLM needs a second AI model, {model} ({size}). It offers it when you ask for such a task and never downloads it by itself.', { model: isolate(m.name), size: sizeText(m.size_bytes, UI_LOCALE) });

const forWebTasks = (model) => t('For web tasks, {model} is the better choice.', { model: isolate(model) });

/** A model without tools and something that needs them (a web task, a project folder, a connection). */
export const toolModelText = (model, toolModel) => t('For this, StarkLLM needs the AI model {model}, because {other} cannot use tools.', { model: isolate(toolModel.name), other: isolate(model) });

/** The hint above the chat: better = { name, no_tools } of /models/language, or null. */
export function hintSentence(model, code, better) {
  const first = t('With the AI model {model}, StarkLLM makes many mistakes in {language}.', { model: isolate(model), language: named(code) });
  const second = better ? t('{model} writes it better and fits on this computer.', { model: isolate(better.name) }) : t('No AI model that fits on this computer writes it better.');
  return [first, second, better?.no_tools ? forWebTasks(model) : ''].filter(Boolean).join(' ');
}

export const poorGroupTitle = (code, n) => t('Not recommended for {language} ({n})', { language: named(code), n });
export const poorGroupReason = (code) => t('These models make many mistakes in {language}. You can still install them.', { language: named(code) });

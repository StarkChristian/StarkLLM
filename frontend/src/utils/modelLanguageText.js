import { t, language } from '../i18n';
import { languageName } from '../i18n/locales';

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
  const values = { model: text.name, other: text.instead_of || '', language: named(code) };
  if (text.grade === 'poor') return t('No AI model that fits on this PC writes {language} well. {model} is the best one available, but it makes many mistakes.', values);
  if (text.instead_of) return t('StarkLLM recommends {model}: it fits on this PC and writes {language} better than {other}.', values);
  return '';
}

/** The hint above the chat: advice = { grade, better } of /models/language. */
export function hintSentence(model, code, better) {
  const first = t('With the AI model {model}, StarkLLM makes many mistakes in {language}.', { model, language: named(code) });
  const second = better ? t('{model} writes it better and fits on this PC.', { model: better.name }) : t('No AI model that fits on this PC writes it better.');
  return `${first} ${second}`;
}

export const poorGroupTitle = (code, n) => t('Not recommended for {language} ({n})', { language: named(code), n });
export const poorGroupReason = (code) => t('These models make many mistakes in {language}. You can still install them.', { language: named(code) });

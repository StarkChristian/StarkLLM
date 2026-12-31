import { t, language } from '../i18n';
import { languageLabel } from '../utils/dictation';

// The words of the offer of a speech model, beside the message box (DictationNotes.jsx) and in Talk (TalkPanel.jsx):
// why (the model in use makes many mistakes in a language of the user), the size, and what it still cannot do well.
export default function ModelOfferText({ offer }) {
  const label = (code) => languageLabel(code, language());
  return (
    <span dir="auto">{offer.before && <>{t('With the current speech model, StarkLLM makes many mistakes in {language}.', { language: label(offer.before.language) })}{' '}</>}
      {offer.model === 'base' ? t('To write down what you say, StarkLLM needs a speech model. It is fetched once ({size} MB) and then works without the internet.', { size: offer.size_mb })
        : t('A larger speech model makes fewer mistakes on this computer. It is fetched once ({size} MB) and works without the internet.', { size: offer.size_mb })}
      {offer.slower && <>{' '}{t('Writing down takes longer with it.')}</>}
      {offer.poor && <>{' '}{t('It still makes many mistakes in {language}.', { language: label(offer.poor) })}</>}</span>
  );
}

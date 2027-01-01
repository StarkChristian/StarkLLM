import { t, language } from '../i18n';
import { languageLabel } from '../utils/dictation';
import PackCredits from './PackCredits';

// The words of the offer of a TinyASR speech pack, beside the message box (DictationNotes.jsx): the language it writes
// better, its size, and the credits of the pack and its training data (names, licences and links, as the licences ask).
export default function PackOfferText({ offer }) {
  return (
    <span dir="auto">
      {t('Dictation in {language} gets better with a speech pack. It is fetched once ({size} MB) and then works without the internet.',
        { language: languageLabel(offer.language, language()), size: offer.size_mb })}
      {offer.credits.length > 0 && <>{' '}<PackCredits credits={offer.credits} /></>}
    </span>
  );
}

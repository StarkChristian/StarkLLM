import { t, language } from '../i18n';
import { languageLabel } from '../utils/dictation';

// The words of the offer of a TinyASR speech pack, beside the message box (DictationNotes.jsx): the language it writes
// better, its size, and the credits of the pack and its training data (names, licences and links, as the licences ask).
export default function PackOfferText({ offer }) {
  return (
    <span dir="auto">
      {t('Dictation in {language} gets better with a speech pack. It is fetched once ({size} MB) and then works without the internet.',
        { language: languageLabel(offer.language, language()), size: offer.size_mb })}
      {offer.credits.length > 0 && (
        <>{' '}<bdi dir="ltr">{offer.credits.map((c, i) => (
          <span key={c.name}>{i > 0 && ' · '}<a href={c.link} target="_blank" rel="noreferrer" title={c.by} style={{ color: 'inherit', textDecoration: 'underline' }}>{c.name}</a>
            {' '}({c.licence_link ? <a href={c.licence_link} target="_blank" rel="noreferrer" style={{ color: 'inherit' }}>{c.licence}</a> : c.licence})</span>
        ))}</bdi></>
      )}
    </span>
  );
}

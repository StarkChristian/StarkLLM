import React from 'react';
import { Languages, Loader, Mic, X } from 'lucide-react';
import styles from './InputBar.module.css';
import { t, language } from '../i18n';
import LanguageQuestion from './LanguageQuestion';
import { languageLabel, offersOtherLanguage, workingText } from '../utils/dictation';

// Beside the message box, after a dictation (hooks/useDictation.js): the same recording in another language, a
// language to add, a better speech model with its size, and the one-time fetch of the speech model.
export default function DictationNotes({ dictation, rewriting, writeAgain, keepText, proposal, answerProposal, offer, answerOffer, question, answerQuestion, progress, isTranscribing }) {
  const fetching = !isTranscribing && progress?.download?.state === 'running';
  return (
    <>
      {fetching && (
        <div className={styles.imageChip} role="status">
          <Loader size={14} className={styles.spinnerIcon} aria-hidden="true" />
          <span>{t(...workingText(progress))}</span>
        </div>
      )}
      {question && <LanguageQuestion question={question} onAnswer={answerQuestion} />}
      {offersOtherLanguage(dictation) && (
        <div className={styles.imageChip} role="status">
          <Languages size={14} aria-hidden="true" />
          <span>{t('Written down as {language}.', { language: languageLabel(dictation.language, language()) })}</span>
          {dictation.alternatives.slice(0, 4).map(code => (
            <button key={code} type="button" className={styles.dictationChoice} disabled={rewriting} onClick={() => writeAgain(code)}
              title={t('Write the same recording down again in this language')}>
              {rewriting ? <Loader size={12} className={styles.spinnerIcon} /> : null}
              {t('Change to {language}', { language: languageLabel(code, language()) })}
            </button>
          ))}
          <button type="button" onClick={keepText} title={t('Keep this text')} aria-label={t('Keep this text')}><X size={14} /></button>
        </div>
      )}
      {proposal && (
        <div className={styles.imageChip} role="status">
          <Languages size={14} aria-hidden="true" />
          <span>{t('You often dictate in {language}. Add it to your languages?', { language: languageLabel(proposal, language()) })}</span>
          <button type="button" className={styles.dictationChoice} onClick={() => answerProposal(true)}>{t('Add')}</button>
          <button type="button" className={styles.dictationChoice} onClick={() => answerProposal(false)}>{t('No, thanks')}</button>
        </div>
      )}
      {offer && !question && !proposal && !offersOtherLanguage(dictation) && (
        <div className={styles.imageChip} role="status">
          <Mic size={14} aria-hidden="true" />
          <span>{offer.before && <>{t('With the current speech model, StarkLLM makes many mistakes in {language}.', { language: languageLabel(offer.before.language, language()) })}{' '}</>}
            {offer.model === 'base' ? t('To write down what you say, StarkLLM needs a speech model. It is fetched once ({size} MB) and then works without the internet.', { size: offer.size_mb })
            : t('A larger speech model makes fewer mistakes on this computer. It is fetched once ({size} MB) and works without the internet.', { size: offer.size_mb })}
            {offer.slower && <>{' '}{t('Writing down takes longer with it.')}</>}
            {offer.poor && <>{' '}{t('It still makes many mistakes in {language}.', { language: languageLabel(offer.poor, language()) })}</>}</span>
          <button type="button" className={styles.dictationChoice} onClick={() => answerOffer(true)}>{t('Fetch it')}</button>
          <button type="button" className={styles.dictationChoice} onClick={() => answerOffer(false)}>{offer.before ? t('Dictate anyway') : t('No, thanks')}</button>
        </div>
      )}
    </>
  );
}
